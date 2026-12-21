"""Independent payload checks using a deterministic on-disk 100,000-row source."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter
from typing import Any

import duckdb
import plotly.io as pio
import pytest

from agentviz.engine import Visualizer
from agentviz.models import ChartRequest, ChartResult, Filter
from agentviz.profile import profile_source
from agentviz.query import query_chart
from agentviz.renderer import render_chart
from agentviz.source import DataSource

_SOURCE_ROWS = 100_000


@pytest.fixture(scope="module")
def large_csv(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("payload-qa") / "large.csv"
    started = perf_counter()
    with duckdb.connect() as connection:
        connection.execute(
            """
            COPY (
                SELECT i AS position, 3 * i + 1 AS value,
                    'category-' || (i // 100)::VARCHAR AS category,
                    'series-' || (i % 100)::VARCHAR AS series,
                    'group-' || (i % 4)::VARCHAR AS compact_series,
                    CASE WHEN i < 5 THEN repeat('preview-', 100) ELSE 'ok' END AS note,
                    CASE i WHEN 0 THEN 'NaN'::DOUBLE
                        WHEN 1 THEN 'Infinity'::DOUBLE
                        WHEN 2 THEN '-Infinity'::DOUBLE ELSE 1e308 END AS unsafe_value
                FROM range(100000) AS generated(i)
            ) TO ? (FORMAT CSV, HEADER TRUE)
            """,
            [str(path)],
        )
    print(f"Local fixture: {_SOURCE_ROWS:,} CSV rows generated in {perf_counter() - started:.3f}s")
    return path


def _point_count(figure: dict[str, Any]) -> int:
    """Count populated chart observations across every trace, including heatmap cells."""
    total = 0
    for trace in figure["data"]:
        if trace["type"] == "heatmap":
            for row in trace["z"]:
                if isinstance(row, list):
                    total += sum(value is not None for value in row)
                else:
                    total += row is not None
        elif trace["type"] == "pie":
            total += len(trace["values"])
        else:
            total += len(trace["y"])
    return total


@pytest.mark.parametrize(
    "chart_request",
    [
        pytest.param(
            ChartRequest(
                chart_type="bar", x="category", y="value", color="series", top_k=200, max_points=37
            ),
            id="bar-all-series",
        ),
        pytest.param(
            ChartRequest(
                chart_type="pie", x="category", y="value", color="series", top_k=200, max_points=37
            ),
            id="pie-all-series",
        ),
        pytest.param(
            ChartRequest(chart_type="line", x="position", y="value", color="series", max_points=37),
            id="line-more-series-than-points",
        ),
        pytest.param(
            ChartRequest(
                chart_type="line", x="position", y="value", color="compact_series", max_points=37
            ),
            id="line-bins-across-retained-series",
        ),
        pytest.param(
            ChartRequest(
                chart_type="scatter", x="position", y="value", color="compact_series", max_points=37
            ),
            id="scatter-all-series",
        ),
        pytest.param(
            ChartRequest(chart_type="histogram", x="position", bins=200, max_points=37),
            id="histogram-bin-cap",
        ),
        pytest.param(
            ChartRequest(
                chart_type="heatmap", x="category", y="series", aggregation="count", max_points=37
            ),
            id="heatmap-pair-cap",
        ),
        pytest.param(
            ChartRequest(
                chart_type="box", x="category", y="value", color="compact_series", max_points=37
            ),
            id="box-all-series",
        ),
    ],
)
def test_large_source_bounds_query_and_rendered_points_across_all_series(
    large_csv: Path, chart_request: ChartRequest
) -> None:
    request = chart_request.model_copy(
        update={"filters": [Filter(column="position", op="lt", value=50_000)]}, deep=True
    )
    with DataSource(large_csv) as source:
        result = query_chart(source, request)

    assert result.source_rows == _SOURCE_ROWS
    assert result.filtered_rows == 50_000
    assert result.plotted_rows == len(result.rows)
    assert 0 < result.plotted_rows <= request.max_points
    assert result.strategy and result.warnings
    serialized = json.dumps(result.model_dump(), allow_nan=False)
    # This regression ceiling is for these short scalar labels, not arbitrary data bytes.
    assert len(serialized.encode("utf-8")) < 32_768
    figure = json.loads(pio.to_json(render_chart(result, request)))
    json.dumps(figure, allow_nan=False)
    assert _point_count(figure) == result.plotted_rows
    assert _point_count(figure) <= request.max_points
    if request.color:
        assert len({row["color"] for row in result.rows}) > 1


@pytest.mark.parametrize("chart_type", ["bar", "pie"])
@pytest.mark.parametrize(("top_k", "max_points"), [(7, 20), (200, 20), (17, 73)])
def test_high_cardinality_top_k_limits_output_groups_across_colors(
    large_csv: Path, chart_type: str, top_k: int, max_points: int
) -> None:
    request = ChartRequest.model_validate(
        {
            "chart_type": chart_type,
            "x": "category",
            "y": "value",
            "color": "series",
            "aggregation": "sum",
            "top_k": top_k,
            "max_points": max_points,
        }
    )
    with DataSource(large_csv) as source:
        result = query_chart(source, request)

    limit = min(top_k, max_points)
    assert result.plotted_rows == limit
    # Each category/color pair occurs once, so the largest source positions are the oracle.
    assert result.rows == [
        {"x": f"category-{index // 100}", "y": 3 * index + 1, "color": f"series-{index % 100}"}
        for index in range(_SOURCE_ROWS - 1, _SOURCE_ROWS - limit - 1, -1)
    ]
    assert any("truncat" in warning.lower() for warning in result.warnings)


def test_large_profile_bounds_preview_and_discloses_nonfinite_and_string_changes(
    large_csv: Path,
) -> None:
    with DataSource(large_csv) as source:
        profile = profile_source(source, dataset_id="large-payload")

    assert profile.row_count == _SOURCE_ROWS
    assert len(profile.preview) == 5
    assert all(row["note"] == ("preview-" * 100)[:200] for row in profile.preview)
    assert [row["unsafe_value"] for row in profile.preview[:3]] == [None, None, None]
    warnings = " ".join(profile.warnings).lower()
    assert "truncat" in warnings and "200" in warnings
    assert "non-finite" in warnings or "nonfinite" in warnings
    assert "approx" in warnings
    assert all(0 <= column.distinct_count <= _SOURCE_ROWS for column in profile.columns)
    assert str(large_csv) not in json.dumps(profile.model_dump(), allow_nan=False)


@pytest.mark.parametrize("chart_type", ["bar", "scatter"])
def test_nonfinite_source_values_and_overflowing_aggregates_are_strict_json_safe(
    large_csv: Path, chart_type: str
) -> None:
    request = ChartRequest.model_validate(
        {
            "chart_type": chart_type,
            "x": "category" if chart_type == "bar" else "position",
            "y": "unsafe_value",
            "aggregation": "sum",
            "max_points": 37,
        }
    )
    with DataSource(large_csv) as source:
        result = query_chart(source, request)

    assert result.source_rows == result.filtered_rows == _SOURCE_ROWS
    assert any(
        "nonfinite" in warning.lower() or "non-finite" in warning.lower()
        for warning in result.warnings
    )
    json.dumps(result.model_dump(), allow_nan=False)
    if chart_type == "bar":
        assert result.rows and all(row["y"] is None for row in result.rows)
        assert any("aggregate" in warning.lower() for warning in result.warnings)
    else:
        assert all(row["x"] >= 3 and row["y"] == 1e308 for row in result.rows)


@pytest.fixture(scope="module")
def large_visualizer(large_csv: Path, tmp_path_factory: pytest.TempPathFactory) -> Visualizer:
    visualizer = Visualizer(output_dir=tmp_path_factory.mktemp("payload-artifacts"))
    visualizer.register(large_csv, dataset_id="large-payload")
    return visualizer


def _scatter_request() -> dict[str, Any]:
    return {
        "chart_type": "scatter",
        "x": "position",
        "y": "value",
        "color": "compact_series",
        "max_points": 37,
    }


def _assert_metadata_payload(payload: dict[str, Any]) -> None:
    assert payload["source_rows"] == payload["filtered_rows"] == _SOURCE_ROWS
    assert payload["plotted_rows"] == 37
    assert payload["strategy"] and payload["warnings"]
    assert {"figure", "data", "layout", "rows", "preview", "html"}.isdisjoint(payload)
    encoded = json.dumps(payload, allow_nan=False)
    assert "<html" not in encoded.lower()
    # Fixture-specific guard against returning an artifact body as a string.
    assert len(encoded.encode("utf-8")) < 16_384
    assert Path(payload["html_path"]).is_file()
    assert Path(payload["json_path"]).is_file()


@pytest.mark.parametrize(
    "chart_request",
    [
        pytest.param(_scatter_request(), id="finite-sample"),
        pytest.param(
            {
                "chart_type": "bar",
                "x": "category",
                "y": "unsafe_value",
                "aggregation": "sum",
                "top_k": 200,
                "max_points": 37,
            },
            id="overflow-aggregates-as-null",
        ),
    ],
)
def test_chart_result_keeps_figure_in_artifact_and_out_of_tool_payload(
    large_visualizer: Visualizer, chart_request: dict[str, Any]
) -> None:
    result: ChartResult = large_visualizer.chart("large-payload", chart_request)
    payload = result.tool_payload()

    _assert_metadata_payload(payload)
    assert payload == result.model_dump(mode="json", exclude={"figure"})
    assert _point_count(result.figure) == result.plotted_rows == 37
    json.dumps(result.model_dump(), allow_nan=False)
    artifact = json.loads(Path(result.json_path).read_text(encoding="utf-8"))
    assert artifact == result.figure
    json.dumps(artifact, allow_nan=False)


def test_real_langchain_visualization_tool_omits_large_figure_and_preview(
    large_visualizer: Visualizer,
) -> None:
    pytest.importorskip("langchain_core.tools")
    from agentviz.integrations.langchain import create_visualization_tools

    tools = {tool.name: tool for tool in create_visualization_tools(large_visualizer)}
    inspected = json.loads(tools["inspect_dataset"].invoke({"dataset_id": "large-payload"}))
    assert inspected["row_count"] == _SOURCE_ROWS
    assert "preview" not in inspected
    assert "preview-preview" not in json.dumps(inspected, allow_nan=False)
    payload = json.loads(
        tools["visualize_dataset"].invoke(
            {"dataset_id": "large-payload", "request": _scatter_request()}
        )
    )
    _assert_metadata_payload(payload)
