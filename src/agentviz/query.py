"""Bounded, generated chart queries over registered local data.

Sampling orders projected values by DuckDB's hash, then by their values. It is
repeatable for a fixed DuckDB version and is intentionally *not* a uniform random
sample: duplicate values share a hash. No physical row order or thread scheduling
is used as a tie-break. Bins use double-precision boundaries, with exact SQL row
counts; a row on the maximum boundary belongs to the last bin.
"""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from agentviz.models import ChartRequest, Filter, QueryResult
from agentviz.source import DataSource, quote_identifier

_AGGREGATES = {"sum": "SUM", "mean": "AVG", "min": "MIN", "max": "MAX", "median": "MEDIAN"}
_COMPARISONS = {"eq": "=", "ne": "<>", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}
_NUMERIC = {
    "TINYINT",
    "SMALLINT",
    "INTEGER",
    "BIGINT",
    "HUGEINT",
    "UTINYINT",
    "USMALLINT",
    "UINTEGER",
    "UBIGINT",
    "UHUGEINT",
    "FLOAT",
    "DOUBLE",
    "REAL",
    "DECIMAL",
    "NUMERIC",
    "BIGNUM",
}


def _is_numeric(dtype: str) -> bool:
    return dtype.upper().split("(")[0].strip() in _NUMERIC


def _is_temporal(dtype: str) -> bool:
    return dtype.upper().startswith(("DATE", "TIMESTAMP", "TIME"))


def _supports_finite(dtype: str) -> bool:
    return _is_numeric(dtype) or dtype.upper().startswith(("DATE", "TIMESTAMP"))


def _filters(filters: list[Filter]) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    values: list[Any] = []
    for item in filters:
        column = quote_identifier(item.column)
        if item.op in {"is_null", "not_null"} or (item.op in {"eq", "ne"} and item.value is None):
            negate = item.op in {"not_null", "ne"}
            clauses.append(f"{column} IS {'NOT ' if negate else ''}NULL")
        elif item.op == "in":
            if not item.value:
                clauses.append("FALSE")
            else:
                clauses.append(f"{column} IN ({', '.join('?' for _ in item.value)})")
                values.extend(item.value)
        else:
            clauses.append(f"{column} {_COMPARISONS[item.op]} ?")
            values.append(item.value)
    return " AND ".join(clauses) or "TRUE", values


def _json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, timedelta):
        return str(value)
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _bin_expressions(low: float, high: float, bins: int) -> tuple[str, str]:
    """Scale only overflowing spans, avoiding unnecessary rounding at edges."""
    span = high - low
    scale = max(abs(low), abs(high), 1.0) if not math.isfinite(span) else 1.0
    lower = low / scale
    width = ((high / scale - lower) if scale != 1.0 else span) / bins
    if width == 0:
        return "0", repr(low)
    index = (
        f"LEAST({bins - 1}, GREATEST(0, "
        f"CAST(FLOOR(((_number / {scale!r}) - {lower!r}) / {width!r}) AS BIGINT)))"
    )
    center = f"(({lower!r} + (_bin + 0.5) * {width!r}) * {scale!r})"
    return index, center


def _line(
    source: DataSource,
    base: str,
    parameters: list[Any],
    request: ChartRequest,
    aggregate: str,
    dtype: str,
    warnings: list[str],
) -> tuple[list[dict[str, Any]], str]:
    color = ", color" if request.color else ""
    rows = source.fetch(
        f"{base} SELECT x, {aggregate} AS y{color} FROM eligible "
        f"GROUP BY x{color} ORDER BY x{color} LIMIT {request.max_points + 1}",
        parameters,
    )
    if len(rows) <= request.max_points:
        return rows, "Repeated x values aggregated within each color series"

    selected = "eligible"
    series = 1
    if request.color:
        series = int(
            source.scalar(
                f"{base} SELECT COUNT(*) FROM (SELECT color FROM eligible GROUP BY color)",
                parameters,
            )
        )
        if series > request.max_points:
            base += (
                f", selected_colors AS (SELECT color FROM eligible GROUP BY color "
                f"ORDER BY COUNT(*) DESC, color NULLS LAST LIMIT {request.max_points}), "
                "selected AS (SELECT e.* FROM eligible e JOIN selected_colors c "
                "ON e.color IS NOT DISTINCT FROM c.color)"
            )
            selected = "selected"
            warnings.append(
                f"Color series truncated from {series} to {request.max_points} by source row count."
            )
            series = request.max_points
    bins = max(1, request.max_points // series)
    number = "epoch(x)" if _is_temporal(dtype) else "CAST(x AS DOUBLE)"
    base += f", numbered AS (SELECT *, {number} AS _number FROM {selected})"
    extent = source.fetch(
        f"{base} SELECT MIN(_number) AS lo, MAX(_number) AS hi FROM numbered", parameters
    )[0]
    index, center = _bin_expressions(float(extent["lo"]), float(extent["hi"]), bins)
    if _is_temporal(dtype):
        center = f"timezone('UTC', to_timestamp({center}))"
        if dtype.upper().startswith("TIME") and not dtype.upper().startswith("TIMESTAMP"):
            center = f"CAST({center} AS TIME)"
        warnings.append("Temporal line bin centers are expressed in UTC.")
    rows = source.fetch(
        f"{base}, binned AS (SELECT *, {index} AS _bin FROM numbered) "
        f"SELECT {center} AS x, {aggregate} AS y{color} FROM binned "
        f"GROUP BY _bin{color} ORDER BY x{color} LIMIT {request.max_points}",
        parameters,
    )
    warnings.append(
        f"Line reduced to at most {bins} equal-width x bins per retained color series; "
        "aggregates recomputed on original rows, using double-precision bin boundaries."
    )
    return rows, "Equal-width x bin aggregation of original rows"


def _histogram(
    source: DataSource,
    base: str,
    parameters: list[Any],
    request: ChartRequest,
    warnings: list[str],
) -> tuple[list[dict[str, Any]], str]:
    bins = min(request.bins, request.max_points)
    if bins < request.bins:
        warnings.append(
            f"Histogram bins reduced from {request.bins} to {bins} to respect max_points."
        )
    extent = source.fetch(f"{base} SELECT MIN(x) AS lo, MAX(x) AS hi FROM eligible", parameters)[0]
    if extent["lo"] == extent["hi"]:
        return source.fetch(
            f"{base} SELECT MIN(x) AS x, COUNT(*) AS y FROM eligible", parameters
        ), "Exact histogram counts (constant x)"
    index, center = _bin_expressions(float(extent["lo"]), float(extent["hi"]), bins)
    rows = source.fetch(
        f"{base}, numbered AS (SELECT CAST(x AS DOUBLE) AS _number FROM eligible), "
        f"counts AS (SELECT {index} AS _bin, COUNT(*) AS y FROM numbered GROUP BY _bin) "
        f"SELECT {center} AS x, COALESCE(y, 0) AS y "
        f"FROM range({bins}) AS all_bins(_bin) LEFT JOIN counts USING (_bin) ORDER BY _bin",
        parameters,
    )
    centers = [_json_safe(row["x"]) for row in rows]
    if len(set(centers)) < len(centers):
        warnings.append(
            "Histogram collapsed to one bin because bin centers are indistinguishable at double precision; all eligible rows are counted."
        )
        return [{"x": _json_safe(extent["lo"]), "y": sum(row["y"] for row in rows)}], (
            "Exact histogram counts (one bin: indistinguishable double-precision centers)"
        )
    warnings.append(
        "Histogram uses double-precision equal-width boundaries; counts are exact, including the maximum value."
    )
    return rows, "Exact SQL histogram bin counts"


def _heatmap(
    source: DataSource,
    base: str,
    parameters: list[Any],
    request: ChartRequest,
    eligible_rows: int,
    warnings: list[str],
) -> tuple[list[dict[str, Any]], str]:
    # Plotly expands sparse triplets to a Cartesian grid in the browser.
    base += ", pair_counts AS (SELECT x, y, COUNT(*) AS count FROM eligible GROUP BY x, y)"
    dimensions = source.fetch(
        f"{base} SELECT COUNT(DISTINCT x) AS nx, COUNT(DISTINCT y) AS ny, "
        "COUNT(*) AS pairs FROM pair_counts",
        parameters,
    )[0]
    budget = min(request.max_points, 50000)
    selected = "pair_counts"
    if dimensions["nx"] * dimensions["ny"] > budget:
        # Pick the closest balanced integer rectangle whose area fits the
        # budget.  A square-only limit (isqrt on both axes) can leave unused
        # capacity: max_points=20 would retain a 4x4 grid instead of 4x5.
        # Prefer the most balanced rectangle when several have the same area;
        # this keeps the browser's Cartesian expansion bounded without
        # arbitrarily collapsing one dimension to a single category.
        axis_limit = min(int(dimensions["nx"]), budget)
        y_limit = min(int(dimensions["ny"]), budget)
        best_area = 0
        best_balance = math.inf
        best_x = 1
        best_y = 1
        for candidate_x in range(1, axis_limit + 1):
            candidate_y = min(y_limit, budget // candidate_x)
            area = candidate_x * candidate_y
            balance = abs(candidate_x - candidate_y)
            if area > best_area or (area == best_area and balance < best_balance):
                best_area = area
                best_balance = balance
                best_x = candidate_x
                best_y = candidate_y
        base += (
            f", x_axis AS (SELECT x FROM pair_counts GROUP BY x "
            f"ORDER BY SUM(count) DESC, x LIMIT {best_x}), "
            "y_axis AS (SELECT p.y FROM pair_counts p JOIN x_axis USING (x) "
            f"GROUP BY p.y ORDER BY SUM(p.count) DESC, p.y LIMIT {best_y}), "
            "selected_pairs AS (SELECT p.* FROM pair_counts p "
            "JOIN x_axis USING (x) JOIN y_axis USING (y))"
        )
        selected = "selected_pairs"
        retained = source.fetch(
            f"{base} SELECT COUNT(DISTINCT x) AS nx, COUNT(DISTINCT y) AS ny, "
            "COUNT(*) AS pairs, COALESCE(SUM(count), 0) AS represented FROM selected_pairs",
            parameters,
        )[0]
        warnings.append(
            f"Heatmap axes truncated from {dimensions['nx']} x {dimensions['ny']} to "
            f"{retained['nx']} x {retained['ny']} categories by row count "
            f"(x first, then y within retained x) to cap the Cartesian grid at {budget} cells; "
            f"excluded {dimensions['pairs'] - retained['pairs']} groups representing "
            f"{eligible_rows - retained['represented']} eligible source rows."
        )
    rows = source.fetch(
        f"{base} SELECT x, y, count FROM {selected} ORDER BY count DESC, x, y LIMIT {budget}",
        parameters,
    )
    return rows, "Exact x/y pair counts with count-ranked axes bounded to the Cartesian grid budget"


def query_chart(source: DataSource, request: ChartRequest) -> QueryResult:
    """Execute an already planned specification with bounded standard-alias rows.

    Identifiers must be exact schema members and are quoted; filter values are
    bound parameters. Filtered counts include null/nonfinite rows subsequently
    omitted from chart axes/measures, and these omissions are disclosed.
    """
    schema = dict(source.schema())
    for column in [request.x, request.y, request.color, *(item.column for item in request.filters)]:
        if column is not None and column not in schema:
            raise ValueError(f"Unknown column: {column!r}")
    chart = request.chart_type
    if chart == "auto":
        raise ValueError("query_chart requires an already planned chart type")
    if request.x is None and chart != "box":
        raise ValueError(f"{chart} requires an x column")
    if chart in {"scatter", "box", "heatmap"} and request.y is None:
        raise ValueError(f"{chart} requires a y column")
    count = request.aggregation == "count" or (chart in {"bar", "pie"} and request.y is None)
    if chart == "line" and not count and request.y is None:
        raise ValueError("line requires a y column unless aggregation is count")
    numeric_columns = []
    if chart in {"histogram", "scatter"}:
        numeric_columns.append(request.x)
    if chart in {"scatter", "box"} or (chart in {"bar", "pie", "line"} and not count):
        numeric_columns.append(request.y)
    for column in numeric_columns:
        if column is not None and not _is_numeric(schema[column]):
            # CSV inference assigns VARCHAR to an entirely empty column.
            if chart != "histogram" or source.scalar(
                f"SELECT COUNT({quote_identifier(column)}) FROM data"
            ):
                raise ValueError(f"Chart requires a numeric column: {column!r}")
    if (
        chart == "line"
        and request.x is not None
        and not (_is_numeric(schema[request.x]) or _is_temporal(schema[request.x]))
    ):
        raise ValueError("line x column must be numeric or temporal")

    where, parameters = _filters(request.filters)
    source_rows = source.row_count()
    filtered_rows = (
        source_rows
        if not request.filters
        else int(source.scalar(f"SELECT COUNT(*) FROM data WHERE {where}", parameters))
    )
    warnings: list[str] = []
    projections: list[str] = []
    required: list[str] = []

    def projection(column: str, alias: str) -> str:
        name = quote_identifier(column)
        if schema[column].upper() in {"TIMESTAMP WITH TIME ZONE", "TIMESTAMPTZ"}:
            name = f"timezone('UTC', {name})"
            if "Timezone-aware plot labels are normalized to UTC." not in warnings:
                warnings.append("Timezone-aware plot labels are normalized to UTC.")
        return f"{name} AS {alias}"

    if request.x is not None:
        projections.append(projection(request.x, "x"))
        required.append(request.x)
    if chart in {"scatter", "box", "heatmap"} and request.y is not None:
        projections.append(projection(request.y, "y"))
        required.append(request.y)
    if chart in {"bar", "pie", "line"} and not count and request.y is not None:
        projections.append(projection(request.y, "_value"))
        required.append(request.y)
    use_color = request.color is not None and chart not in {"histogram", "heatmap"}
    if use_color and request.color is not None:
        projections.append(projection(request.color, "color"))
    valid = []
    for column in dict.fromkeys(required):
        name = quote_identifier(column)
        valid.append(f"{name} IS NOT NULL")
        if _supports_finite(schema[column]):
            valid.append(f"isfinite({name})")
    if use_color and request.color is not None and _supports_finite(schema[request.color]):
        name = quote_identifier(request.color)
        valid.append(f"({name} IS NULL OR isfinite({name}))")
    base = (
        f"WITH filtered AS (SELECT * FROM data WHERE {where}), "
        f"eligible AS (SELECT {', '.join(projections)} FROM filtered WHERE {' AND '.join(valid) or 'TRUE'})"
    )
    eligible_rows = int(source.scalar(f"{base} SELECT COUNT(*) FROM eligible", parameters))
    if eligible_rows < filtered_rows:
        warnings.append(
            f"Excluded {filtered_rows - eligible_rows} rows with null or nonfinite required axes/measures or nonfinite color values."
        )
    if chart == "heatmap":
        warnings.append(
            "Heatmap cells always show row counts; other aggregation choices and color are ignored."
        )
    elif chart == "histogram" and request.color is not None:
        warnings.append("Histogram color is ignored; counts cover all filtered eligible rows.")
    aggregate = "COUNT(*)" if count else f"{_AGGREGATES[request.aggregation]}(_value)"
    color = ", color" if use_color else ""
    rows: list[dict[str, Any]]
    if not eligible_rows:
        rows, strategy = [], "No eligible rows to plot"
        warnings.append("No eligible rows remain after filtering and null/nonfinite exclusions.")
    elif chart in {"bar", "pie"}:
        limit = min(request.top_k, request.max_points)
        rows = source.fetch(
            f"{base} SELECT x, {aggregate} AS y{color} FROM eligible GROUP BY x{color} "
            f"ORDER BY y DESC NULLS LAST, x{color} LIMIT {limit + 1}",
            parameters,
        )
        if len(rows) > limit:
            warnings.append(
                f"Output groups truncated to top {limit} by aggregate value across all color series."
            )
            rows = rows[:limit]
        strategy = f"{'Count' if count else request.aggregation.title()} aggregation by x{color}; top {limit} groups"
    elif chart == "line":
        assert request.x is not None
        rows, strategy = _line(
            source, base, parameters, request, aggregate, schema[request.x], warnings
        )
    elif chart == "histogram":
        rows, strategy = _histogram(source, base, parameters, request, warnings)
    elif chart == "heatmap":
        rows, strategy = _heatmap(source, base, parameters, request, eligible_rows, warnings)
    else:
        aliases = ["x"] if request.x is not None else []
        aliases.append("y")
        if use_color:
            aliases.append("color")
        columns = ", ".join(aliases)
        ties = ", ".join(f"{alias} ASC NULLS LAST" for alias in aliases)
        rows = source.fetch(
            f"{base} SELECT {columns} FROM eligible ORDER BY hash({columns}), {ties} LIMIT {request.max_points}",
            parameters,
        )
        if eligible_rows > request.max_points:
            strategy = "Deterministic value-hash sample with stable value tie-breaks"
            warnings.append(
                f"Sampled {len(rows)} of {eligible_rows} eligible rows by value hash; not a uniform random sample. Duplicates share a hash; stable within a DuckDB version."
            )
        else:
            strategy = "All eligible points in deterministic value-hash order"
    if any(row.get("color", "") is None for row in rows):
        warnings.append("Null color labels are retained as null.")
    if any(isinstance(value, Decimal) for row in rows for value in row.values()):
        warnings.append("Decimal plot values converted to double precision.")
    if any(
        isinstance(value, float) and not math.isfinite(value)
        for row in rows
        for value in row.values()
    ):
        warnings.append("Nonfinite aggregate results converted to null.")
    safe_rows = [_json_safe(row) for row in rows]
    if len(safe_rows) > request.max_points:
        raise RuntimeError("Chart query exceeded its output row bound")
    return QueryResult(
        rows=safe_rows,
        source_rows=source_rows,
        filtered_rows=filtered_rows,
        plotted_rows=len(safe_rows),
        strategy=strategy,
        warnings=warnings,
    )
