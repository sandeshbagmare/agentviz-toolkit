"""Render bounded query results as interactive figures without file I/O."""

from __future__ import annotations

from html import escape
from math import isfinite
from textwrap import wrap
from typing import Any

import plotly.graph_objects as go

from agentviz.models import ChartRequest, QueryResult

_COLORS = ("#2563EB", "#0F766E", "#A16207", "#7C3AED", "#BE185D", "#475569")
_SCALE = [[0, "#EFF6FF"], [0.5, "#93C5FD"], [1, "#1D4ED8"]]
_LEGEND_LIMIT = 12
_WEBGL_THRESHOLD = 1000
_HOVER_XY = "%{meta[0]}: %{x}<br>%{meta[1]}: %{y}<extra>%{fullData.name}</extra>"


def _text(value: Any) -> str:
    return escape(str(value), quote=True)


def _value(value: Any) -> Any:
    """Escape display data while retaining numeric and temporal coordinates."""
    if isinstance(value, str):
        return _text(value)
    if isinstance(value, (list, tuple)):
        return [_value(item) for item in value]
    if isinstance(value, dict):
        return {_text(key): _value(item) for key, item in value.items()}
    return value


def _category(value: Any) -> Any:
    return "(missing)" if value is None else _value(value)


def _labels(request: ChartRequest) -> tuple[str, str, str]:
    x = request.x or "Category"
    y = request.y or "Count"
    kind = request.chart_type
    if kind in {"bar", "line", "pie"}:
        y = (
            "Count"
            if request.aggregation == "count" or request.y is None
            else f"{request.aggregation.title()} of {y}"
        )
    if kind == "histogram":
        y = "Count"
        title = f"Distribution of {x}"
    elif kind == "box":
        title = f"Distribution of {y}" + (f" by {x}" if request.x else "")
    elif kind == "scatter":
        title = f"{y} vs {x}"
    else:
        title = f"{y} by {x}"
    return _text(x), _text(y), _text(request.title or title)


def _series(
    rows: list[dict[str, Any]], request: ChartRequest
) -> list[tuple[str, list[dict[str, Any]]]]:
    if not request.color or request.chart_type in {"histogram", "heatmap"}:
        return [("Observations", rows)]
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        name = _text(row["color"]) if row["color"] is not None else "(missing)"
        groups.setdefault(name, []).append(row)
    return list(groups.items())


def _heatmap(rows: list[dict[str, Any]]) -> go.Heatmap:
    x = [_category(row["x"]) for row in rows]
    y = [_category(row["y"]) for row in rows]
    counts = [row["count"] for row in rows]
    x_levels = list(dict.fromkeys(x))
    y_levels = list(dict.fromkeys(y))
    # Plotly also expands triplets to a full grid in the browser.
    if len(x_levels) * len(y_levels) > 50000:
        raise ValueError(
            "Heatmap exceeds the 50,000 Cartesian-cell limit; "
            "filter the dataset or reduce categories/max_points."
        )
    x_index = {value: index for index, value in enumerate(x_levels)}
    y_index = {value: index for index, value in enumerate(y_levels)}
    matrix: list[list[Any]] = [[None] * len(x_levels) for _ in y_levels]
    for x_value, y_value, count in zip(x, y, counts, strict=True):
        matrix[y_index[y_value]][x_index[x_value]] = count
    return go.Heatmap(
        x=x_levels,
        y=y_levels,
        z=matrix,
        colorscale=_SCALE,
        colorbar={"title": {"text": "Count"}, "thickness": 14, "outlinewidth": 0},
        hovertemplate="%{meta[0]}: %{x}<br>%{meta[1]}: %{y}<br>Count: %{z:,}<extra></extra>",
        hoverongaps=False,
        zmin=0,
        xgap=1,
        ygap=1,
        name="Count",
    )


def _scatter(rows: list[dict[str, Any]], request: ChartRequest) -> list[Any]:
    trace_type = go.Scattergl if len(rows) > _WEBGL_THRESHOLD else go.Scatter
    marker: dict[str, Any] = {"size": 8, "opacity": 0.75}
    colors = [row.get("color") for row in rows]
    numeric_color = request.color and all(
        isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)
        for value in colors
    )
    groups = _series(rows, request)
    if numeric_color or len(groups) > _LEGEND_LIMIT:
        if numeric_color:
            marker.update(
                color=colors,
                colorscale=_SCALE,
                showscale=True,
                colorbar={"title": {"text": _text(request.color)}, "thickness": 14},
            )
        else:
            palette = {
                name: _COLORS[index % len(_COLORS)] for index, (name, _) in enumerate(groups)
            }
            marker["color"] = [
                palette[_text(value) if value is not None else "(missing)"] for value in colors
            ]
        return [
            trace_type(
                x=[_value(row["x"]) for row in rows],
                y=[_value(row["y"]) for row in rows],
                customdata=[[_category(value)] for value in colors],
                mode="markers",
                marker=marker,
                name="Observations",
                showlegend=False,
                hovertemplate="%{meta[0]}: %{x}<br>%{meta[1]}: %{y}<br>%{meta[2]}: %{customdata[0]}<extra></extra>",
            )
        ]
    return [
        trace_type(
            x=[_value(row["x"]) for row in group],
            y=[_value(row["y"]) for row in group],
            mode="markers",
            marker={**marker, "color": _COLORS[index % len(_COLORS)]},
            name=name,
            hovertemplate=_HOVER_XY,
        )
        for index, (name, group) in enumerate(groups)
    ]


def render_chart(data: QueryResult, request: ChartRequest) -> go.Figure:
    """Build an honest, responsive figure using the query contract's aliases.

    The query layer owns aggregation and sampling. Rendering never reads a file,
    re-bins a histogram, or quietly drops rows to make a chart smaller.
    """
    kind = request.chart_type
    if kind == "auto":
        raise ValueError("render_chart requires a planned chart type, not auto")
    required = {"y"} if kind == "box" else {"x", "y"}
    if kind == "heatmap":
        required.add("count")
    if kind == "box" and request.x:
        required.add("x")
    if request.color and kind not in {"histogram", "heatmap"}:
        required.add("color")
    if any(not required.issubset(row) for row in data.rows):
        raise ValueError(
            f"Query rows for {kind} must include aliases: {', '.join(sorted(required))}"
        )

    x_label, y_label, title = _labels(request)
    figure = go.Figure()
    groups = _series(data.rows, request) if kind != "heatmap" else []
    showlegend = bool(request.color) and 1 < len(groups) <= _LEGEND_LIMIT
    if data.rows:
        if kind == "heatmap":
            figure.add_trace(_heatmap(data.rows))
        elif kind == "scatter":
            figure.add_traces(_scatter(data.rows, request))
        elif kind == "pie":
            values = [row["y"] for row in data.rows]
            non_null_values = [value for value in values if value is not None]
            if any(value < 0 for value in non_null_values):
                raise ValueError(
                    "Pie charts require non-negative values; choose a bar chart to show signed values."
                )
            if sum(non_null_values) <= 0:
                raise ValueError(
                    "Pie charts require a positive total; choose a bar chart or change the filters."
                )
            labels = [
                _text(row["x"]) + (f" · {_text(row['color'])}" if request.color else "")
                for row in data.rows
            ]
            figure.add_trace(
                go.Pie(
                    labels=labels,
                    values=values,
                    hole=0.45,
                    sort=False,
                    marker={
                        "colors": [_COLORS[index % len(_COLORS)] for index in range(len(labels))],
                        "line": {"color": "white", "width": 2},
                    },
                    textinfo="percent" if len(labels) <= _LEGEND_LIMIT else "none",
                    hovertemplate="%{label}<br>%{meta[1]}: %{value:,.6~g}<br>Share: %{percent}<extra></extra>",
                    name=y_label,
                )
            )
            showlegend = len(labels) <= _LEGEND_LIMIT
        else:
            for index, (name, group) in enumerate(groups):
                color = _COLORS[index % len(_COLORS)]
                if kind == "line":
                    group = sorted(group, key=lambda row: (row["x"] is None, row["x"]))
                x_values = [_category(row["x"]) for row in group] if request.x else None
                y_values = [_value(row["y"]) for row in group]
                common = {"x": x_values, "y": y_values, "name": name, "hovertemplate": _HOVER_XY}
                if kind in {"bar", "histogram"}:
                    figure.add_trace(go.Bar(**common, marker_color=color))
                elif kind == "line":
                    figure.add_trace(
                        go.Scatter(
                            **common,
                            mode="lines+markers",
                            line={"color": color, "width": 2},
                            marker={"size": 5},
                            connectgaps=False,
                        )
                    )
                elif kind == "box":
                    figure.add_trace(
                        go.Box(**common, marker_color=color, boxpoints="outliers", jitter=0.2)
                    )

    figure.update_traces(meta=[x_label, y_label, _text(request.color or "Color")])
    aggregation = (
        (request.aggregation if request.y else "count")
        if kind in {"bar", "line", "pie"}
        else ("count" if kind in {"histogram", "heatmap"} else None)
    )

    counts = (
        f"Source rows: {data.source_rows:,} · Filtered rows: {data.filtered_rows:,} · "
        f"Plotted rows: {data.plotted_rows:,}"
    )
    if aggregation:
        counts += f" · Aggregation: {aggregation.title()}"
    disclosure_lines = [counts, f"Strategy: {data.strategy}"]
    if data.warnings:
        disclosure_lines.append("Warnings: " + " · ".join(data.warnings))
    wrapped_lines = [line for text in disclosure_lines for line in wrap(text, width=48)]
    disclosure = "<br>".join(_text(line) for line in wrapped_lines)
    bottom_margin = max(130, 95 + 16 * len(wrapped_lines))
    figure.update_layout(
        template="plotly_white",
        autosize=True,
        height=max(560, 340 + bottom_margin),
        title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 22}, "automargin": True},
        font={"family": "Inter, Arial, sans-serif", "size": 13, "color": "#334155"},
        paper_bgcolor="white",
        plot_bgcolor="white",
        colorway=list(_COLORS),
        margin={"l": 65, "r": 40, "t": 85, "b": bottom_margin},
        xaxis={
            "title": {"text": x_label, "standoff": 14},
            "automargin": True,
            "showgrid": False,
            "zeroline": False,
            "tickfont": {"size": 11},
        },
        yaxis={
            "title": {"text": y_label, "standoff": 12},
            "automargin": True,
            "gridcolor": "#E2E8F0",
            "zerolinecolor": "#94A3B8",
            "tickfont": {"size": 11},
        },
        hoverlabel={"bgcolor": "white", "font": {"size": 13}, "namelength": -1},
        showlegend=showlegend,
        legend={
            "title": {"text": _text(request.color or request.x or "")},
            "orientation": "h",
            "y": 1.12,
            "x": 0,
            "font": {"size": 11},
        },
        annotations=[
            {
                "text": disclosure,
                "xref": "paper",
                "yref": "paper",
                "x": 0,
                "y": -0.25,
                "xanchor": "left",
                "yanchor": "top",
                "align": "left",
                "showarrow": False,
                "font": {"size": 11, "color": "#64748B"},
            }
        ],
        meta={
            "source_rows": data.source_rows,
            "filtered_rows": data.filtered_rows,
            "plotted_rows": data.plotted_rows,
            "strategy": _text(data.strategy),
            "warnings": [_text(item) for item in data.warnings],
            "chart_type": kind,
            "aggregation": aggregation,
            "filter_count": len(request.filters),
        },
        barmode="group",
        boxmode="group",
        bargap=0.05 if kind == "histogram" else 0.25,
    )
    if kind in {"bar", "histogram"}:
        figure.update_yaxes(rangemode="tozero")
    if not data.rows:
        figure.add_annotation(
            text="No rows to display after filters",
            x=0.5,
            y=0.5,
            xref="paper",
            yref="paper",
            showarrow=False,
        )
    return figure
