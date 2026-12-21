"""Structural visual/accessibility checks through the real public pipeline."""

from __future__ import annotations

import csv
import json
from datetime import date, timedelta
from html import escape
from html.parser import HTMLParser
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest

from agentviz import ChartRequest, Visualizer
from agentviz.models import ChartResult

_LIMIT = 20
_CASES = [
    pytest.param("bar", "Region", "Revenue (USD)", "Region", "Sum of Revenue (USD)", id="bar"),
    pytest.param("line", "Day", "Revenue (USD)", "Day", "Sum of Revenue (USD)", id="line"),
    pytest.param("scatter", "Distance (km)", "Revenue (USD)", "Distance (km)", "Revenue (USD)", id="scatter"),
    pytest.param("histogram", "Distance (km)", None, "Distance (km)", "Count", id="histogram"),
    pytest.param("heatmap", "Region", "Segment", "Region", "Segment", id="heatmap"),
    pytest.param("box", "Segment", "Revenue (USD)", "Segment", "Revenue (USD)", id="box"),
    pytest.param("pie", "Region", None, "Region", "Count", id="pie"),
]


def _write_csv(path: Path, columns: list[str], rows: list[list[Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)


@pytest.fixture
def visualizer(tmp_path: Path) -> Visualizer:
    path = tmp_path / "readability.csv"
    _write_csv(
        path,
        ["Region", "Segment", "Day", "Distance (km)", "Revenue (USD)"],
        [
            [f"Region {index:03}", f"Segment {index % 2}",
             date(2026, 1, 1) + timedelta(days=index), index, (index - 120) / 2]
            for index in range(240)
        ],
    )
    engine = Visualizer(output_dir=tmp_path / "charts", allowed_roots=[tmp_path])
    engine.register(path, "readability")
    return engine


def _observations(figure: dict[str, Any]) -> int:
    total = 0
    for trace in figure["data"]:
        if trace["type"] == "heatmap":
            cells = trace["z"]
            if cells and isinstance(cells[0], list):
                total += sum(value is not None for row in cells for value in row)
            else:
                total += sum(value is not None for value in cells)
        else:
            total += len(trace["values"] if trace["type"] == "pie" else trace["y"])
    return total


def _assert_disclosures(result: ChartResult) -> None:
    layout = result.figure["layout"]
    meta = layout["meta"]
    annotations = " ".join(
        " ".join(item["text"].replace("<br>", " ").split())
        for item in layout["annotations"]
    )
    annotation_characters = "".join(annotations.split())
    for key, label in [("source_rows", "Source rows"), ("filtered_rows", "Filtered rows"),
                       ("plotted_rows", "Plotted rows")]:
        count = getattr(result, key)
        assert meta[key] == count
        assert f"{label}: {count:,}" in annotations
    assert result.strategy
    assert "".join(escape(result.strategy, quote=True).split()) in annotation_characters
    assert meta["strategy"] == escape(result.strategy, quote=True)
    assert meta["warnings"] == [escape(item, quote=True) for item in result.warnings]
    for warning in result.warnings:
        assert "".join(escape(warning, quote=True).split()) in annotation_characters


@pytest.mark.parametrize("kind,x,y,x_title,y_title", _CASES)
def test_real_figures_keep_labels_units_disclosures_and_bounded_marks(
    visualizer: Visualizer, kind: str, x: str, y: str | None,
    x_title: str, y_title: str,
) -> None:
    result = visualizer.chart("readability", ChartRequest(
        chart_type=kind, x=x, y=y, aggregation="sum", max_points=_LIMIT,
        top_k=_LIMIT, bins=40, title=f"Readability: {kind}",
        color="Segment" if kind not in {"histogram", "heatmap"} else None,
        filters=[{"column": "Distance (km)", "op": "gte", "value": 40}],
    ))

    assert result.chart_type == kind
    assert (result.source_rows, result.filtered_rows) == (240, 200)
    assert 0 < result.plotted_rows <= _LIMIT
    assert _observations(result.figure) == result.plotted_rows
    assert len(json.dumps(result.figure["data"])) < 100_000
    layout = result.figure["layout"]
    assert layout["title"]["text"] == f"Readability: {kind}"
    if kind != "pie":
        assert layout["xaxis"]["title"]["text"] == x_title
        assert layout["yaxis"]["title"]["text"] == y_title
        assert layout["xaxis"]["automargin"] is True
        assert layout["yaxis"]["automargin"] is True
    else:
        assert result.figure["data"][0]["name"] == "Count"
        assert len(result.figure["data"][0]["labels"]) == result.plotted_rows
    assert all(trace["hovertemplate"] for trace in result.figure["data"])
    if layout["showlegend"]:
        entries = len(result.figure["data"][0]["labels"]) if kind == "pie" else len(result.figure["data"])
        assert entries <= 12
    assert layout["autosize"] is True
    assert "width" not in layout
    if kind in {"bar", "histogram"}:
        assert layout["yaxis"]["rangemode"] == "tozero"
    if kind in {"pie", "bar"}:
        assert result.warnings, "Truncated groups must be disclosed"
    _assert_disclosures(result)


@pytest.mark.parametrize("values", [[-12, -5], [5, 12], [-12, 5]])
def test_real_bar_keeps_zero_baseline_for_each_sign(values: list[int], tmp_path: Path) -> None:
    path = tmp_path / "signs.csv"
    _write_csv(path, ["Category", "Value (USD)"], [[str(i), value] for i, value in enumerate(values)])
    engine = Visualizer(output_dir=tmp_path / "charts")
    engine.register(path, "signs")
    result = engine.chart("signs", {"chart_type": "bar", "x": "Category", "y": "Value (USD)"})

    assert result.figure["layout"]["yaxis"]["rangemode"] == "tozero"
    assert sorted(result.figure["data"][0]["y"]) == sorted(values)


@pytest.mark.parametrize("kind", ["bar", "line", "scatter", "histogram", "heatmap", "box", "pie"])
def test_real_chart_escapes_untrusted_column_names_labels_and_title(kind: str, tmp_path: Path) -> None:
    attack = '</script><img src=x onerror="qaProbe()">'
    category, secondary, numeric, measure, group = [f"{attack} {name}" for name in
                                                  ["category", "secondary", "distance (km)", "value (USD)", "group"]]
    path = tmp_path / "untrusted.csv"
    _write_csv(path, [category, secondary, numeric, measure, group],
               [[f"{attack} {i}", attack, i, i + 1, attack] for i in range(4)])
    engine = Visualizer(output_dir=tmp_path / "charts")
    engine.register(path, "untrusted")
    x = numeric if kind in {"line", "scatter", "histogram"} else category
    y = secondary if kind == "heatmap" else None if kind == "histogram" else measure
    request: dict[str, Any] = {"chart_type": kind, "x": x, "y": y, "title": attack}
    if kind not in {"histogram", "heatmap"}:
        request["color"] = group

    result = engine.chart("untrusted", request)

    serialized = json.dumps(result.figure)
    assert attack not in serialized
    assert "<img" not in serialized
    assert "</script>" not in serialized
    assert "&lt;img" in serialized
    assert result.figure["layout"]["title"]["text"] == escape(attack, quote=True)
    assert attack not in Path(result.html_path).read_text(encoding="utf-8")


@pytest.mark.parametrize("size", [223, 256])
def test_real_sparse_heatmap_caps_cartesian_cells_at_request_limit(size: int, tmp_path: Path) -> None:
    path = tmp_path / "sparse.csv"
    _write_csv(path, ["Category X", "Category Y"], [[f"x{i}", f"y{i}"] for i in range(size)])
    engine = Visualizer(output_dir=tmp_path / "charts")
    engine.register(path, "sparse")
    result = engine.chart("sparse", {
        "chart_type": "heatmap", "x": "Category X", "y": "Category Y", "max_points": size,
    })

    trace = result.figure["data"][0]
    z = trace["z"]
    assert z and all(isinstance(row, list) for row in z)
    assert len(z) == len(trace["y"])
    assert all(len(row) == len(trace["x"]) for row in z)
    assert len(trace["x"]) * len(trace["y"]) <= size
    assert len(trace["x"]) <= size and len(trace["y"]) <= size
    assert 0 < _observations(result.figure) == result.plotted_rows < size
    assert any("heatmap" in warning.lower() and
               any(word in warning.lower() for word in ["truncat", "reduc", "limit"])
               for warning in result.warnings)
    assert len(json.dumps(result.figure["data"])) < 400_000
    assert trace["colorbar"]["title"]["text"] == "Count"
    assert trace["hoverongaps"] is False
    _assert_disclosures(result)


@pytest.mark.parametrize("kind,x,y,x_title,y_title", _CASES)
def test_real_filtered_empty_figures_explain_absent_marks(
    visualizer: Visualizer, kind: str, x: str, y: str | None,
    x_title: str, y_title: str,
) -> None:
    result = visualizer.chart("readability", {
        "chart_type": kind, "x": x, "y": y,
        "filters": [{"column": "Distance (km)", "op": "gt", "value": 10_000}],
    })

    assert result.figure["data"] == []
    assert result.filtered_rows == result.plotted_rows == 0
    assert any("No rows" in item["text"] for item in result.figure["layout"]["annotations"])
    _assert_disclosures(result)


class _Elements(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.nodes: list[tuple[str, dict[str, str | None]]] = []
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.nodes.append((tag, dict(attrs)))


@pytest.fixture
def ui_elements() -> _Elements:
    return _Elements(files("agentviz").joinpath("static", "index.html").read_text(encoding="utf-8"))


def test_workbench_form_controls_and_icon_buttons_are_labeled(ui_elements: _Elements) -> None:
    labels = {attrs["for"] for tag, attrs in ui_elements.nodes if tag == "label" and attrs.get("for")}
    controls = [(tag, attrs) for tag, attrs in ui_elements.nodes if tag in {"input", "select", "textarea"}]
    assert controls
    for tag, attrs in controls:
        assert attrs.get("aria-label") or attrs.get("aria-labelledby") or attrs.get("id") in labels, (tag, attrs)
    for tag, attrs in ui_elements.nodes:
        if tag == "button" and "icon-button" in (attrs.get("class") or "").split():
            assert attrs.get("aria-label"), attrs


def test_workbench_aria_references_and_tab_panels_resolve(ui_elements: _Elements) -> None:
    id_nodes = [attrs for _, attrs in ui_elements.nodes if attrs.get("id")]
    ids = {attrs["id"]: attrs for attrs in id_nodes}
    assert len(ids) == len(id_nodes), "Duplicate IDs break labels and tab relationships"
    for _, attrs in ui_elements.nodes:
        for relationship in ["aria-labelledby", "aria-describedby", "aria-controls"]:
            for target in (attrs.get(relationship) or "").split():
                assert target in ids, (relationship, target)
    tabs = [attrs for _, attrs in ui_elements.nodes if attrs.get("role") == "tab"]
    assert len(tabs) >= 2
    assert sum(tab.get("aria-selected") == "true" for tab in tabs) == 1
    for tab in tabs:
        panel = ids[tab["aria-controls"]]
        assert panel["role"] == "tabpanel"
        assert panel["aria-labelledby"] == tab["id"]
        assert tab["tabindex"] == ("0" if tab["aria-selected"] == "true" else "-1")


def test_workbench_upload_error_and_status_controls_have_accessible_semantics(ui_elements: _Elements) -> None:
    ids = {attrs["id"]: attrs for _, attrs in ui_elements.nodes if attrs.get("id")}
    assert ids["drop-zone"]["role"] == "button"
    assert ids["drop-zone"]["tabindex"] == "0"
    assert ids["drop-zone"]["aria-label"]
    assert ids["error-banner"]["role"] == "alert"
    assert ids["dismiss-error"]["aria-label"]
    assert ids["status-message"]["role"] == "status"
    assert ids["status-message"]["aria-live"] == "polite"
    assert ids["chart-panel"]["aria-busy"] == "false"
    assert "disabled" in ids["chart-fields"]
    assert any(tag == "a" and attrs.get("href") == "#workspace" for tag, attrs in ui_elements.nodes)
    assert ids["workspace"]["tabindex"] == "-1"
