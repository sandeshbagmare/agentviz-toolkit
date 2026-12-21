"""Behavioral checks for bounded, honest Plotly figures."""

from __future__ import annotations

import copy
import json
from datetime import date
from html import unescape

import plotly.graph_objects as go
import pytest

from agentviz.models import ChartRequest, QueryResult
from agentviz.renderer import render_chart


def result(rows: list[dict], **changes: object) -> QueryResult:
    values = {
        "rows": rows,
        "source_rows": 10000,
        "filtered_rows": 2500,
        "plotted_rows": len(rows),
        "strategy": "Aggregated or sampled by the query layer",
        "warnings": [],
    }
    values.update(changes)
    return QueryResult(**values)


@pytest.mark.parametrize(
    ("chart_type", "rows", "axes", "trace_type"),
    [
        ("bar", [{"x": "East", "y": 12}], {"x": "Region", "y": "Sales ($)"}, "bar"),
        ("line", [{"x": 1, "y": 12}], {"x": "Day", "y": "Sales ($)"}, "scatter"),
        ("scatter", [{"x": 1, "y": 12}], {"x": "Size", "y": "Sales ($)"}, "scatter"),
        ("histogram", [{"x": 1.5, "y": 12}], {"x": "Size"}, "bar"),
        (
            "heatmap",
            [{"x": "East", "y": "A", "count": 12}],
            {"x": "Region", "y": "Product"},
            "heatmap",
        ),
        ("box", [{"y": 12}], {"y": "Sales ($)"}, "box"),
        ("pie", [{"x": "East", "y": 12}], {"x": "Region", "y": "Sales ($)"}, "pie"),
    ],
)
def test_all_planned_chart_types_render_real_figures(chart_type, rows, axes, trace_type):
    figure = render_chart(result(rows), ChartRequest(chart_type=chart_type, **axes))

    assert isinstance(figure, go.Figure)
    assert figure.data[0].type == trace_type
    assert figure.layout.autosize is True
    assert figure.layout.width is None
    assert figure.data[0].hovertemplate
    json.loads(figure.to_json())


def test_figure_discloses_counts_strategy_aggregation_and_warnings():
    data = result(
        [{"x": "East", "y": 12}],
        strategy="Top 1 group; sum of Sales",
        warnings=["Additional groups omitted"],
    )
    figure = render_chart(
        data, ChartRequest(chart_type="bar", x="Region", y="Sales", aggregation="sum")
    )

    assert figure.layout.meta["source_rows"] == 10000
    assert figure.layout.meta["filtered_rows"] == 2500
    assert figure.layout.meta["plotted_rows"] == 1
    assert figure.layout.meta["strategy"] == "Top 1 group; sum of Sales"
    assert figure.layout.meta["warnings"] == ["Additional groups omitted"]
    assert figure.layout.meta["aggregation"] == "sum"
    annotation = " ".join(item.text for item in figure.layout.annotations)
    assert "10,000" in annotation and "2,500" in annotation
    assert "Plotted" in annotation and "Top 1 group" in annotation
    assert "Additional groups omitted" in annotation
    assert "Sum" in figure.layout.yaxis.title.text


def test_disclosure_wraps_for_narrow_charts_without_losing_text():
    strategy = "Top 20 groups by source count with exact mean values recomputed from original rows"
    figure = render_chart(
        result([{"x": "East", "y": 12}], strategy=strategy, warnings=["Other groups omitted"]),
        ChartRequest(chart_type="bar", x="Region", y="Sales"),
    )

    lines = [unescape(line) for line in figure.layout.annotations[0].text.split("<br>")]
    assert all(len(line) <= 50 for line in lines)
    assert strategy in " ".join(lines)
    assert "Other groups omitted" in " ".join(lines)


def test_bars_include_zero_even_with_negative_values():
    figure = render_chart(
        result([{"x": "East", "y": -12}, {"x": "West", "y": -5}]),
        ChartRequest(chart_type="bar", x="Region", y="Sales"),
    )

    assert figure.layout.yaxis.rangemode == "tozero"
    assert list(figure.data[0].y) == [-12, -5]


def test_histogram_uses_exact_precomputed_bin_counts():
    figure = render_chart(
        result([{"x": 1.5, "y": 7}, {"x": 2.5, "y": 11}]),
        ChartRequest(chart_type="histogram", x="Length (cm)"),
    )

    assert figure.data[0].type == "bar"
    assert list(figure.data[0].x) == [1.5, 2.5]
    assert list(figure.data[0].y) == [7, 11]
    assert figure.layout.xaxis.title.text == "Length (cm)"
    assert figure.layout.yaxis.title.text == "Count"
    assert figure.layout.yaxis.rangemode == "tozero"


def test_histogram_accepts_count_only_aliases_when_query_ignored_color():
    figure = render_chart(
        result([{"x": 1.5, "y": 7}], warnings=["Histogram color ignored"]),
        ChartRequest(chart_type="histogram", x="Length (cm)", color="Region"),
    )

    assert len(figure.data) == 1
    assert list(figure.data[0].y) == [7]
    assert figure.layout.showlegend is False


def test_heatmap_uses_cell_counts_and_leaves_unreturned_pairs_blank():
    figure = render_chart(
        result(
            [
                {"x": "East", "y": "A", "count": 3},
                {"x": "West", "y": "A", "count": 9},
                {"x": "East", "y": "B", "count": 4},
            ]
        ),
        ChartRequest(chart_type="heatmap", x="Region", y="Product", aggregation="count"),
    )

    trace = figure.data[0]
    assert list(trace.x) == ["East", "West"]
    assert list(trace.y) == ["A", "B"]
    assert [list(row) for row in trace.z] == [[3, 9], [4, None]]
    assert trace.colorbar.title.text == "Count"
    assert trace.hoverongaps is False
    assert figure.layout.yaxis.title.text == "Product"


def test_sparse_heatmap_rejects_unsafe_cartesian_expansion():
    with pytest.raises(ValueError, match="50,000.*filter|filter.*50,000"):
        render_chart(
            result([{"x": f"x{i}", "y": f"y{i}", "count": 1} for i in range(1000)]),
            ChartRequest(chart_type="heatmap", x="Region", y="Product", aggregation="count"),
        )


@pytest.mark.parametrize("size,trace_type", [(2, "scatter"), (2001, "scattergl")])
def test_scatter_chooses_webgl_for_larger_results(size, trace_type):
    rows = [{"x": index, "y": index * 2} for index in range(size)]
    figure = render_chart(result(rows), ChartRequest(chart_type="scatter", x="Size", y="Sales"))

    assert figure.data[0].type == trace_type
    assert figure.data[0].mode == "markers"
    assert len(figure.data[0].x) == size


@pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "box"])
def test_color_creates_named_series_without_losing_points(chart_type):
    figure = render_chart(
        result(
            [
                {"x": "A" if chart_type in {"bar", "box"} else 1, "y": 3, "color": "East"},
                {"x": "B" if chart_type in {"bar", "box"} else 2, "y": 7, "color": "West"},
            ]
        ),
        ChartRequest(chart_type=chart_type, x="Size", y="Sales", color="Region"),
    )

    assert {trace.name for trace in figure.data} == {"East", "West"}
    assert sum(len(trace.y) for trace in figure.data) == 2
    assert figure.layout.legend.title.text == "Region"


def test_scatter_numeric_color_preserves_continuous_values():
    figure = render_chart(
        result([{"x": 1, "y": 2, "color": 0.25}, {"x": 2, "y": 4, "color": 0.75}]),
        ChartRequest(chart_type="scatter", x="Size", y="Sales", color="Score"),
    )

    assert len(figure.data) == 1
    assert list(figure.data[0].marker.color) == [0.25, 0.75]
    assert figure.data[0].marker.showscale is True
    assert figure.data[0].marker.colorbar.title.text == "Score"


def test_pie_disambiguates_color_groups_with_the_same_x_label():
    figure = render_chart(
        result([{"x": "A", "y": 3, "color": "East"}, {"x": "A", "y": 7, "color": "West"}]),
        ChartRequest(chart_type="pie", x="Product", y="Sales", color="Region"),
    )

    assert len(set(figure.data[0].labels)) == 2
    assert all("A" in label for label in figure.data[0].labels)
    assert any("East" in label for label in figure.data[0].labels)
    assert list(figure.data[0].values) == [3, 7]


@pytest.mark.parametrize("values", [[20, -10], [-10, -20]])
def test_pie_rejects_negative_values_without_silently_dropping_slices(values):
    with pytest.raises(ValueError, match="non-negative.*bar"):
        render_chart(
            result([{"x": f"Group {index}", "y": value} for index, value in enumerate(values)]),
            ChartRequest(chart_type="pie", x="Group", y="Value", aggregation="sum"),
        )


@pytest.mark.parametrize("values", [[0, 0], [None, None]])
def test_pie_rejects_nonpositive_total_with_actionable_error(values):
    with pytest.raises(ValueError, match="positive total.*bar|positive total.*filter"):
        render_chart(
            result([{"x": f"Group {index}", "y": value} for index, value in enumerate(values)]),
            ChartRequest(chart_type="pie", x="Group", y="Value", aggregation="sum"),
        )


def test_many_color_groups_do_not_create_a_huge_legend():
    figure = render_chart(
        result([{"x": index, "y": index, "color": f"Group {index}"} for index in range(30)]),
        ChartRequest(chart_type="scatter", x="Size", y="Sales", color="Group"),
    )

    assert figure.layout.showlegend is False
    assert sum(len(trace.x) for trace in figure.data) == 30


@pytest.mark.parametrize(
    "chart_type", ["bar", "line", "scatter", "histogram", "heatmap", "box", "pie"]
)
def test_untrusted_titles_axis_names_categories_and_series_are_escaped(chart_type):
    malicious = '<img src=x onerror="alert(1)">'
    figure = render_chart(
        result(
            [
                {
                    "x": malicious,
                    "y": malicious if chart_type == "heatmap" else 5,
                    "color": malicious,
                    "count": 5,
                }
            ],
            strategy=malicious,
            warnings=[malicious],
        ),
        ChartRequest(
            chart_type=chart_type, x=malicious, y=malicious, color=malicious, title=malicious
        ),
    )

    payload = figure.to_plotly_json()
    serialized = json.dumps(payload, default=str)
    assert "<img" not in serialized
    assert "&lt;img" in serialized
    assert figure.layout.title.text.startswith("&lt;img")
    if chart_type != "pie":
        assert "<img" not in figure.layout.xaxis.title.text
        assert "<img" not in figure.layout.yaxis.title.text


def test_line_preserves_temporal_coordinates_and_sorts_within_series():
    figure = render_chart(
        result([{"x": date(2026, 11, 2), "y": 8}, {"x": date(2026, 11, 1), "y": 3}]),
        ChartRequest(chart_type="line", x="Day", y="Sales"),
    )

    assert list(figure.data[0].x) == [date(2026, 11, 1), date(2026, 11, 2)]
    assert list(figure.data[0].y) == [3, 8]
    assert figure.data[0].mode == "lines+markers"


def test_count_aggregation_does_not_mislabel_ignored_y():
    figure = render_chart(
        result([{"x": "East", "y": 5}]),
        ChartRequest(chart_type="bar", x="Region", y="Sales ($)", aggregation="count"),
    )

    assert figure.layout.yaxis.title.text == "Count"


def test_custom_pie_title_still_discloses_actual_aggregation():
    figure = render_chart(
        result([{"x": "East", "y": 5}], strategy="Top-k grouped results"),
        ChartRequest(
            chart_type="pie", x="Region", y="Sales", aggregation="mean", title="Sales by region"
        ),
    )

    assert "Mean" in " ".join(item.text for item in figure.layout.annotations)


def test_scatter_does_not_claim_request_default_mean_was_applied():
    figure = render_chart(
        result([{"x": 1, "y": 2}], strategy="All original points"),
        ChartRequest(chart_type="scatter", x="Size", y="Sales"),
    )

    assert figure.layout.meta["aggregation"] is None


def test_hover_uses_escaped_axis_units_without_interpolating_field_names():
    figure = render_chart(
        result([{"x": 1, "y": 2}]),
        ChartRequest(chart_type="scatter", x="Length <cm>", y="Price ($)"),
    )

    assert "Length &lt;cm&gt;" in figure.data[0].meta
    assert "Price ($)" in figure.data[0].meta
    assert "Length" not in figure.data[0].hovertemplate


def test_renderer_does_not_write_artifacts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    render_chart(result([{"x": "East", "y": 5}]), ChartRequest(chart_type="bar", x="Region"))

    assert not list(tmp_path.iterdir())


def test_empty_result_is_explained_and_still_has_disclosures():
    figure = render_chart(
        result([], filtered_rows=0, strategy="No rows match filters"),
        ChartRequest(chart_type="bar", x="Region", aggregation="count"),
    )

    assert not figure.data
    assert "No rows" in " ".join(item.text for item in figure.layout.annotations)
    assert figure.layout.meta["plotted_rows"] == 0


def test_rendering_does_not_mutate_the_query_or_request():
    data = result([{"x": "<b>East</b>", "y": 5}])
    request = ChartRequest(chart_type="bar", x="Region", aggregation="count")
    before = copy.deepcopy((data.model_dump(), request.model_dump()))

    render_chart(data, request)

    assert (data.model_dump(), request.model_dump()) == before


def test_renderer_rejects_unplanned_auto_request():
    with pytest.raises(ValueError, match="planned"):
        render_chart(result([{"x": 1, "y": 2}]), ChartRequest())


def test_renderer_rejects_missing_standard_alias_instead_of_guessing():
    with pytest.raises(ValueError, match="x.*y"):
        render_chart(
            result([{"Region": "East", "Sales": 5}]),
            ChartRequest(chart_type="bar", x="Region", y="Sales"),
        )
