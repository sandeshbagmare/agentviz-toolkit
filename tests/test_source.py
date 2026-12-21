"""Behavioral tests for local, strict, connection-owned data sources."""

from __future__ import annotations

import json
import tempfile
from datetime import date, datetime
from pathlib import Path

import duckdb
import pytest

from agentviz.source import DataSource, quote_identifier


def write_text(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8", newline="")
    return path


def test_csv_schema_rows_and_parameterized_query(tmp_path: Path) -> None:
    path = write_text(tmp_path, "sales.csv", "region,amount\nWest,10\nEast,25\n")
    with DataSource(path) as source:
        assert source.schema() == [("region", "VARCHAR"), ("amount", "BIGINT")]
        assert source.row_count() == 2
        assert source.fetch("SELECT region, amount FROM data WHERE amount > ?", [15]) == [
            {"region": "East", "amount": 25}
        ]
        assert source.scalar("SELECT SUM(amount) FROM data") == 35
        assert source.scalar("SELECT amount FROM data WHERE amount > ?", [100]) is None


def test_tsv_and_case_insensitive_suffix(tmp_path: Path) -> None:
    path = write_text(tmp_path, "values.TSV", "label\tvalue\nalpha\t2\nbeta\t3\n")
    with DataSource(str(path)) as source:
        assert source.fetch("SELECT * FROM data ORDER BY value") == [
            {"label": "alpha", "value": 2},
            {"label": "beta", "value": 3},
        ]


def test_parquet_scans_without_replacing_original(tmp_path: Path) -> None:
    path = tmp_path / "values.parquet"
    with duckdb.connect() as connection:
        connection.execute("COPY (SELECT 8 AS value, 'safe' AS label) TO ? (FORMAT PARQUET)", [str(path)])
    before = path.read_bytes()
    with DataSource(path) as source:
        assert source.fetch("SELECT * FROM data") == [{"value": 8, "label": "safe"}]
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    ("suffix", "contents"),
    [
        ("json", '[{"label":"first","value":2},{"label":"second","value":4}]'),
        ("jsonl", '{"label":"first","value":2}\n{"label":"second","value":4}\n'),
        ("ndjson", '{"label":"first","value":2}\n{"label":"second","value":4}'),
    ],
)
def test_json_record_formats(tmp_path: Path, suffix: str, contents: str) -> None:
    path = write_text(tmp_path, f"values.{suffix}", contents)
    with DataSource(path) as source:
        assert source.row_count() == 2
        assert source.fetch("SELECT * FROM data ORDER BY value") == [
            {"label": "first", "value": 2},
            {"label": "second", "value": 4},
        ]


def test_nested_json_values_remain_data(tmp_path: Path) -> None:
    path = write_text(tmp_path, "nested.json", json.dumps([{"meta": {"value": "DROP TABLE data"}, "items": [1, 2]}]))
    with DataSource(path) as source:
        assert source.row_count() == 1
        assert source.fetch("SELECT * FROM data") == [
            {"meta": {"value": "DROP TABLE data"}, "items": [1, 2]}
        ]


@pytest.mark.parametrize(("suffix", "contents"), [("json", "[]"), ("jsonl", ""), ("ndjson", "")])
def test_empty_json_record_sets_have_zero_rows(tmp_path: Path, suffix: str, contents: str) -> None:
    path = write_text(tmp_path, f"empty.{suffix}", contents)
    with DataSource(path) as source:
        assert source.row_count() == 0
        assert source.fetch("SELECT * FROM data") == []


@pytest.mark.parametrize(
    ("suffix", "contents"),
    [
        ("json", ""),
        ("json", "  \n\t"),
        ("json", '{"value":1}'),
        ("json", "[1,2]"),
        ("json", '[{"value":1},null]'),
        ("json", '[{"value":1},[]]'),
        ("json", '[{"value":1},2]'),
        ("json", '[{"value":1}] garbage'),
        ("json", '[{"value":1},]'),
        ("json", '[{"value":NaN}]'),
        ("json", '[{"value":Infinity}]'),
        ("json", '[{"value":-Infinity}]'),
        ("jsonl", '{"value":1}\n2\n'),
        ("jsonl", '{"value":1}\nnull\n'),
        ("jsonl", '[{"value":1}]\n'),
        ("jsonl", '{"value":1}\n{"value":\n'),
        ("ndjson", '{"value":1}\nnot json\n'),
    ],
)
def test_rejects_non_object_or_malformed_json(tmp_path: Path, suffix: str, contents: str) -> None:
    path = write_text(tmp_path, f"bad.{suffix}", contents)
    with pytest.raises((ValueError, duckdb.Error)):
        with DataSource(path) as source:
            source.fetch("SELECT * FROM data")


@pytest.mark.parametrize(
    "contents",
    [
        "a,b\n1,2\n3\n",
        "a,b\n1,2\n3,4,5\n",
        'a,b\n1,2\n3,"unterminated\n',
    ],
)
def test_csv_never_skips_malformed_rows(tmp_path: Path, contents: str) -> None:
    path = write_text(tmp_path, "bad.csv", contents)
    with pytest.raises((ValueError, duckdb.Error)):
        with DataSource(path) as source:
            source.fetch("SELECT * FROM data")


def test_csv_validates_rows_beyond_schema_sample(tmp_path: Path) -> None:
    path = write_text(tmp_path, "late.csv", "a,b\n" + "1,2\n" * 25000 + "3,4,5\n")
    with pytest.raises((ValueError, duckdb.Error)):
        with DataSource(path) as source:
            source.row_count()


def test_csv_with_only_headers_has_zero_rows(tmp_path: Path) -> None:
    path = write_text(tmp_path, "empty.csv", "label,value\n")
    with DataSource(path) as source:
        assert [name for name, _ in source.schema()] == ["label", "value"]
        assert source.row_count() == 0


def test_multiline_csv_fields_are_not_mistaken_for_broken_records(tmp_path: Path) -> None:
    path = write_text(tmp_path, "multiline.csv", 'label,value\n"two\nlines",3\n"a ""quote""",4\n')
    with DataSource(path) as source:
        assert source.fetch("SELECT * FROM data ORDER BY value") == [
            {"label": "two\nlines", "value": 3},
            {"label": 'a "quote"', "value": 4},
        ]


def test_json_schema_includes_columns_after_default_sample(tmp_path: Path) -> None:
    path = write_text(tmp_path, "late.jsonl", '{"a":1}\n' * 25000 + '{"a":2,"late":7}\n')
    with DataSource(path) as source:
        assert [name for name, _ in source.schema()] == ["a", "late"]
        assert source.scalar("SELECT late FROM data WHERE a = 2") == 7


def test_file_path_quotes_do_not_change_generated_sql(tmp_path: Path) -> None:
    path = write_text(tmp_path, "O'Brien; SELECT 1.csv", "value\n42\n")
    with DataSource(path) as source:
        assert source.fetch("SELECT * FROM data") == [{"value": 42}]


@pytest.mark.parametrize(
    "path",
    [
        "https://example.com/data.csv",
        "s3://bucket/data.parquet",
        "file:///tmp/data.csv",
        "\\\\server\\share\\data.csv",
        "//server/share/data.csv",
        "*.csv",
        "data?.csv",
        "data[12].csv",
        "bad\x00.csv",
    ],
)
def test_rejects_urls_unc_paths_globs_and_nul(path: str) -> None:
    with pytest.raises(ValueError):
        DataSource(path)


def test_rejects_directory_missing_file_and_unsupported_type(tmp_path: Path) -> None:
    with pytest.raises((ValueError, IsADirectoryError)):
        DataSource(tmp_path)
    with pytest.raises((ValueError, FileNotFoundError)):
        DataSource(tmp_path / "absent.csv")
    path = write_text(tmp_path, "database.db", "not an allowed type")
    with pytest.raises(ValueError, match="(?i)(unsupported|supported|extension|format)"):
        DataSource(path)


def test_rejects_glob_characters_introduced_by_resolving_a_link(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = write_text(tmp_path, "data[12].csv", "value\n1\n")
    alias = tmp_path / "alias.csv"
    # Resolve is the only substituted boundary: Windows often disallows test symlinks.
    with monkeypatch.context() as patch:
        patch.setattr(type(alias), "resolve", lambda self, strict=False: target)
        with pytest.raises(ValueError, match="(?i)(local|glob)"):
            DataSource(alias)


def test_quoted_identifier_selects_a_hostile_column_safely(tmp_path: Path) -> None:
    path = write_text(tmp_path, "quoted.csv", '"a""; DROP VIEW data;--",value\nsafe,2\n')
    column = 'a"; DROP VIEW data;--'
    assert quote_identifier(column) == '"a""; DROP VIEW data;--"'
    with DataSource(path) as source:
        assert source.scalar(f"SELECT {quote_identifier(column)} FROM data") == "safe"
        assert source.row_count() == 1


@pytest.mark.parametrize("name", ["", "bad\x00name", None, 123])
def test_rejects_invalid_identifiers(name: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        quote_identifier(name)  # type: ignore[arg-type]


def test_memory_and_thread_settings_apply_to_each_connection(tmp_path: Path) -> None:
    path = write_text(tmp_path, "settings.csv", "value\n1\n")
    with DataSource(path, memory_limit="128MB", threads=3) as source:
        assert source.scalar("SELECT current_setting('threads')") == 3
        limit = source.scalar("SELECT current_setting('memory_limit')")
        assert limit in {"122.0 MiB", "122.1 MiB"}
        assert source.scalar("SELECT current_setting('autoinstall_known_extensions')") is False


@pytest.mark.parametrize("threads", [0, -1, True, "2", 1.5])
def test_rejects_invalid_thread_configuration(tmp_path: Path, threads: object) -> None:
    path = write_text(tmp_path, "settings.csv", "value\n1\n")
    with pytest.raises((TypeError, ValueError)):
        DataSource(path, threads=threads)  # type: ignore[arg-type]


@pytest.mark.parametrize("memory_limit", ["", "not a memory size", "512MB'; INSTALL httpfs;--", None])
def test_rejects_invalid_memory_configuration(tmp_path: Path, memory_limit: object) -> None:
    path = write_text(tmp_path, "settings.csv", "value\n1\n")
    with pytest.raises((TypeError, ValueError, duckdb.Error)):
        DataSource(path, memory_limit=memory_limit)  # type: ignore[arg-type]


def test_connections_and_lifetimes_are_independent(tmp_path: Path) -> None:
    first_path = write_text(tmp_path, "first.csv", "value\n1\n")
    second_path = write_text(tmp_path, "second.csv", "value\n2\n")
    first = DataSource(first_path)
    with DataSource(second_path) as second:
        first.close()
        first.close()
        assert second.scalar("SELECT value FROM data") == 2
        with pytest.raises((RuntimeError, duckdb.Error)):
            first.row_count()


def test_context_manager_closes_when_the_consumer_raises(tmp_path: Path) -> None:
    path = write_text(tmp_path, "values.csv", "value\n1\n")
    source = DataSource(path)
    with pytest.raises(LookupError):
        with source:
            raise LookupError("consumer failed")
    with pytest.raises((RuntimeError, duckdb.Error)):
        source.fetch("SELECT * FROM data")


def test_xlsx_streams_first_sheet_to_temporary_local_file_and_cleans_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "workbook.xlsx"
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["label", "value"])
    sheet.append(["alpha", 4])
    sheet.append(["beta", 8])
    workbook.create_sheet("ignored").append(["unrelated"])
    workbook.save(path)
    workbook.close()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    with DataSource(path) as source:
        assert source.fetch("SELECT * FROM data ORDER BY value") == [
            {"label": "alpha", "value": 4},
            {"label": "beta", "value": 8},
        ]
        assert list(scratch.iterdir()), "conversion should live only for the source lifetime"
    assert list(scratch.iterdir()) == []


def test_failed_xlsx_conversion_removes_temporary_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("openpyxl")
    path = write_text(tmp_path, "broken.xlsx", "not an xlsx file")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    with pytest.raises((ValueError, duckdb.Error)):
        DataSource(path)
    assert list(scratch.iterdir()) == []


def test_xlsx_preserves_nulls_sparse_rows_booleans_and_dates(tmp_path: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "typed.xlsx"
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["label", "flag", "when", "optional"])
    sheet.append(["alpha", True, datetime(2024, 2, 3), "present"])
    sheet.append(["beta", False, datetime(2024, 2, 4)])
    workbook.save(path)
    workbook.close()
    with DataSource(path) as source:
        assert source.row_count() == 2
        rows = source.fetch("SELECT * FROM data ORDER BY label")
        assert rows[0]["flag"] is True
        assert rows[1]["flag"] is False
        assert rows[1]["optional"] is None
        assert isinstance(rows[0]["when"], (date, datetime))


def test_xlsx_header_only_sheet_retains_names_and_zero_rows(tmp_path: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "empty.xlsx"
    workbook = openpyxl.Workbook()
    workbook.active.append(["label", "value"])
    workbook.save(path)
    workbook.close()
    with DataSource(path) as source:
        assert source.schema() == [("label", "VARCHAR"), ("value", "VARCHAR")]
        assert source.row_count() == 0


@pytest.mark.parametrize("header", [["label", "label"], ["label", "LABEL"], [None, "value"]])
def test_xlsx_rejects_ambiguous_headers_and_cleans_conversion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, header: list[str | None]
) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    path = tmp_path / "headers.xlsx"
    workbook = openpyxl.Workbook()
    workbook.active.append(header)
    workbook.active.append(["alpha", 4])
    workbook.save(path)
    workbook.close()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    with pytest.raises(ValueError):
        DataSource(path)
    assert list(scratch.iterdir()) == []
