"""Query contracts exercised against real local files and DuckDB."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import pytest

from agentviz.models import ChartRequest, Filter
from agentviz.query import query_chart
from agentviz.source import DataSource


def dataset(tmp_path: Path, columns: list[str], rows: list[list[object]]) -> Path:
    path = tmp_path / "input.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def test_bar_aggregates_filters_and_counts_original_rows(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["category", "value"], [["a", 2], ["a", 8], ["b", 9]])
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="bar",
                x="category",
                y="value",
                filters=[Filter(column="value", op="lt", value=9)],
            ),
        )
    assert result.rows == [{"x": "a", "y": 5.0}]
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 2, 1)


@pytest.mark.parametrize(
    ("aggregation", "want"),
    [("count", 3), ("sum", 16), ("mean", 16 / 3), ("min", 2), ("max", 10), ("median", 4)],
)
def test_bar_aggregations(tmp_path: Path, aggregation: str, want: float) -> None:
    path = dataset(tmp_path, ["category", "value"], [["a", 2], ["a", 4], ["a", 10]])
    with DataSource(path) as source:
        result = query_chart(
            source, ChartRequest(chart_type="bar", x="category", y="value", aggregation=aggregation)
        )
    assert result.rows[0]["y"] == pytest.approx(want)


def test_count_ignores_non_numeric_y(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["category", "words"], [["a", "hello"], ["a", "world"]])
    with DataSource(path) as source:
        result = query_chart(
            source, ChartRequest(chart_type="pie", x="category", y="words", aggregation="count")
        )
    assert result.rows == [{"x": "a", "y": 2}]


def test_top_k_limits_groups_across_color_series(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["category", "series", "value"], [["a", str(i), i] for i in range(40)])
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="bar", x="category", y="value", color="series", top_k=30, max_points=20
            ),
        )
    assert len(result.rows) == 20
    assert result.rows[0]["y"] == 39
    assert result.warnings
    assert result.plotted_rows == 20


@pytest.mark.parametrize(
    ("op", "value", "want"),
    [
        ("eq", 2, 1),
        ("ne", 2, 2),
        ("gt", 2, 1),
        ("gte", 2, 2),
        ("lt", 2, 1),
        ("lte", 2, 2),
        ("in", [1, 3], 2),
        ("in", [], 0),
        ("is_null", None, 1),
        ("not_null", None, 3),
        ("eq", None, 1),
        ("ne", None, 3),
    ],
)
def test_filter_operators(tmp_path: Path, op: str, value: object, want: int) -> None:
    path = dataset(tmp_path, ["category", "value"], [["a", 1], ["a", 2], ["a", 3], ["a", None]])
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="bar",
                x="category",
                aggregation="count",
                filters=[Filter(column="value", op=op, value=value)],
            ),
        )
    assert result.filtered_rows == want
    assert sum(row["y"] for row in result.rows) == want


def test_identifiers_and_filter_values_are_data(tmp_path: Path) -> None:
    column = 'odd"; DROP VIEW data; --'
    hostile = "x' OR 1=1 --"
    path = dataset(tmp_path, [column, "value"], [[hostile, 1], ["safe", 2]])
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="bar",
                x=column,
                aggregation="count",
                filters=[Filter(column=column, op="eq", value=hostile)],
            ),
        )
        assert source.row_count() == 2
        with pytest.raises(ValueError, match="column"):
            query_chart(source, ChartRequest(chart_type="bar", x="missing"))
        with pytest.raises(ValueError, match="column"):
            query_chart(
                source,
                ChartRequest(
                    chart_type="bar", x=column, filters=[Filter(column="missing", op="eq", value=1)]
                ),
            )
    assert result.rows == [{"x": hostile, "y": 1}]


def test_line_groups_repeated_x_within_each_color(tmp_path: Path) -> None:
    path = dataset(
        tmp_path, ["time", "value", "series"], [[1, 2, "a"], [1, 4, "a"], [1, 10, "b"], [2, 8, "a"]]
    )
    with DataSource(path) as source:
        result = query_chart(
            source, ChartRequest(chart_type="line", x="time", y="value", color="series")
        )
    assert result.rows == [
        {"x": 1, "y": 3.0, "color": "a"},
        {"x": 1, "y": 10.0, "color": "b"},
        {"x": 2, "y": 8.0, "color": "a"},
    ]


def test_line_bins_reaggregate_original_rows_for_weighted_mean(tmp_path: Path) -> None:
    rows = [[0, 0]] * 1000 + [[i, 100] for i in range(1, 40)]
    path = dataset(tmp_path, ["time", "value"], rows)
    with DataSource(path) as source:
        result = query_chart(
            source, ChartRequest(chart_type="line", x="time", y="value", max_points=20)
        )
    assert len(result.rows) == 20
    assert result.rows[0]["y"] == pytest.approx(100 / 1001)
    assert (result.source_rows, result.filtered_rows) == (1039, 1039)
    assert "bin" in result.strategy.lower()
    assert result.warnings


def test_line_bounds_all_series_together(tmp_path: Path) -> None:
    path = dataset(
        tmp_path,
        ["time", "value", "series"],
        [[i, i, str(c)] for i in range(40) for c in range(30)],
    )
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(chart_type="line", x="time", y="value", color="series", max_points=20),
        )
    assert len(result.rows) <= 20
    assert result.warnings


def test_temporal_line_bins_return_json_safe_centers(tmp_path: Path) -> None:
    from datetime import date, timedelta

    path = dataset(
        tmp_path, ["day", "value"], [[date(2020, 1, 1) + timedelta(days=i), i] for i in range(40)]
    )
    with DataSource(path) as source:
        result = query_chart(
            source, ChartRequest(chart_type="line", x="day", y="value", max_points=20)
        )
    assert len(result.rows) <= 20
    assert all(isinstance(row["x"], str) and row["x"].startswith("2020-") for row in result.rows)
    json.dumps(result.rows, allow_nan=False)


@pytest.mark.parametrize("chart_type", ["scatter", "box"])
def test_samples_are_bounded_repeatable_actual_rows(tmp_path: Path, chart_type: str) -> None:
    path = dataset(tmp_path, ["x", "value", "series"], [[i, i * i, str(i % 3)] for i in range(400)])
    request = ChartRequest(
        chart_type=chart_type,
        x="x" if chart_type == "scatter" else None,
        y="value",
        color="series",
        max_points=20,
    )
    with DataSource(path, threads=2) as source:
        first = query_chart(source, request)
        second = query_chart(source, request)
    assert first.rows == second.rows
    assert len(first.rows) == 20
    assert len({row["y"] for row in first.rows}) == 20
    if chart_type == "scatter":
        assert all(row["y"] == row["x"] ** 2 for row in first.rows)
    assert "sample" in first.strategy.lower()
    assert first.warnings


def test_histogram_exact_counts_include_maximum(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["value"], [[0], [0], [1], [2], [3], [4], [None]])
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value", bins=2))
    assert [(row["x"], row["y"]) for row in result.rows] == [(1, 3), (3, 3)]
    assert sum(row["y"] for row in result.rows) == 6
    assert result.filtered_rows == 7
    assert result.warnings


def test_histogram_constant_and_empty_data(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["value"], [[5], [5], [5]])
    with DataSource(path) as source:
        constant = query_chart(source, ChartRequest(chart_type="histogram", x="value"))
        empty = query_chart(
            source,
            ChartRequest(
                chart_type="histogram",
                x="value",
                filters=[Filter(column="value", op="gt", value=10)],
            ),
        )
    assert constant.rows[0]["x"] == 5
    assert constant.rows[0]["y"] == 3
    assert empty.rows == []
    assert empty.filtered_rows == 0


def test_histogram_respects_max_points_when_bins_is_larger(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["value"], [[i] for i in range(100)])
    with DataSource(path) as source:
        result = query_chart(
            source, ChartRequest(chart_type="histogram", x="value", bins=100, max_points=20)
        )
    assert len(result.rows) <= 20
    assert sum(row["y"] for row in result.rows) == 100


def test_heatmap_is_always_counts_with_warning(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["a", "b"], [["x", "z"], ["x", "z"], ["x", "q"]])
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="heatmap", x="a", y="b"))
    assert sorted(result.rows, key=lambda row: row["y"]) == [
        {"x": "x", "y": "q", "count": 1},
        {"x": "x", "y": "z", "count": 2},
    ]
    assert any("count" in warning.lower() for warning in result.warnings)


def test_null_nonfinite_points_are_dropped_with_honest_counts(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["x", "value"], [[1, 2], [2, "NaN"], [3, "inf"], [None, 4], [4, None]])
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="scatter", x="x", y="value"))
    assert result.rows == [{"x": 1, "y": 2.0}]
    assert result.filtered_rows == 5
    assert result.plotted_rows == 1
    assert result.warnings
    assert all(math.isfinite(row["y"]) for row in result.rows)
    json.dumps(result.rows, allow_nan=False)


def test_histogram_all_null_csv_is_empty_not_a_type_error(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["value"], [[None], [None]])
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value"))
    assert result.rows == []
    assert result.filtered_rows == 2
    assert result.warnings


def test_timestamp_with_zone_does_not_require_pytz(tmp_path: Path) -> None:
    path = dataset(
        tmp_path, ["day", "value"], [["2020-01-01T00:00:00Z", 2], ["2020-01-02T00:00:00Z", 4]]
    )
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="line", x="day", y="value"))
    assert len(result.rows) == 2
    assert result.rows[0]["x"].startswith("2020-01-01")
    assert any("UTC" in warning for warning in result.warnings)
    json.dumps(result.rows, allow_nan=False)


def test_histogram_extreme_finite_range_counts_every_value(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["value"], [[-1e308], [0.0], [1e308]])
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value", bins=2))
    assert [row["y"] for row in result.rows] == [1, 2]
    assert all(math.isfinite(row["x"]) for row in result.rows)


def test_histogram_integer_edges_belong_to_the_next_bin(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["value"], [[i] for i in range(11)])
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value", bins=10))
    assert [row["y"] for row in result.rows] == [1, 1, 1, 1, 1, 1, 1, 1, 1, 2]


def test_line_count_ignores_y_and_preserves_all_rows_in_bins(tmp_path: Path) -> None:
    path = dataset(
        tmp_path, ["time", "words"], [[i, None if i % 2 else "text"] for i in range(100)]
    )
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="line", x="time", y="words", aggregation="count", max_points=20
            ),
        )
    assert len(result.rows) == 20
    assert sum(row["y"] for row in result.rows) == 100
    assert result.filtered_rows == 100


def test_heatmap_truncation_preserves_axis_aliases(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["a", "b"], [[i, str(i)] for i in range(40)])
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(chart_type="heatmap", x="a", y="b", aggregation="count", max_points=20),
        )
    assert 0 < len(result.rows) <= 20
    assert len({row["x"] for row in result.rows}) * len({row["y"] for row in result.rows}) <= 20
    assert all(set(row) == {"x", "y", "count"} for row in result.rows)
    assert any("truncated" in warning.lower() for warning in result.warnings)


@pytest.mark.parametrize("chart_type", ["auto", "scatter", "line", "histogram"])
def test_query_rejects_unplanned_or_incompatible_axes(tmp_path: Path, chart_type: str) -> None:
    path = dataset(tmp_path, ["words"], [["hello"], ["world"]])
    with DataSource(path) as source:
        with pytest.raises(ValueError):
            query_chart(source, ChartRequest(chart_type=chart_type, x="words", y="words"))


def test_sparse_heatmap_caps_the_cartesian_grid_not_only_pairs(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["a", "b"], [[i, i] for i in range(2500)])
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="heatmap",
                x="a",
                y="b",
                max_points=2000,
                filters=[Filter(column="a", op="lt", value=2000)],
            ),
        )
    grid_size = len({row["x"] for row in result.rows}) * len({row["y"] for row in result.rows})
    assert 0 < grid_size <= 2000
    assert result.source_rows == 2500
    assert result.filtered_rows == 2000
    assert result.plotted_rows == len(result.rows)
    assert all(row["count"] == 1 for row in result.rows)
    assert any(
        "axes" in warning.lower() and "excluded" in warning.lower() for warning in result.warnings
    )


def test_heatmap_axis_reduction_retains_high_count_categories(tmp_path: Path) -> None:
    path = dataset(tmp_path, ["a", "b"], [[i, i] for i in range(40)] + [[999, 999]] * 50)
    request = ChartRequest(chart_type="heatmap", x="a", y="b", max_points=20)
    with DataSource(path) as source:
        first = query_chart(source, request)
        second = query_chart(source, request)
    assert first.rows == second.rows
    assert {"x": 999, "y": 999, "count": 50} in first.rows
    assert len({row["x"] for row in first.rows}) * len({row["y"] for row in first.rows}) <= 20
    assert first.filtered_rows == 90


@pytest.mark.parametrize("values", [[2**53, 2**53 + 1], [0.0, 5e-324]])
def test_histogram_collapses_indistinguishable_centers_with_disclosure(
    tmp_path: Path, values: list[int | float]
) -> None:
    path = dataset(tmp_path, ["value"], [[value] for value in values])
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value", bins=2))
    assert len(result.rows) == 1
    assert result.rows[0]["y"] == 2
    assert any(
        "precision" in warning.lower() and "one bin" in warning.lower()
        for warning in result.warnings
    )
