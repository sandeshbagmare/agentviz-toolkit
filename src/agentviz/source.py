"""Strict local-file adapters backed by a private DuckDB connection.

``fetch`` and ``scalar`` accept trusted, application-generated SQL. They are not
an SQL sandbox and must not be exposed as tools accepting model-written SQL.
"""

from __future__ import annotations

import json
import re
import tempfile
from datetime import date, datetime, time, timedelta
from pathlib import Path
from types import TracebackType
from typing import Any, Self

import duckdb

_SUPPORTED_SUFFIXES = {".csv", ".tsv", ".parquet", ".json", ".jsonl", ".ndjson", ".xlsx"}


def quote_identifier(name: str) -> str:
    """Quote one SQL identifier; this does not validate column membership."""
    if not isinstance(name, str):
        raise TypeError("SQL identifier must be a string")
    if not name or "\x00" in name:
        raise ValueError("SQL identifier must be nonempty and cannot contain NUL")
    return '"' + name.replace('"', '""') + '"'


def _sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _validate_path_text(raw: str) -> None:
    if (
        not raw
        or "\x00" in raw
        or raw.startswith(("\\\\", "//"))
        or re.match(r"^[A-Za-z][A-Za-z0-9+.-]+:", raw)
        or any(character in raw for character in "*?[]")
    ):
        raise ValueError("Dataset path must be a local file without URLs, UNC paths, or globs")


def _local_file(path: str | Path) -> Path:
    if not isinstance(path, (str, Path)):
        raise TypeError("Dataset path must be a local file path")
    _validate_path_text(str(path))
    resolved = Path(path).resolve(strict=True)
    _validate_path_text(str(resolved))
    if not resolved.is_file():
        raise ValueError("Dataset path must refer to a regular file")
    if resolved.suffix.lower() not in _SUPPORTED_SUFFIXES:
        raise ValueError("Unsupported dataset format; use CSV, TSV, Parquet, JSON, JSONL, NDJSON, or XLSX")
    return resolved


def _reject_json_constant(value: str) -> Any:
    raise ValueError(f"Invalid JSON numeric constant: {value}")


def _excel_json_value(value: Any) -> str:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, timedelta):
        return str(value)
    raise TypeError(f"Unsupported XLSX cell value type: {type(value).__name__}")


class DataSource:
    """Open one local dataset as the DuckDB view ``data``.

    A source owns its connection and must stay on the creating thread. Use one
    source per operation/thread and close it, preferably with a ``with`` block.
    XLSX reads the first worksheet, treats its first row as column names, and
    converts cached cell values to a temporary JSONL file without evaluating
    formulas. The optional ``excel`` extra supplies openpyxl.
    """

    def __init__(
        self,
        path: str | Path,
        memory_limit: str = "512MB",
        threads: int = 2,
    ) -> None:
        self._connection: duckdb.DuckDBPyConnection | None = None
        self._temporary_directory: tempfile.TemporaryDirectory[str] | None = None
        local_path = _local_file(path)
        if isinstance(threads, bool) or not isinstance(threads, int) or threads < 1:
            raise ValueError("threads must be a positive integer")
        if not isinstance(memory_limit, str) or not memory_limit.strip():
            raise ValueError("memory_limit must be a nonempty DuckDB memory size such as '512MB'")
        try:
            self._connection = duckdb.connect(
                database=":memory:",
                config={
                    "memory_limit": memory_limit,
                    "threads": threads,
                    "autoinstall_known_extensions": False,
                },
            )
            suffix = local_path.suffix.lower()
            if suffix == ".xlsx":
                local_path, headers, rows = self._convert_xlsx(local_path)
                if rows == 0:
                    columns = ", ".join(f"NULL::VARCHAR AS {quote_identifier(name)}" for name in headers)
                    self._connection.execute(f"CREATE VIEW data AS SELECT {columns} WHERE false")
                    return
                suffix = ".jsonl"
            literal = _sql_literal(str(local_path))
            if suffix in {".csv", ".tsv"}:
                delimiter = "\t" if suffix == ".tsv" else ","
                query = (
                    f"read_csv({literal}, header=true, delim={_sql_literal(delimiter)}, "
                    "quote='\"', escape='\"', "
                    "skip=0, strict_mode=true, ignore_errors=false, null_padding=false, "
                    "hive_partitioning=false)"
                )
            elif suffix == ".parquet":
                query = f"read_parquet({literal}, hive_partitioning=false)"
            else:
                query = self._json_scan(local_path, suffix)
            self._connection.execute(f"CREATE VIEW data AS SELECT * FROM {query}")
        except BaseException:
            self.close()
            raise

    def _json_scan(self, path: Path, suffix: str) -> str:
        connection = self._require_connection()
        if suffix == ".json":
            with path.open(encoding="utf-8-sig") as document:
                while chunk := document.read(4096):
                    if content := chunk.lstrip():
                        if not content.startswith("["):
                            raise ValueError("JSON dataset must be an array of object records")
                        break
                else:
                    raise ValueError("JSON dataset must be an array of object records")
        literal = _sql_literal(str(path))
        format_name = "array" if suffix == ".json" else "newline_delimited"
        options = f"format='{format_name}', ignore_errors=false, hive_partitioning=false"
        records = connection.execute(f"SELECT json FROM read_json_objects({literal}, {options})")
        # Validate incrementally: records=true alone permits null records and NaN.
        while batch := records.fetchmany(128):
            for (raw,) in batch:
                try:
                    record = json.loads(raw, parse_constant=_reject_json_constant)
                except (json.JSONDecodeError, ValueError) as error:
                    raise ValueError("Dataset contains a malformed JSON record") from error
                if not isinstance(record, dict):
                    raise ValueError("JSON datasets must contain object records only")
        return f"read_json_auto({literal}, {options}, records='auto', sample_size=-1)"

    def _convert_xlsx(self, path: Path) -> tuple[Path, list[str], int]:
        try:
            from openpyxl import load_workbook
        except ImportError as error:
            raise ImportError("XLSX support requires the optional 'excel' extra: agentviz-toolkit[excel]") from error

        self._temporary_directory = tempfile.TemporaryDirectory(prefix="agentviz-")
        converted = Path(self._temporary_directory.name) / "data.jsonl"
        try:
            workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
            try:
                sheet = workbook.worksheets[0]
                sheet.reset_dimensions()
                rows = sheet.iter_rows(values_only=True)
                first_row = next(rows, ())
                headers = [str(value) if value is not None else "" for value in first_row]
                if not headers or any(not value for value in headers):
                    raise ValueError("XLSX first row must contain nonempty column names")
                if len({name.casefold() for name in headers}) != len(headers):
                    raise ValueError("XLSX column names must be unique")
                count = 0
                with converted.open("w", encoding="utf-8", newline="\n") as output:
                    for row in rows:
                        if any(value is not None for value in row[len(headers):]):
                            raise ValueError("XLSX row has values beyond the header columns")
                        record = {name: row[index] if index < len(row) else None for index, name in enumerate(headers)}
                        output.write(json.dumps(record, default=_excel_json_value, allow_nan=False) + "\n")
                        count += 1
                return converted, headers, count
            finally:
                workbook.close()
        except Exception as error:
            raise ValueError("Could not read XLSX workbook; expected a valid first worksheet with column headers") from error

    def _require_connection(self) -> duckdb.DuckDBPyConnection:
        if self._connection is None:
            raise RuntimeError("DataSource is closed")
        return self._connection

    def schema(self) -> list[tuple[str, str]]:
        """Return column names and DuckDB type names in source order."""
        return [(row["column_name"], row["column_type"]) for row in self.fetch("DESCRIBE data")]

    def fetch(self, sql: str, parameters: list[Any] | None = None) -> list[dict[str, Any]]:
        """Execute trusted SQL and return dictionaries, preserving native values."""
        result = self._require_connection().execute(sql, parameters)
        names = [column[0] for column in result.description]
        return [dict(zip(names, row, strict=True)) for row in result.fetchall()]

    def scalar(self, sql: str, parameters: list[Any] | None = None) -> Any:
        """Execute trusted SQL and return its first value, or None for no rows."""
        row = self._require_connection().execute(sql, parameters).fetchone()
        return row[0] if row is not None else None

    def row_count(self) -> int:
        """Count source records exactly, without loading them into Python."""
        return int(self.scalar("SELECT COUNT(*) FROM data"))

    def close(self) -> None:
        """Release the connection and any XLSX conversion, safely more than once."""
        try:
            if self._connection is not None:
                self._connection.close()
        finally:
            self._connection = None
            if self._temporary_directory is not None:
                self._temporary_directory.cleanup()
                self._temporary_directory = None

    def __enter__(self) -> Self:
        self._require_connection()
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
