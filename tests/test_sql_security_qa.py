"""Adversarial SQL boundaries checked through real DuckDB and public APIs."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from html import escape
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from agentviz.engine import Visualizer
from agentviz.models import ChartRequest, Filter, QueryResult
from agentviz.query import query_chart
from agentviz.source import DataSource, quote_identifier

X_COLUMN = 'category"; DROP TABLE sql_security_guard; --'
Y_COLUMN = 'amount") FROM data; DROP VIEW data; --'
COLOR_COLUMN = 'series"; SELECT 999; --'
SCORE_COLUMN = 'score" OR TRUE; --'
TEXT_COLUMN = 'text"; DROP TABLE sql_security_guard; --'
HEADERS = ["row_id", X_COLUMN, Y_COLUMN, COLOR_COLUMN, SCORE_COLUMN, TEXT_COLUMN]
ROWS = [
    [1, "alpha", 10, "red", 1, "ordinary"],
    [2, "alpha", 20, "red", 2, "x' OR TRUE --"],
    [3, "beta", 30, "blue", 3, "x'); DROP TABLE sql_security_guard; --"],
    [4, "beta", 40, "blue", 4, "x'; DROP VIEW data; --"],
    [5, "gamma", 50, "green", None, None],
    [6, "gamma", 60, "green", 2, "O'Reilly"],
]
ATTACK_VALUES = [
    "x' OR TRUE --",
    "x'); DROP TABLE sql_security_guard; --",
    "x'; DROP VIEW data; --",
    "x' UNION ALL SELECT 'leaked' --",
    'x"; SELECT current_database(); --',
    "O'Reilly",
]


def _write_csv(path: Path, columns: list[str], rows: list[list[Any]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def _add_guard(source: DataSource) -> None:
    source.scalar("CREATE TABLE sql_security_guard AS SELECT 731 AS sentinel")


def _assert_guard(source: DataSource, expected_rows: int) -> None:
    assert source.row_count() == expected_rows
    assert source.fetch("SELECT sentinel FROM sql_security_guard") == [{"sentinel": 731}]


@pytest.fixture
def security_csv(tmp_path: Path) -> Path:
    return _write_csv(tmp_path / "adversarial.csv", HEADERS, ROWS)


@pytest.fixture
def guarded_source(security_csv: Path) -> Iterator[DataSource]:
    with DataSource(security_csv) as source:
        _add_guard(source)
        yield source


def _assert_selected_ids(result: QueryResult, expected: list[int], source_rows: int) -> None:
    assert sorted(result.rows, key=lambda row: row["x"]) == [
        {"x": row_id, "y": 1} for row_id in expected
    ]
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (
        source_rows,
        len(expected),
        len(expected),
    )


@pytest.mark.parametrize(
    "column",
    [
        "select",
        "with spaces",
        'a"b',
        'a"; DROP TABLE sql_security_guard; --',
        'a") FROM data; DROP VIEW data; --',
        "x\nFROM data --",
        "bracket] and `backtick`",
        "数値",
    ],
)
def test_quote_identifier_addresses_one_literal_column(column: str, tmp_path: Path) -> None:
    path = tmp_path / "quoted.json"
    path.write_text(json.dumps([{column: 17}, {column: 29}]), encoding="utf-8")
    with DataSource(path) as source:
        _add_guard(source)
        assert [name for name, _ in source.schema()] == [column]
        assert source.fetch(f"SELECT {quote_identifier(column)} AS actual FROM data") == [
            {"actual": 17},
            {"actual": 29},
        ]
        _assert_guard(source, 2)


@pytest.mark.parametrize("payload", ATTACK_VALUES)
def test_datasource_parameter_values_cannot_change_query_or_drop_tables(
    guarded_source: DataSource, payload: str,
) -> None:
    assert guarded_source.fetch("SELECT ? AS literal", [payload]) == [{"literal": payload}]
    assert guarded_source.scalar("SELECT ?", [payload]) == payload
    _assert_guard(guarded_source, len(ROWS))


def test_query_quotes_x_y_color_and_filter_identifiers(guarded_source: DataSource) -> None:
    result = query_chart(
        guarded_source,
        ChartRequest(
            chart_type="bar", x=X_COLUMN, y=Y_COLUMN, color=COLOR_COLUMN,
            aggregation="sum", filters=[Filter(column=SCORE_COLUMN, op="gte", value=2)],
        ),
    )
    assert sorted(result.rows, key=lambda row: row["x"]) == [
        {"x": "alpha", "y": 20, "color": "red"},
        {"x": "beta", "y": 70, "color": "blue"},
        {"x": "gamma", "y": 60, "color": "green"},
    ]
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (6, 4, 3)
    _assert_guard(guarded_source, len(ROWS))


@pytest.mark.parametrize("payload", ATTACK_VALUES)
@pytest.mark.parametrize("op", ["eq", "ne", "gt", "gte", "lt", "lte", "in"])
def test_sql_fragments_in_every_comparison_are_literal_values(
    payload: str, op: str, tmp_path: Path,
) -> None:
    labels = ["aaa", payload, "zzz"]
    comparisons = {
        "eq": lambda value: value == payload,
        "ne": lambda value: value != payload,
        "gt": lambda value: value > payload,
        "gte": lambda value: value >= payload,
        "lt": lambda value: value < payload,
        "lte": lambda value: value <= payload,
        "in": lambda value: value in [payload],
    }
    expected = [index for index, value in enumerate(labels, start=1) if comparisons[op](value)]
    path = _write_csv(
        tmp_path / "values.csv", ["row_id", TEXT_COLUMN],
        [[index, value] for index, value in enumerate(labels, start=1)],
    )
    condition = Filter.model_validate({
        "column": TEXT_COLUMN, "op": op, "value": [payload] if op == "in" else payload,
    })
    with DataSource(path) as source:
        _add_guard(source)
        result = query_chart(
            source, ChartRequest(chart_type="bar", x="row_id", aggregation="count", filters=[condition]),
        )
        _assert_selected_ids(result, expected, 3)
        _assert_guard(source, 3)
        assert source.fetch("SELECT row_id FROM data ORDER BY row_id") == [
            {"row_id": 1}, {"row_id": 2}, {"row_id": 3},
        ]


@pytest.mark.parametrize(
    ("op", "value", "expected"),
    [
        ("eq", 2, [2, 6]),
        ("ne", 2, [1, 3, 4]),
        ("gt", 2, [3, 4]),
        ("gte", 2, [2, 3, 4, 6]),
        ("lt", 2, [1]),
        ("lte", 2, [1, 2, 6]),
        ("in", [1, 3], [1, 3]),
        ("in", [], []),
        ("is_null", None, [5]),
        ("not_null", None, [1, 2, 3, 4, 6]),
        ("eq", None, [5]),
        ("ne", None, [1, 2, 3, 4, 6]),
    ],
)
def test_every_filter_operator_returns_exact_rows_and_disclosed_counts(
    guarded_source: DataSource, op: str, value: Any, expected: list[int],
) -> None:
    condition = Filter.model_validate({"column": SCORE_COLUMN, "op": op, "value": value})
    result = query_chart(
        guarded_source,
        ChartRequest(chart_type="bar", x="row_id", aggregation="count", filters=[condition]),
    )
    _assert_selected_ids(result, expected, len(ROWS))
    _assert_guard(guarded_source, len(ROWS))


@pytest.mark.parametrize(("op", "expected"), [("is_null", [5]), ("not_null", [1, 2, 3, 4, 6])])
def test_null_operators_cannot_execute_an_unused_value(
    guarded_source: DataSource, op: str, expected: list[int],
) -> None:
    condition = Filter.model_validate({"column": SCORE_COLUMN, "op": op, "value": ATTACK_VALUES[1]})
    result = query_chart(
        guarded_source,
        ChartRequest(chart_type="bar", x="row_id", aggregation="count", filters=[condition]),
    )
    _assert_selected_ids(result, expected, len(ROWS))
    _assert_guard(guarded_source, len(ROWS))


def test_multiple_filters_intersect_instead_of_widening_results(guarded_source: DataSource) -> None:
    result = query_chart(
        guarded_source,
        ChartRequest(
            chart_type="bar", x="row_id", aggregation="count",
            filters=[
                Filter(column=SCORE_COLUMN, op="gte", value=2),
                Filter(column=SCORE_COLUMN, op="lte", value=3),
                Filter(column=TEXT_COLUMN, op="in", value=[ATTACK_VALUES[0], ATTACK_VALUES[1]]),
            ],
        ),
    )
    _assert_selected_ids(result, [2, 3], len(ROWS))
    _assert_guard(guarded_source, len(ROWS))


@pytest.mark.parametrize("field", ["x", "y", "color", "filter"])
@pytest.mark.parametrize(
    "unknown", ["missing", "SUM(row_id)", 'row_id"; DROP TABLE sql_security_guard; --'],
)
def test_unknown_identifiers_and_sql_expressions_are_rejected(
    guarded_source: DataSource, field: str, unknown: str,
) -> None:
    values: dict[str, Any] = {
        "chart_type": "bar", "x": X_COLUMN, "y": Y_COLUMN, "color": COLOR_COLUMN,
        "aggregation": "sum",
    }
    if field == "filter":
        values["filters"] = [{"column": unknown, "op": "eq", "value": 1}]
    else:
        values[field] = unknown
    with pytest.raises(ValueError, match="[Cc]olumn"):
        query_chart(guarded_source, ChartRequest.model_validate(values))
    _assert_guard(guarded_source, len(ROWS))


@pytest.mark.parametrize("collection", [list, tuple])
def test_in_filter_accepts_exactly_one_thousand_bound_values(
    guarded_source: DataSource, collection: type,
) -> None:
    values = collection([*range(1000, 1999), 2])
    condition = Filter(column="row_id", op="in", value=values)
    assert len(condition.value) == 1000
    result = query_chart(
        guarded_source, ChartRequest(chart_type="bar", x="row_id", aggregation="count", filters=[condition]),
    )
    _assert_selected_ids(result, [2], len(ROWS))
    _assert_guard(guarded_source, len(ROWS))


def test_in_filter_binds_a_malicious_value_at_the_collection_boundary(guarded_source: DataSource) -> None:
    values = [f"unmatched-{index}" for index in range(999)] + [ATTACK_VALUES[1]]
    result = query_chart(
        guarded_source,
        ChartRequest(
            chart_type="bar", x="row_id", aggregation="count",
            filters=[Filter(column=TEXT_COLUMN, op="in", value=values)],
        ),
    )
    _assert_selected_ids(result, [3], len(ROWS))
    _assert_guard(guarded_source, len(ROWS))


@pytest.mark.parametrize("value", [[0] * 1001, tuple(range(1001)), "SELECT row_id FROM data", 1, None])
def test_in_filter_rejects_unbounded_or_noncollection_values(value: Any) -> None:
    with pytest.raises(ValidationError):
        ChartRequest.model_validate({"filters": [{"column": "row_id", "op": "in", "value": value}]})


@pytest.mark.parametrize("field", ["sql", "query", "where", "order_by", "python", "code"])
def test_chart_request_has_no_arbitrary_executable_field(field: str) -> None:
    with pytest.raises(ValidationError) as caught:
        ChartRequest.model_validate({field: "DROP TABLE sql_security_guard"})
    assert any(error["loc"] == (field,) and error["type"] == "extra_forbidden" for error in caught.value.errors())


@pytest.mark.parametrize(
    "values",
    [
        {"aggregation": "sum); DROP TABLE sql_security_guard; --"},
        {"chart_type": "bar; DROP TABLE sql_security_guard; --"},
        {"filters": [{"column": "row_id", "op": "= 1 OR TRUE --", "value": 1}]},
        {"filters": [{"column": "row_id", "op": "eq", "value": 1, "sql": "DROP VIEW data"}]},
    ],
)
def test_execution_and_filter_operations_are_allowlisted(values: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ChartRequest.model_validate(values)


def test_visualizer_keeps_sql_headers_and_values_as_data(tmp_path: Path) -> None:
    payload = ATTACK_VALUES[1]
    path = _write_csv(
        tmp_path / "engine.csv", [X_COLUMN, Y_COLUMN, COLOR_COLUMN],
        [[payload, 10, "red"], [payload, 5, "red"], ["safe", 100, "blue"]],
    )
    original_bytes = path.read_bytes()
    visualizer = Visualizer(output_dir=tmp_path / "artifacts", allowed_roots=[tmp_path])
    profile = visualizer.register(path, dataset_id="sql-qa")
    assert [column.name for column in profile.columns] == [X_COLUMN, Y_COLUMN, COLOR_COLUMN]
    result = visualizer.chart("sql-qa", {
        "chart_type": "bar", "x": X_COLUMN, "y": Y_COLUMN, "color": COLOR_COLUMN,
        "aggregation": "sum", "filters": [{"column": X_COLUMN, "op": "eq", "value": payload}],
    })
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 2, 1)
    assert result.figure["data"][0]["x"] == [escape(payload, quote=True)]
    assert result.figure["data"][0]["y"] == [15]
    assert json.loads(Path(result.json_path).read_text(encoding="utf-8")) == result.figure
    assert Path(result.html_path).is_file()
    assert path.read_bytes() == original_bytes
    with DataSource(path) as source:
        assert source.row_count() == 3
        assert source.scalar(f"SELECT SUM({quote_identifier(Y_COLUMN)}) FROM data") == 115
    again = visualizer.chart("sql-qa", {"chart_type": "bar", "x": X_COLUMN, "aggregation": "count"})
    assert (again.source_rows, again.filtered_rows, again.plotted_rows) == (3, 3, 2)


def test_visualizer_rejects_arbitrary_sql_before_artifact_creation(
    security_csv: Path, tmp_path: Path,
) -> None:
    output = tmp_path / "rejected-artifacts"
    visualizer = Visualizer(output_dir=output)
    visualizer.register(security_csv, dataset_id="sql-qa")
    with pytest.raises(ValidationError):
        visualizer.chart("sql-qa", {"chart_type": "bar", "x": X_COLUMN, "sql": "DROP VIEW data"})
    assert not output.exists() or list(output.iterdir()) == []
    with DataSource(security_csv) as source:
        assert source.row_count() == len(ROWS)
        assert source.fetch("SELECT row_id FROM data ORDER BY row_id") == [
            {"row_id": row_id} for row_id in range(1, len(ROWS) + 1)
        ]
