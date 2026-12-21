"""Choose chart axes from public metadata without executing user supplied text."""

from collections.abc import Collection, Sequence

from agentviz.models import ChartRequest, ColumnProfile, DatasetProfile

_CATEGORIES = {"categorical", "boolean"}
_PLOTTABLE = {"numeric", "temporal", *_CATEGORIES}


def _first(
    columns: Sequence[ColumnProfile], kinds: Collection[str], *, exclude: str | None = None
) -> str | None:
    return next(
        (column.name for column in columns if column.kind in kinds and column.name != exclude),
        None,
    )


def _require_kind(
    columns: dict[str, ColumnProfile],
    name: str | None,
    role: str,
    kinds: Collection[str],
    expected: str,
) -> None:
    if name is None:
        raise ValueError(f"Chart requires {role} with {expected} data; select a compatible column.")
    if columns[name].kind not in kinds:
        raise ValueError(
            f"{role} column {name!r} must be {expected}; found {columns[name].kind}."
        )


def _auto_axes(
    columns: Sequence[ColumnProfile], by_name: dict[str, ColumnProfile], plan: ChartRequest
) -> None:
    numeric = _first(columns, {"numeric"}, exclude=plan.x or plan.y)
    temporal = _first(columns, {"temporal"})
    category = _first(columns, _CATEGORIES)

    if plan.y is not None and plan.aggregation != "count":
        _require_kind(by_name, plan.y, "y", {"numeric"}, "numeric")

    if plan.x is not None:
        x_kind = by_name[plan.x].kind
        if x_kind == "temporal" and (plan.y is not None or numeric is not None):
            plan.chart_type = "line"
            if plan.y is None and plan.aggregation != "count":
                plan.y = numeric
        elif x_kind in _CATEGORIES or x_kind == "temporal":
            plan.chart_type = "bar"
            if plan.y is None and plan.aggregation != "count":
                plan.y = numeric
        elif plan.y is not None and by_name[plan.y].kind != "numeric":
            plan.chart_type = "bar"  # A count request may retain an ignored categorical y.
        elif plan.y is not None or numeric is not None:
            plan.chart_type = "scatter"
            plan.y = plan.y if plan.y is not None else numeric
        else:
            plan.chart_type = "histogram"
        return

    if plan.y is not None and by_name[plan.y].kind != "numeric":
        plan.chart_type = "bar"
        plan.x = category or temporal or plan.y
    elif temporal is not None and (plan.y is not None or numeric is not None):
        plan.chart_type = "line"
        plan.x = temporal
        if plan.y is None and plan.aggregation != "count":
            plan.y = numeric
    elif category is not None and (plan.y is not None or numeric is not None):
        plan.chart_type = "bar"
        plan.x = category
        if plan.y is None and plan.aggregation != "count":
            plan.y = numeric
    elif numeric is not None:
        plan.x = numeric
        second = plan.y or _first(columns, {"numeric"}, exclude=numeric)
        if second is not None:
            plan.chart_type = "scatter"
            plan.y = second
        else:
            plan.chart_type = "histogram"
    elif plan.y is not None:
        plan.chart_type = "box"
    else:
        plan.chart_type = "bar"
        plan.x = category or temporal


def plan_chart(profile: DatasetProfile, request: ChartRequest) -> ChartRequest:
    """Return a validated, fully planned copy while respecting explicit axes.

    Boolean columns behave as categories. All-null and nested/unsupported columns
    cannot supply plotted axes. Heatmaps are pair counts in version 0.1.
    """
    if profile.row_count == 0:
        raise ValueError("Cannot chart an empty dataset (zero rows).")

    by_name = {column.name: column for column in profile.columns}
    for role in ("x", "y", "color"):
        name = getattr(request, role)
        if name is None:
            continue
        if name not in by_name:
            raise ValueError(f"Unknown {role} column {name!r}; select a column from the profile.")
        if role == "y":
            continue  # Resolved count charts may ignore an existing y column entirely.
        column = by_name[name]
        if column.kind not in _PLOTTABLE:
            raise ValueError(f"{role} column {name!r} is not plottable ({column.kind}).")
        if column.null_count >= profile.row_count:
            raise ValueError(f"{role} column {name!r} contains only null values.")

    for condition in request.filters:
        if condition.column not in by_name:
            raise ValueError(f"Unknown filter column {condition.column!r}.")

    columns = [
        column
        for column in profile.columns
        if column.kind in _PLOTTABLE and column.null_count < profile.row_count
    ]
    if not columns:
        raise ValueError("Dataset has no plottable columns with non-null values.")

    plan = request.model_copy(deep=True)
    if plan.chart_type == "auto":
        _auto_axes(columns, by_name, plan)

    if plan.chart_type in {"bar", "pie"}:
        if plan.x is None:
            plan.x = (
                _first(columns, _CATEGORIES, exclude=plan.y)
                or _first(columns, {"temporal"}, exclude=plan.y)
                or _first(columns, {"numeric"}, exclude=plan.y)
            )
        _require_kind(by_name, plan.x, "x", _PLOTTABLE, "plottable")
        if plan.y is None:
            plan.aggregation = "count"
        elif plan.aggregation != "count":
            _require_kind(by_name, plan.y, "y", {"numeric"}, "numeric")
    elif plan.chart_type == "line":
        if plan.x is None:
            plan.x = _first(columns, {"temporal"}, exclude=plan.y) or _first(
                columns, {"numeric"}, exclude=plan.y
            )
        _require_kind(by_name, plan.x, "x", {"temporal", "numeric"}, "temporal or numeric")
        if plan.aggregation != "count":
            if plan.y is None:
                plan.y = _first(columns, {"numeric"}, exclude=plan.x)
            _require_kind(by_name, plan.y, "y", {"numeric"}, "numeric")
    elif plan.chart_type == "scatter":
        if plan.x is None:
            plan.x = _first(columns, {"numeric"}, exclude=plan.y)
        _require_kind(by_name, plan.x, "x", {"numeric"}, "numeric")
        if plan.y is None:
            plan.y = _first(columns, {"numeric"}, exclude=plan.x)
        _require_kind(by_name, plan.y, "y", {"numeric"}, "numeric")
    elif plan.chart_type == "histogram":
        if plan.x is None:
            plan.x = _first(columns, {"numeric"})
        _require_kind(by_name, plan.x, "x", {"numeric"}, "numeric")
        if plan.y is not None:
            _require_kind(by_name, plan.y, "y", {"numeric"}, "numeric")
    elif plan.chart_type == "heatmap":
        _require_kind(by_name, plan.x, "x", _PLOTTABLE, "plottable")
        _require_kind(by_name, plan.y, "y", _PLOTTABLE, "plottable")
        plan.aggregation = "count"
    elif plan.chart_type == "box":
        if plan.x is not None:
            _require_kind(by_name, plan.x, "x", _CATEGORIES, "categorical or boolean")
        if plan.y is None:
            plan.y = _first(columns, {"numeric"}, exclude=plan.x)
        _require_kind(by_name, plan.y, "y", {"numeric"}, "numeric")

    ignores_y = plan.aggregation == "count" and plan.chart_type in {"bar", "pie", "line"}
    if plan.y is not None and not ignores_y:
        column = by_name[plan.y]
        if column.kind not in _PLOTTABLE:
            raise ValueError(f"y column {plan.y!r} is not plottable ({column.kind}).")
        if column.null_count >= profile.row_count:
            raise ValueError(f"y column {plan.y!r} contains only null values.")

    return plan
