"""Independent real-file edge cases for the public charting contracts."""

from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb
import pytest

from agentviz import ChartRequest, Filter, Visualizer
from agentviz.planner import plan_chart
from agentviz.profile import profile_source
from agentviz.query import query_chart
from agentviz.source import DataSource


def _csv(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "edge.csv"
    path.write_text(content, encoding="utf-8")
    return path


def _parquet(tmp_path: Path, select_sql: str) -> Path:
    """Retain explicit types where CSV inference cannot represent the case."""
    path = tmp_path / "edge.parquet"
    with duckdb.connect() as connection:
        connection.sql(select_sql).write_parquet(str(path))
    return path


@pytest.mark.parametrize("content", ["", "label,value\n"], ids=["empty", "header-only"])
def test_empty_csv_has_zero_rows_and_cannot_create_chart(tmp_path: Path, content: str) -> None:
    path = _csv(tmp_path, content)
    output = tmp_path / "artifacts"
    visualizer = Visualizer(output_dir=output)

    profile = visualizer.register(path)

    assert profile.row_count == 0
    assert profile.preview == []
    with pytest.raises(ValueError, match="(?i)empty|zero|no.*rows|plottable"):
        visualizer.chart(profile.dataset_id)
    assert not output.exists() or not list(output.iterdir())


def test_all_null_numeric_is_profiled_but_not_auto_plotted(tmp_path: Path) -> None:
    path = _parquet(tmp_path, "SELECT NULL::DOUBLE AS value FROM range(3)")
    with DataSource(path) as source:
        profile = profile_source(source)

    column = profile.columns[0]
    assert (profile.row_count, column.kind, column.null_count, column.distinct_count) == (
        3, "numeric", 3, 0,
    )
    for request in [ChartRequest(), ChartRequest(chart_type="histogram", x="value")]:
        with pytest.raises(ValueError, match="(?i)null|plottable"):
            plan_chart(profile, request)


def test_all_null_histogram_query_has_no_invented_bin_or_count(tmp_path: Path) -> None:
    path = _parquet(tmp_path, "SELECT NULL::DOUBLE AS value FROM range(4)")
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value"))

    assert result.rows == []
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (4, 4, 0)
    assert result.warnings


def test_auto_skips_all_null_measure_and_counts_available_categories(tmp_path: Path) -> None:
    path = _parquet(
        tmp_path,
        "SELECT label, NULL::DOUBLE AS value FROM (VALUES ('a'), ('a'), ('b')) AS t(label)",
    )
    with DataSource(path) as source:
        planned = plan_chart(profile_source(source), ChartRequest())
        result = query_chart(source, planned)

    assert (planned.chart_type, planned.x, planned.y, planned.aggregation) == (
        "bar", "label", None, "count",
    )
    assert {row["x"]: row["y"] for row in result.rows} == {"a": 2, "b": 1}
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 3, 2)


@pytest.mark.parametrize("chart_type", ["bar", "pie", "line"])
def test_count_aggregation_ignores_an_existing_all_null_y(
    tmp_path: Path, chart_type: str,
) -> None:
    path = _parquet(
        tmp_path,
        "SELECT x, NULL::DOUBLE AS value FROM (VALUES (1), (1), (2)) AS t(x)",
    )
    with DataSource(path) as source:
        request = plan_chart(
            profile_source(source),
            ChartRequest.model_validate(
                {"chart_type": chart_type, "x": "x", "y": "value", "aggregation": "count"},
            ),
        )
        result = query_chart(source, request)

    assert {row["x"]: row["y"] for row in result.rows} == {1: 2, 2: 1}
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 3, 2)


def test_constant_negative_histogram_has_one_exact_bin(tmp_path: Path) -> None:
    path = _parquet(tmp_path, "SELECT -12.5::DOUBLE AS value FROM range(7)")
    with DataSource(path) as source:
        request = plan_chart(profile_source(source), ChartRequest(max_points=20))
        result = query_chart(source, request)

    assert request.chart_type == "histogram"
    assert len(result.rows) == result.plotted_rows == 1
    assert result.rows[0]["x"] == -12.5
    assert result.rows[0]["y"] == 7
    assert (result.source_rows, result.filtered_rows) == (7, 7)


def test_negative_histogram_counts_include_both_extremes(tmp_path: Path) -> None:
    path = _csv(tmp_path, "value\n-10\n-5\n-0.5\n0\n")
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value", bins=2))

    assert len(result.rows) == result.plotted_rows == 2
    assert sum(row["y"] for row in result.rows) == 4
    assert min(row["x"] for row in result.rows) < 0
    assert all(math.isfinite(row["x"]) for row in result.rows)
    assert (result.source_rows, result.filtered_rows) == (4, 4)


@pytest.fixture
def nonfinite_csv(tmp_path: Path) -> Path:
    return _csv(
        tmp_path,
        "row,group,value\n1,a,10\n2,a,NaN\n3,a,inf\n4,a,-inf\n5,a,\n6,a,20\n",
    )


def test_nonfinite_preview_is_strict_json_with_conversion_notice(nonfinite_csv: Path) -> None:
    with DataSource(nonfinite_csv) as source:
        profile = profile_source(source)

    assert profile.row_count == 6
    assert [row["value"] for row in profile.preview] == [10.0, None, None, None, None]
    assert any("finite" in warning.lower() for warning in profile.warnings)
    json.dumps(profile.model_dump(mode="json"), allow_nan=False)


@pytest.mark.parametrize("chart_type", ["scatter", "histogram", "bar"])
def test_nonfinite_values_are_excluded_before_numeric_operations(
    nonfinite_csv: Path, chart_type: str,
) -> None:
    if chart_type == "scatter":
        request = ChartRequest(chart_type="scatter", x="row", y="value")
    elif chart_type == "bar":
        request = ChartRequest(chart_type="bar", x="group", y="value", aggregation="mean")
    else:
        request = ChartRequest(chart_type="histogram", x="value", bins=2)
    with DataSource(nonfinite_csv) as source:
        result = query_chart(source, request)

    assert (result.source_rows, result.filtered_rows) == (6, 6)
    assert result.plotted_rows == len(result.rows)
    assert any(
        any(term in warning.lower() for term in ("null", "finite", "invalid", "exclu", "drop"))
        for warning in result.warnings
    )
    if chart_type == "scatter":
        assert sorted((row["x"], row["y"]) for row in result.rows) == [(1, 10), (6, 20)]
    elif chart_type == "bar":
        assert result.rows == [{"x": "a", "y": 15.0}]
    else:
        assert sum(row["y"] for row in result.rows) == 2
    json.dumps(result.rows, allow_nan=False)


def test_only_nonfinite_histogram_has_no_fabricated_zero_values(tmp_path: Path) -> None:
    path = _parquet(
        tmp_path,
        "SELECT value FROM (VALUES ('NaN'::DOUBLE), ('Infinity'::DOUBLE), "
        "('-Infinity'::DOUBLE)) AS t(value)",
    )
    with DataSource(path) as source:
        result = query_chart(source, ChartRequest(chart_type="histogram", x="value"))

    assert result.rows == []
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 3, 0)
    assert result.warnings


def test_unicode_labels_and_negative_sums_survive_public_artifacts(tmp_path: Path) -> None:
    path = _csv(tmp_path, "地域,売上 (€)\n東京,10\n東京,20\nमहाराष्ट्र,-5\n")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    profile = visualizer.register(path, dataset_id="unicode")

    result = visualizer.chart(
        profile.dataset_id,
        {"chart_type": "bar", "x": "地域", "y": "売上 (€)", "aggregation": "sum"},
    )

    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 3, 2)
    bars = result.figure["data"][0]
    assert dict(zip(bars["x"], bars["y"], strict=True)) == {"東京": 30, "महाराष्ट्र": -5}
    assert json.loads(Path(result.json_path).read_text(encoding="utf-8")) == result.figure
    html = Path(result.html_path).read_text(encoding="utf-8")
    for disclosure in ("Source rows: 3", "Filtered rows: 3", "Plotted rows: 2"):
        assert disclosure in html
    json.dumps(result.figure, allow_nan=False)


def test_leap_day_dates_remain_temporal_and_repeated_dates_aggregate(tmp_path: Path) -> None:
    path = _parquet(
        tmp_path,
        "SELECT * FROM (VALUES (DATE '2024-02-29', 1), (DATE '2024-02-29', 3), "
        "(DATE '2024-03-01', 10)) AS t(day, value)",
    )
    with DataSource(path) as source:
        profile = profile_source(source)
        request = plan_chart(profile, ChartRequest())
        result = query_chart(source, request)

    assert profile.columns[0].kind == "temporal"
    assert profile.preview[0]["day"] == "2024-02-29"
    assert (request.chart_type, request.x, request.y) == ("line", "day", "value")
    assert result.rows == [{"x": "2024-02-29", "y": 2.0}, {"x": "2024-03-01", "y": 10.0}]
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 3, 2)
    json.dumps(result.rows, allow_nan=False)


def test_boolean_axis_is_categorical_and_true_filter_keeps_source_count(tmp_path: Path) -> None:
    path = _parquet(
        tmp_path,
        "SELECT * FROM (VALUES (TRUE), (FALSE), (TRUE), (NULL)) AS t(enabled)",
    )
    with DataSource(path) as source:
        profile = profile_source(source)
        request = plan_chart(
            profile,
            ChartRequest(filters=[Filter(column="enabled", op="eq", value=True)]),
        )
        result = query_chart(source, request)

    assert (profile.columns[0].kind, profile.columns[0].null_count) == ("boolean", 1)
    assert (request.chart_type, request.x, request.aggregation) == ("bar", "enabled", "count")
    assert result.rows == [{"x": True, "y": 2}]
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (4, 2, 1)


@pytest.fixture
def nested_json(tmp_path: Path) -> Path:
    path = tmp_path / "nested.json"
    path.write_text(
        json.dumps(
            [
                {"label": "a", "value": 2, "attributes": {"city": "東京"}, "samples": [1, 2]},
                {"label": "b", "value": 4, "attributes": {"city": "पुणे"}, "samples": [3]},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return path


def test_nested_json_is_profiled_without_becoming_numeric_axes(nested_json: Path) -> None:
    with DataSource(nested_json) as source:
        profile = profile_source(source)
        request = plan_chart(profile, ChartRequest())
        result = query_chart(source, request)

    kinds = {column.name: column.kind for column in profile.columns}
    assert kinds["attributes"] == kinds["samples"] == "other"
    assert profile.preview[0]["attributes"] == {"city": "東京"}
    assert profile.preview[0]["samples"] == [1, 2]
    assert (request.chart_type, request.x, request.y) == ("bar", "label", "value")
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (2, 2, 2)
    json.dumps(profile.model_dump(mode="json"), allow_nan=False)


@pytest.mark.parametrize("column", ["attributes", "samples"])
@pytest.mark.parametrize("role", ["x", "y", "color"])
def test_explicit_nested_axis_is_rejected_with_useful_error(
    nested_json: Path, column: str, role: str,
) -> None:
    with DataSource(nested_json) as source:
        profile = profile_source(source)

    with pytest.raises(ValueError, match="(?i)plottable|unsupported|other|numeric"):
        plan_chart(profile, ChartRequest.model_validate({role: column}))


def test_nested_only_dataset_is_not_silently_drawn(tmp_path: Path) -> None:
    path = tmp_path / "nested-only.json"
    path.write_text('[{"nested": {"value": 1}, "items": [1, 2]}]', encoding="utf-8")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    profile = visualizer.register(path)

    assert profile.row_count == 1
    assert all(column.kind == "other" for column in profile.columns)
    with pytest.raises(ValueError, match="(?i)plottable|unsupported|nested"):
        visualizer.chart(profile.dataset_id)


@pytest.mark.parametrize("chart_type", ["violin", "radar", "Bar", "<script>alert(1)</script>"])
def test_unsupported_chart_type_is_rejected_before_artifact_creation(
    tmp_path: Path, chart_type: str,
) -> None:
    path = _csv(tmp_path, "label,value\na,1\nb,2\n")
    output = tmp_path / "artifacts"
    visualizer = Visualizer(output_dir=output)
    profile = visualizer.register(path)

    with pytest.raises(ValueError, match="chart_type"):
        visualizer.chart(profile.dataset_id, {"chart_type": chart_type})
    assert not output.exists() or not list(output.iterdir())


@pytest.mark.parametrize(
    "chart_type", ["bar", "line", "scatter", "histogram", "heatmap", "box", "pie"],
)
def test_filters_matching_nothing_do_not_misstate_plotted_rows(
    tmp_path: Path, chart_type: str,
) -> None:
    path = _csv(tmp_path, "x,value\n1,10\n2,20\n3,30\n")
    request = ChartRequest.model_validate(
        {
            "chart_type": chart_type,
            "x": None if chart_type == "box" else "x",
            "y": None if chart_type == "histogram" else "value",
            "filters": [{"column": "value", "op": "gt", "value": 100}],
        },
    )
    with DataSource(path) as source:
        planned = plan_chart(profile_source(source), request)
        result = query_chart(source, planned)

    assert result.rows == []
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 0, 0)
    assert result.strategy
