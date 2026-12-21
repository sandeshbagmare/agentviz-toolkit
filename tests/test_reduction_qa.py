"""Independent large-enough reduction checks against real DuckDB sources."""

from __future__ import annotations

import csv
import math
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

import pytest

from agentviz.models import ChartRequest, Filter, QueryResult
from agentviz.query import query_chart
from agentviz.source import DataSource


def _write_csv(path: Path, columns: list[str], rows: list[list[Any]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def _assert_counts(result: QueryResult, source: int, filtered: int, limit: int) -> None:
    assert result.source_rows == source
    assert result.filtered_rows == filtered
    assert result.plotted_rows == len(result.rows)
    assert 0 < result.plotted_rows <= limit


@pytest.fixture(scope="module")
def points_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("reduction-points") / "points.csv"
    return _write_csv(
        path,
        ["position", "value", "series", "few_series", "category", "keep"],
        [
            [
                index,
                3 * index + 1,
                f"s{index % 83}",
                f"s{index % 3}",
                f"c{index % 97}",
                int(index % 5 != 0),
            ]
            for index in range(12_000)
        ],
    )


@pytest.mark.parametrize("max_points", [20, 40])
def test_scatter_samples_filtered_actual_points_deterministically(
    points_path: Path, max_points: int
) -> None:
    request = ChartRequest(
        chart_type="scatter",
        x="position",
        y="value",
        color="series",
        max_points=max_points,
        filters=[Filter(column="keep", op="eq", value=1)],
    )
    with DataSource(points_path, threads=2) as source:
        result = query_chart(source, request)
        repeat = query_chart(source, request)
    with DataSource(points_path, threads=2) as source:
        reopened = query_chart(source, request)

    _assert_counts(result, 12_000, 9_600, max_points)
    assert len(result.rows) == max_points
    assert result.rows == repeat.rows == reopened.rows
    assert len({row["x"] for row in result.rows}) == max_points
    for row in result.rows:
        assert row["x"] % 5 != 0
        assert row["y"] == 3 * row["x"] + 1
        assert row["color"] == f"s{row['x'] % 83}"
    assert "sampl" in result.strategy.lower()
    assert result.warnings


@pytest.mark.parametrize("max_points", [20, 40])
@pytest.mark.parametrize("temporal", [False, True])
def test_binned_line_mean_uses_original_unequal_groups(
    tmp_path: Path, max_points: int, temporal: bool
) -> None:
    # Every adjacent heavy/light pair has 39 zeroes and one 100, not a mean of 50.
    rows = [
        [
            date(2020, 1, 1) + timedelta(days=position) if temporal else position,
            0 if position % 2 == 0 else 100,
        ]
        for position in range(1_000)
        for _ in range(39 if position % 2 == 0 else 1)
    ]
    path = _write_csv(tmp_path / "unequal.csv", ["position", "value"], rows)
    outputs: dict[str, QueryResult] = {}
    aggregations: tuple[Literal["count", "sum", "mean"], ...] = ("count", "sum", "mean")
    with DataSource(path) as source:
        for aggregation in aggregations:
            outputs[aggregation] = query_chart(
                source,
                ChartRequest(
                    chart_type="line",
                    x="position",
                    y="value",
                    aggregation=aggregation,
                    max_points=max_points,
                ),
            )

    for result in outputs.values():
        _assert_counts(result, 20_000, 20_000, max_points)
        assert "bin" in result.strategy.lower()
        assert result.warnings
    counts = {row["x"]: row["y"] for row in outputs["count"].rows}
    sums = {row["x"]: row["y"] for row in outputs["sum"].rows}
    means = {row["x"]: row["y"] for row in outputs["mean"].rows}
    assert counts.keys() == sums.keys() == means.keys()
    assert sum(counts.values()) == len(rows)
    assert sum(sums.values()) == 50_000
    for position in counts:
        assert means[position] == pytest.approx(sums[position] / counts[position])
    assert any(0 < value < 5 for value in means.values())


@pytest.mark.parametrize("max_points", [20, 40])
@pytest.mark.parametrize("chart_type", ["line", "scatter", "box", "bar", "pie"])
@pytest.mark.parametrize("color", ["few_series", "series"])
def test_color_series_share_one_global_point_budget(
    points_path: Path,
    chart_type: Literal["line", "scatter", "box", "bar", "pie"],
    color: str,
    max_points: int,
) -> None:
    request = ChartRequest(
        chart_type=chart_type,
        x="position" if chart_type in {"line", "scatter"} else "category",
        y="value",
        color=color,
        max_points=max_points,
        top_k=200,
    )
    with DataSource(points_path) as source:
        result = query_chart(source, request)
    _assert_counts(result, 12_000, 12_000, max_points)
    assert result.warnings
    assert all("color" in row for row in result.rows)


@pytest.mark.parametrize("max_points", [20, 40])
def test_histogram_conserves_all_valid_filtered_values(tmp_path: Path, max_points: int) -> None:
    rows: list[list[Any]] = []
    valid_filtered = 0
    for index in range(12_000):
        keep = int(index % 5 != 0)
        value = (
            None
            if index % 17 == 0
            else float("nan")
            if index % 19 == 0
            else float("inf")
            if index % 23 == 0
            else float("-inf")
            if index % 29 == 0
            else index % 137 - 68
        )
        rows.append([value, keep])
        valid_filtered += int(bool(keep) and value is not None and math.isfinite(value))
    path = _write_csv(tmp_path / "histogram.csv", ["value", "keep"], rows)
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="histogram",
                x="value",
                bins=200,
                max_points=max_points,
                filters=[Filter(column="keep", op="eq", value=1)],
            ),
        )
    _assert_counts(result, 12_000, 9_600, max_points)
    assert sum(row["y"] for row in result.rows) == valid_filtered
    assert all(row["y"] >= 0 and int(row["y"]) == row["y"] for row in result.rows)
    assert all(math.isfinite(row["x"]) for row in result.rows)
    assert result.warnings


@pytest.mark.parametrize("max_points", [20, 40])
@pytest.mark.parametrize("aggregation", ["mean", "sum", "count"])
def test_heatmap_cells_are_exact_counts_even_with_numeric_y(
    tmp_path: Path, max_points: int, aggregation: Literal["mean", "sum", "count"]
) -> None:
    rows = [
        [f"category-{index % 4}", [10, 100, 1_000][index % 3], int(index % 7 != 0)]
        for index in range(12_000)
    ]
    expected = Counter((row[0], row[1]) for row in rows if row[2])
    path = _write_csv(tmp_path / "heatmap.csv", ["category", "level", "keep"], rows)
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="heatmap",
                x="category",
                y="level",
                aggregation=aggregation,
                max_points=max_points,
                filters=[Filter(column="keep", op="eq", value=1)],
            ),
        )
    _assert_counts(result, 12_000, sum(expected.values()), max_points)
    actual = {(row["x"], row["y"]): row["count"] for row in result.rows}
    assert actual == expected
    assert sum(actual.values()) == result.filtered_rows
    if aggregation != "count":
        assert any("count" in warning.lower() for warning in result.warnings)


@pytest.mark.parametrize("max_points", [20, 40])
def test_heatmap_cell_cap_preserves_counts_and_discloses_truncation(
    points_path: Path, max_points: int
) -> None:
    expected = Counter((f"c{index % 97}", f"s{index % 83}") for index in range(12_000))
    with DataSource(points_path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="heatmap",
                x="category",
                y="series",
                aggregation="count",
                max_points=max_points,
                top_k=200,
            ),
        )
    _assert_counts(result, 12_000, 12_000, max_points)
    actual = {(row["x"], row["y"]): row["count"] for row in result.rows}
    assert len(actual) == len(result.rows) == max_points
    assert all(count == expected[pair] for pair, count in actual.items())
    assert sum(actual.values()) == sum(sorted(expected.values(), reverse=True)[:max_points])
    disclosure = " ".join(result.warnings).lower()
    assert any(word in disclosure for word in ("top", "truncat", "limit"))


@pytest.mark.parametrize("max_points", [20, 40])
@pytest.mark.parametrize("top_k", [7, 200])
def test_bar_top_k_and_point_cap_disclose_truncation(
    tmp_path: Path, max_points: int, top_k: int
) -> None:
    rows = [[f"category-{index % 100:03}", index % 100 + 1] for index in range(12_000)]
    path = _write_csv(tmp_path / "bars.csv", ["category", "value"], rows)
    with DataSource(path) as source:
        result = query_chart(
            source,
            ChartRequest(
                chart_type="bar",
                x="category",
                y="value",
                aggregation="sum",
                top_k=top_k,
                max_points=max_points,
            ),
        )
    _assert_counts(result, 12_000, 12_000, max_points)
    limit = min(top_k, max_points, 100)
    assert result.rows == [
        {"x": f"category-{index:03}", "y": 120 * (index + 1)} for index in range(99, 99 - limit, -1)
    ]
    assert result.warnings
    disclosure = " ".join(result.warnings).lower()
    assert any(word in disclosure for word in ("top", "truncat", "limit"))
