"""Behavioral checks for bounded, JSON-safe dataset profiles."""

from __future__ import annotations

import csv
import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, cast

import duckdb
import pytest

from agentviz.profile import profile_source
from agentviz.source import DataSource


class _DuckDBSource:
    """Exercise real SQL while retaining uncommon DuckDB-only data types."""

    def __init__(self, query: str) -> None:
        self.connection = duckdb.connect()
        self.connection.execute(f"CREATE VIEW data AS {query}")
        self.queries: list[str] = []

    def schema(self) -> list[tuple[str, str]]:
        return [(row[0], row[1]) for row in self.connection.execute("DESCRIBE data").fetchall()]

    def fetch(self, sql: str, parameters: list[Any] | None = None) -> list[dict[str, Any]]:
        self.queries.append(sql)
        result = self.connection.execute(sql, parameters)
        names = [column[0] for column in result.description]
        return [dict(zip(names, row, strict=True)) for row in result.fetchall()]

    def scalar(self, sql: str, parameters: list[Any] | None = None) -> Any:
        self.queries.append(sql)
        row = self.connection.execute(sql, parameters).fetchone()
        return row[0] if row else None

    def row_count(self) -> int:
        return int(self.scalar("SELECT COUNT(*) FROM data"))

    def close(self) -> None:
        self.connection.close()


@pytest.fixture
def sql_source() -> Iterator[Callable[[str], _DuckDBSource]]:
    sources: list[_DuckDBSource] = []

    def create(query: str) -> _DuckDBSource:
        source = _DuckDBSource(query)
        sources.append(source)
        return source

    yield create
    for source in sources:
        source.close()


def test_profiles_real_csv_with_exact_row_and_null_counts(tmp_path: Path) -> None:
    path = tmp_path / "private-name.csv"
    path.write_text("number,label\n1,alpha\n2,alpha\n,beta\n", encoding="utf-8")

    with DataSource(path) as source:
        profile = profile_source(source, dataset_id="sales")

    assert profile.dataset_id == "sales"
    assert profile.row_count == 3
    assert [(column.name, column.kind, column.null_count) for column in profile.columns] == [
        ("number", "numeric", 1),
        ("label", "categorical", 0),
    ]
    assert profile.columns[1].distinct_count == 2
    assert any("approx" in warning.lower() for warning in profile.warnings)
    assert str(path) not in profile.model_dump_json()
    assert "private-name" not in profile.model_dump_json()


@pytest.mark.parametrize(
    ("expression", "kind"),
    [
        ("1::TINYINT", "numeric"),
        ("1::SMALLINT", "numeric"),
        ("1::INTEGER", "numeric"),
        ("1::BIGINT", "numeric"),
        ("1::HUGEINT", "numeric"),
        ("1::UTINYINT", "numeric"),
        ("1::USMALLINT", "numeric"),
        ("1::UINTEGER", "numeric"),
        ("1::UBIGINT", "numeric"),
        ("1::UHUGEINT", "numeric"),
        ("1::FLOAT", "numeric"),
        ("1::DOUBLE", "numeric"),
        ("1::DECIMAL(20, 4)", "numeric"),
        ("TRUE", "boolean"),
        ("DATE '2026-11-26'", "temporal"),
        ("TIME '12:34:56'", "temporal"),
        ("TIMESTAMP '2026-11-26 12:34:56'", "temporal"),
        ("TIMESTAMPTZ '2026-11-26 12:34:56+00'", "temporal"),
        ("'example'::VARCHAR", "categorical"),
        ("'00000000-0000-0000-0000-000000000001'::UUID", "categorical"),
        ("[1, 2]", "other"),
        ("[1, 2]::INTEGER[2]", "other"),
        ("{'field': 1}", "other"),
        ("MAP([1], ['one'])", "other"),
        ("'abc'::BLOB", "other"),
    ],
)
def test_infers_kind_from_duckdb_type(
    sql_source: Callable[[str], _DuckDBSource], expression: str, kind: str
) -> None:
    source = sql_source(f"SELECT {expression} AS value")

    profile = profile_source(cast(DataSource, source))

    assert profile.dataset_id == "dataset"
    assert profile.columns[0].kind == kind
    assert profile.columns[0].dtype == source.schema()[0][1]


def test_profiles_nanosecond_parquet_time_as_temporal(tmp_path: Path) -> None:
    path = tmp_path / "nanosecond-time.parquet"
    with duckdb.connect() as connection:
        connection.execute(
            "COPY (SELECT '12:34:56.123456789'::TIME_NS AS clock) TO ? (FORMAT PARQUET)",
            [str(path)],
        )

    with DataSource(path) as source:
        profile = profile_source(source)

    assert profile.columns[0].dtype == "TIME_NS"
    assert profile.columns[0].kind == "temporal"
    assert profile.row_count == 1
    json.dumps(profile.model_dump(), allow_nan=False)


def test_preview_limits_rows_and_string_values(tmp_path: Path) -> None:
    path = tmp_path / "long.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "text"])
        writer.writerows((index, "x" * 500) for index in range(12))

    with DataSource(path) as source:
        profile = profile_source(source)

    assert profile.row_count == 12
    assert len(profile.preview) == 5
    assert all(len(row["text"]) <= 200 for row in profile.preview)
    assert any("truncat" in warning.lower() for warning in profile.warnings)


def test_preview_preserves_decimal_precision_and_iso_temporal_values(
    sql_source: Callable[[str], _DuckDBSource],
) -> None:
    source = sql_source(
        "SELECT DATE '2026-11-26' AS day, TIME '12:34:56' AS clock, "
        "TIMESTAMP '2026-11-26 12:34:56' AS moment, "
        "1234567890123456789012345678.1234567890::DECIMAL(38, 10) AS amount"
    )

    profile = profile_source(cast(DataSource, source))

    assert profile.preview == [
        {
            "day": "2026-11-26",
            "clock": "12:34:56",
            "moment": "2026-11-26T12:34:56",
            "amount": "1234567890123456789012345678.1234567890",
        }
    ]
    json.dumps(profile.model_dump(), allow_nan=False)


def test_preview_replaces_nonfinite_values_with_null_and_discloses_it(
    sql_source: Callable[[str], _DuckDBSource],
) -> None:
    source = sql_source(
        "SELECT 'NaN'::DOUBLE AS nan, 'Infinity'::DOUBLE AS positive, "
        "'-Infinity'::DOUBLE AS negative, 1.25::DOUBLE AS finite"
    )

    profile = profile_source(cast(DataSource, source))

    assert profile.preview == [{"nan": None, "positive": None, "negative": None, "finite": 1.25}]
    assert profile.columns[0].null_count == 0
    assert any("non-finite" in warning.lower() for warning in profile.warnings)
    json.dumps(profile.model_dump(), allow_nan=False)


def test_nested_preview_is_json_safe_and_string_bounded(
    sql_source: Callable[[str], _DuckDBSource],
) -> None:
    source = sql_source(
        "SELECT {'date': DATE '2026-11-26', 'labels': [repeat('x', 500)], "
        "'amount': 1.20::DECIMAL(3, 2), 'nonfinite': 'NaN'::DOUBLE} AS details, "
        "MAP([1], [DATE '2026-11-26']) AS mapping, 'abc'::BLOB AS binary"
    )

    profile = profile_source(cast(DataSource, source))

    row = profile.preview[0]
    assert row["details"]["date"] == "2026-11-26"
    assert row["details"]["amount"] == "1.20"
    assert row["details"]["nonfinite"] is None
    assert len(row["details"]["labels"][0]) <= 200
    assert row["mapping"] == {"1": "2026-11-26"}
    assert isinstance(row["binary"], str)
    json.dumps(profile.model_dump(), allow_nan=False)


def test_empty_dataset_preserves_schema_with_zero_counts(
    sql_source: Callable[[str], _DuckDBSource],
) -> None:
    source = sql_source("SELECT 1::INTEGER AS number, 'a' AS label WHERE FALSE")

    profile = profile_source(cast(DataSource, source))

    assert profile.row_count == 0
    assert profile.preview == []
    assert [(column.null_count, column.distinct_count) for column in profile.columns] == [(0, 0), (0, 0)]


def test_all_null_column_has_exact_null_count_and_no_distinct_values(
    sql_source: Callable[[str], _DuckDBSource],
) -> None:
    source = sql_source("SELECT NULL::DOUBLE AS value FROM range(4)")

    profile = profile_source(cast(DataSource, source))

    assert profile.row_count == 4
    assert profile.columns[0].null_count == 4
    assert profile.columns[0].distinct_count == 0


def test_quotes_adversarial_column_names(tmp_path: Path) -> None:
    path = tmp_path / "quoted.csv"
    hostile_name = 'a"; DROP VIEW data; --'
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([hostile_name, "select", "with space"])
        writer.writerow([1, "value", "safe"])

    with DataSource(path) as source:
        profile = profile_source(source)
        assert source.row_count() == 1

    assert [column.name for column in profile.columns] == [hostile_name, "select", "with space"]
    assert profile.preview[0][hostile_name] == 1


@pytest.mark.parametrize("columns", [200, 201])
def test_column_limit_is_enforced_before_data_scan(
    sql_source: Callable[[str], _DuckDBSource], columns: int
) -> None:
    source = sql_source("SELECT " + ", ".join(f"{index} AS c{index}" for index in range(columns)))

    if columns > 200:
        with pytest.raises(ValueError, match="200"):
            profile_source(cast(DataSource, source))
        assert source.queries == []
    else:
        assert len(profile_source(cast(DataSource, source)).columns) == 200


def test_profiles_all_column_statistics_in_one_aggregate_scan(
    sql_source: Callable[[str], _DuckDBSource],
) -> None:
    source = sql_source(
        "SELECT value AS a, value % 2 AS b, NULL::VARCHAR AS c, value * 2 AS d FROM range(100) t(value)"
    )

    profile = profile_source(cast(DataSource, source))

    assert profile.row_count == 100
    assert [column.null_count for column in profile.columns] == [0, 0, 100, 0]
    full_scans = [sql for sql in source.queries if "LIMIT" not in sql.upper()]
    assert len(full_scans) == 1
    assert len(source.queries) == 2
