"""Validated chart specifications, dataset metadata, and bounded tool results."""

from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Filter(_StrictModel):
    """One allowlisted comparison against a dataset column."""

    column: str
    op: Literal["eq", "ne", "gt", "gte", "lt", "lte", "in", "is_null", "not_null"]
    value: Any = None

    @model_validator(mode="after")
    def validate_in_values(self) -> Self:
        if self.op == "in":
            if not isinstance(self.value, (list, tuple)):
                raise ValueError("'in' filters require a list or tuple of values")
            if len(self.value) > 1000:
                raise ValueError("'in' filters allow at most 1000 values")
        return self


class ChartRequest(_StrictModel):
    """A declarative chart request; it never contains executable code."""

    chart_type: Literal["auto", "bar", "line", "scatter", "histogram", "heatmap", "box", "pie"] = (
        "auto"
    )
    x: str | None = None
    y: str | None = None
    color: str | None = None
    aggregation: Literal["count", "sum", "mean", "min", "max", "median"] = "mean"
    max_points: int = Field(default=2000, ge=20, le=50000)
    top_k: int = Field(default=20, ge=1, le=200)
    bins: int = Field(default=40, ge=2, le=200)
    title: str | None = Field(default=None, max_length=200)
    filters: list[Filter] = Field(default_factory=list, max_length=20)


class ColumnProfile(_StrictModel):
    """Public metadata for a single source column."""

    name: str
    dtype: str
    kind: Literal["numeric", "temporal", "categorical", "boolean", "other"]
    null_count: int = Field(ge=0)
    distinct_count: int = Field(ge=0)


class DatasetProfile(_StrictModel):
    """Bounded public dataset metadata without a local source path."""

    dataset_id: str
    row_count: int = Field(ge=0)
    columns: list[ColumnProfile] = Field(max_length=200)
    preview: list[dict[str, Any]] = Field(max_length=5)
    warnings: list[str] = Field(default_factory=list)


class QueryResult(_StrictModel):
    """Rows prepared for plotting, with disclosure of their source counts."""

    rows: list[dict[str, Any]]
    source_rows: int = Field(ge=0)
    filtered_rows: int = Field(ge=0)
    plotted_rows: int = Field(ge=0)
    strategy: str
    warnings: list[str] = Field(default_factory=list)


class ChartResult(_StrictModel):
    """A rendered figure plus its persisted artifacts and disclosure metadata."""

    chart_id: str
    chart_type: str
    figure: dict[str, Any]
    html_path: str
    json_path: str
    source_rows: int = Field(ge=0)
    filtered_rows: int = Field(ge=0)
    plotted_rows: int = Field(ge=0)
    strategy: str
    warnings: list[str]

    def tool_payload(self) -> dict[str, Any]:
        """Return JSON-safe metadata while excluding the potentially large figure."""
        return self.model_dump(mode="json", exclude={"figure"})
