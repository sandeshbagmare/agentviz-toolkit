"""Bounded dataset metadata and JSON-safe previews from a DuckDB source."""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal

from agentviz.models import ColumnProfile, DatasetProfile
from agentviz.source import DataSource, quote_identifier

_ColumnKind = Literal["numeric", "temporal", "categorical", "boolean", "other"]
_NUMERIC_TYPES = {
    "TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT",
    "UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT", "UHUGEINT",
    "FLOAT", "DOUBLE", "REAL", "DECIMAL", "NUMERIC", "BIGNUM",
}
_TEMPORAL_TYPES = {
    "DATE", "TIME", "TIME_NS", "TIME WITH TIME ZONE", "TIMETZ", "TIMESTAMP",
    "TIMESTAMP_S", "TIMESTAMP_MS", "TIMESTAMP_NS", "TIMESTAMP WITH TIME ZONE",
    "TIMESTAMPTZ", "DATETIME",
}
_CATEGORICAL_TYPES = {"VARCHAR", "CHAR", "BPCHAR", "TEXT", "STRING", "ENUM", "UUID", "BIT"}


def _column_kind(dtype: str) -> _ColumnKind:
    """Classify scalar types without mistaking numeric arrays for numbers."""
    normalized = dtype.strip().upper()
    if normalized.endswith("]"):
        return "other"
    base = normalized.split("(", 1)[0].strip()
    if base in _NUMERIC_TYPES:
        return "numeric"
    if base in _TEMPORAL_TYPES:
        return "temporal"
    if base in _CATEGORICAL_TYPES:
        return "categorical"
    if base in {"BOOLEAN", "BOOL", "LOGICAL"}:
        return "boolean"
    return "other"


def _bounded_text(value: str, notices: set[str]) -> str:
    if len(value) > 200:
        notices.add("truncated")
        return value[:200]
    return value


def _json_safe(value: Any, notices: set[str]) -> Any:
    """Keep decimal precision, ISO dates, and recursively safe nested values."""
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        notices.add("nonfinite")
        return None
    if isinstance(value, Decimal):
        if value.is_finite():
            return _bounded_text(str(value), notices)
        notices.add("nonfinite")
        return None
    if isinstance(value, str):
        return _bounded_text(value, notices)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item, notices) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item, notices) for item in value]
    if isinstance(value, bytes):
        if len(value) > 100:
            notices.add("truncated")
        return value[:100].hex()
    return _bounded_text(str(value), notices)


def profile_source(source: DataSource, dataset_id: str = "dataset") -> DatasetProfile:
    """Return exact row/null counts, estimated distinct counts, and a small preview.

    All statistics share one aggregate scan. Distinct estimates exclude SQL NULL
    and are bounded by the number of non-null rows. Preview dates/times use ISO
    strings, decimals retain precision as strings, binary values use hex, and
    non-finite numbers become JSON null. String values are limited to 200 chars.
    """
    schema = source.schema()
    if len(schema) > 200:
        raise ValueError(f"Dataset has {len(schema)} columns; profiling supports at most 200 columns.")

    expressions = ['COUNT(*) AS "__row_count"']
    for index, (name, _dtype) in enumerate(schema):
        column = quote_identifier(name)
        expressions.extend(
            [
                f'COUNT(*) - COUNT({column}) AS "__null_{index}"',
                f'APPROX_COUNT_DISTINCT({column}) AS "__distinct_{index}"',
            ]
        )
    statistics = source.fetch(f"SELECT {', '.join(expressions)} FROM data")[0]
    row_count = int(statistics["__row_count"])
    columns = []
    for index, (name, dtype) in enumerate(schema):
        null_count = int(statistics[f"__null_{index}"])
        columns.append(
            ColumnProfile(
                name=name,
                dtype=dtype,
                kind=_column_kind(dtype),
                null_count=null_count,
                distinct_count=min(
                    int(statistics[f"__distinct_{index}"]), row_count - null_count
                ),
            )
        )

    notices: set[str] = set()
    preview = [
        {name: _json_safe(value, notices) for name, value in row.items()}
        for row in source.fetch("SELECT * FROM data LIMIT 5")
    ]
    warnings = [
        "Distinct counts are approximate (DuckDB HyperLogLog) and exclude SQL NULL values."
    ]
    if "truncated" in notices:
        warnings.append("Preview string values longer than 200 characters were truncated.")
    if "nonfinite" in notices:
        warnings.append("Non-finite numbers in the preview were replaced with JSON null.")

    return DatasetProfile(
        dataset_id=dataset_id,
        row_count=row_count,
        columns=columns,
        preview=preview,
        warnings=warnings,
    )
