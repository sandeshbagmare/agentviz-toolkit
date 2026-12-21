"""Public model boundaries and bounded tool responses."""

import json

import pytest
from pydantic import ValidationError

from agentviz.models import (
    ChartRequest,
    ChartResult,
    ColumnProfile,
    DatasetProfile,
    Filter,
    QueryResult,
)

COLUMN = {
    "name": "revenue",
    "dtype": "DOUBLE",
    "kind": "numeric",
    "null_count": 0,
    "distinct_count": 3,
}
QUERY = {
    "rows": [{"x": "East", "y": 12.5}],
    "source_rows": 100,
    "filtered_rows": 90,
    "plotted_rows": 1,
    "strategy": "grouped mean; top 20 groups",
}
CHART = {
    "chart_id": "abc123",
    "chart_type": "bar",
    "figure": {"data": [{"type": "bar", "x": ["East"], "y": [12.5]}]},
    "html_path": "/artifacts/abc123.html",
    "json_path": "/artifacts/abc123.json",
    "source_rows": 100,
    "filtered_rows": 90,
    "plotted_rows": 1,
    "strategy": "grouped mean; top 20 groups",
    "warnings": ["Only the highest 20 groups are shown."],
}


def test_chart_request_defaults_are_bounded_and_ready_for_planning():
    assert ChartRequest().model_dump() == {
        "chart_type": "auto",
        "x": None,
        "y": None,
        "color": None,
        "aggregation": "mean",
        "max_points": 2000,
        "top_k": 20,
        "bins": 40,
        "title": None,
        "filters": [],
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("max_points", 19),
        ("max_points", 50001),
        ("top_k", 0),
        ("top_k", 201),
        ("bins", 1),
        ("bins", 201),
        ("title", "x" * 201),
        ("filters", [{"column": "revenue", "op": "gt", "value": 0}] * 21),
    ],
)
def test_request_rejects_values_beyond_public_limits(field, value):
    with pytest.raises(ValidationError):
        ChartRequest(**{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("max_points", 20),
        ("max_points", 50000),
        ("top_k", 1),
        ("top_k", 200),
        ("bins", 2),
        ("bins", 200),
        ("title", "x" * 200),
    ],
)
def test_request_accepts_values_at_public_limits(field, value):
    assert getattr(ChartRequest(**{field: value}), field) == value


def test_request_parses_twenty_nested_filters():
    request = ChartRequest(filters=[{"column": "revenue", "op": "gte", "value": 5}] * 20)
    assert len(request.filters) == 20
    assert all(isinstance(item, Filter) for item in request.filters)
    assert request.filters[0].value == 5


@pytest.mark.parametrize(
    ("model", "values"),
    [
        (Filter, {"column": "revenue", "op": "execute"}),
        (ChartRequest, {"chart_type": "3d"}),
        (ChartRequest, {"aggregation": "eval"}),
        (ColumnProfile, {**COLUMN, "kind": "blob"}),
    ],
)
def test_models_reject_unrecognized_operations_and_kinds(model, values):
    with pytest.raises(ValidationError):
        model(**values)


@pytest.mark.parametrize(
    ("model", "values"),
    [
        (Filter, {"column": "revenue", "op": "eq"}),
        (ChartRequest, {}),
        (ColumnProfile, COLUMN),
        (DatasetProfile, {"dataset_id": "sales", "row_count": 100, "columns": [], "preview": []}),
        (QueryResult, QUERY),
        (ChartResult, CHART),
    ],
)
def test_all_public_models_reject_unknown_fields(model, values):
    with pytest.raises(ValidationError):
        model(**values, arbitrary_sql="DROP TABLE data")


@pytest.mark.parametrize("value", [[1] * 1000, tuple(range(1000))])
def test_in_filter_accepts_a_bounded_collection(value):
    assert len(Filter(column="revenue", op="in", value=value).value) == 1000


@pytest.mark.parametrize("value", [[1] * 1001, tuple(range(1001)), "East", 1, None])
def test_in_filter_rejects_overlong_or_noncollection_values(value):
    with pytest.raises(ValidationError):
        Filter(column="revenue", op="in", value=value)


def test_null_filters_need_no_value_and_scalar_filters_preserve_values():
    assert Filter(column="revenue", op="is_null").value is None
    assert Filter(column="revenue", op="not_null").value is None
    assert Filter(column="region", op="eq", value="East").value == "East"


def test_preview_accepts_five_rows_and_profile_accepts_two_hundred_columns():
    profile = DatasetProfile(
        dataset_id="sales",
        row_count=100,
        columns=[{**COLUMN, "name": f"column_{i}"} for i in range(200)],
        preview=[{"revenue": i} for i in range(5)],
    )
    assert len(profile.columns) == 200
    assert len(profile.preview) == 5


@pytest.mark.parametrize(
    "values",
    [
        {"preview": [{"revenue": 1}] * 6, "columns": []},
        {"preview": [], "columns": [COLUMN] * 201},
    ],
)
def test_profile_rejects_metadata_above_public_limits(values):
    with pytest.raises(ValidationError):
        DatasetProfile(dataset_id="sales", row_count=100, **values)


@pytest.mark.parametrize(
    ("model", "values", "field"),
    [
        (ColumnProfile, COLUMN, "null_count"),
        (ColumnProfile, COLUMN, "distinct_count"),
        (
            DatasetProfile,
            {"dataset_id": "sales", "row_count": 100, "columns": [], "preview": []},
            "row_count",
        ),
        (QueryResult, QUERY, "source_rows"),
        (QueryResult, QUERY, "filtered_rows"),
        (QueryResult, QUERY, "plotted_rows"),
        (ChartResult, CHART, "source_rows"),
        (ChartResult, CHART, "filtered_rows"),
        (ChartResult, CHART, "plotted_rows"),
    ],
)
def test_models_reject_negative_counts(model, values, field):
    with pytest.raises(ValidationError):
        model(**{**values, field: -1})


def test_mutable_defaults_do_not_leak_between_requests_or_results():
    request = ChartRequest()
    request.filters.append(Filter(column="region", op="eq", value="East"))
    assert ChartRequest().filters == []

    profile = DatasetProfile(dataset_id="sales", row_count=0, columns=[], preview=[])
    profile.warnings.append("No rows.")
    assert DatasetProfile(dataset_id="other", row_count=0, columns=[], preview=[]).warnings == []

    query = QueryResult(**QUERY)
    query.warnings.append("Truncated.")
    assert QueryResult(**QUERY).warnings == []


def test_tool_payload_is_json_safe_metadata_without_serializing_figure():
    result = ChartResult(**{**CHART, "figure": {"unsupported_heavy_object": object()}})
    payload = result.tool_payload()

    assert payload == {
        "chart_id": "abc123",
        "chart_type": "bar",
        "html_path": "/artifacts/abc123.html",
        "json_path": "/artifacts/abc123.json",
        "source_rows": 100,
        "filtered_rows": 90,
        "plotted_rows": 1,
        "strategy": "grouped mean; top 20 groups",
        "warnings": ["Only the highest 20 groups are shown."],
    }
    assert json.loads(json.dumps(payload, allow_nan=False)) == payload
    assert len(json.dumps(payload)) < 1000


def test_mutating_tool_payload_does_not_mutate_result():
    result = ChartResult(**CHART)
    payload = result.tool_payload()
    payload["warnings"].append("Caller-only annotation.")
    assert result.warnings == ["Only the highest 20 groups are shown."]
