"""Version-scoped sampling and concurrent-chart isolation using real DuckDB.

Value-hash samples need not be uniform or match a different DuckDB release.
These checks compare values, including duplicate multiplicity, rather than
physical row identities or a hard-coded sample from one engine version.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Lock, get_ident
from typing import Any

import plotly.io as pio
import pytest

from agentviz import ChartRequest, Visualizer, engine
from agentviz.models import QueryResult
from agentviz.query import query_chart
from agentviz.source import DataSource

_ROWS = 4_096
_LIMIT = 73
_COLUMNS = ("position", "value", "category", "series")


def _sample_rows(count: int = _ROWS, offset: int = 0) -> Iterator[tuple[Any, ...]]:
    """Stream a small dataset with repeated tuples and independent null axes."""
    for index in range(count):
        bucket = index % 193
        yield (
            None if index % 37 == 0 else offset + bucket,
            None if index % 41 == 0 else offset + bucket * bucket - 100,
            None if index % 43 == 0 else f"category-{bucket % 4}",
            None if bucket % 4 == 0 else f"series-{bucket % 3}",
        )


def _write_csv(path: Path, count: int = _ROWS, offset: int = 0) -> Path:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(_COLUMNS)
        writer.writerows(_sample_rows(count, offset))
    return path


def _eligible_values(
    request: ChartRequest, count: int = _ROWS, offset: int = 0
) -> Counter[tuple[Any, ...]]:
    columns = [column for column in (request.x, request.y, request.color) if column]
    required = [column for column in (request.x, request.y) if column]
    result: Counter[tuple[Any, ...]] = Counter()
    for values in _sample_rows(count, offset):
        row = dict(zip(_COLUMNS, values, strict=True))
        if all(row[column] is not None for column in required):
            result[tuple(row[column] for column in columns)] += 1
    return result


def _value_tuples(result: QueryResult, request: ChartRequest) -> list[tuple[Any, ...]]:
    aliases = [alias for alias, column in (("x", request.x), ("y", request.y), ("color", request.color)) if column]
    return [tuple(row[alias] for alias in aliases) for row in result.rows]


@pytest.fixture
def duplicate_null_csv(tmp_path: Path) -> Path:
    return _write_csv(tmp_path / "duplicate-null-points.csv")


@pytest.mark.parametrize(
    "chart_request",
    [
        pytest.param(
            ChartRequest(chart_type="scatter", x="position", y="value", color="series", max_points=_LIMIT),
            id="scatter-with-color",
        ),
        pytest.param(
            ChartRequest(chart_type="box", x="category", y="value", color="series", max_points=_LIMIT),
            id="grouped-box-with-color",
        ),
        pytest.param(
            ChartRequest(chart_type="box", y="value", max_points=_LIMIT),
            id="box-without-x",
        ),
    ],
)
def test_duplicate_null_samples_repeat_on_same_and_fresh_connections_with_two_threads(
    duplicate_null_csv: Path, chart_request: ChartRequest
) -> None:
    expected_values = _eligible_values(chart_request)
    eligible_count = expected_values.total()
    assert eligible_count > _LIMIT
    assert eligible_count < _ROWS
    assert max(expected_values.values()) > 1

    with DataSource(duplicate_null_csv, threads=2) as source:
        assert source.scalar("SELECT current_setting('threads')") == 2
        first = query_chart(source, chart_request)
        first_values = _value_tuples(first, chart_request)
        for _ in range(4):
            repeated = query_chart(source, chart_request)
            assert _value_tuples(repeated, chart_request) == first_values
            assert repeated.model_dump() == first.model_dump()

    # Each worker owns a real connection; the barrier forces overlapping calls.
    barrier = Barrier(2)

    def query_fresh_source() -> QueryResult:
        with DataSource(duplicate_null_csv, threads=2) as source:
            assert source.scalar("SELECT current_setting('threads')") == 2
            barrier.wait(timeout=30)
            return query_chart(source, chart_request)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(query_fresh_source) for _ in range(4)]
        fresh_results = [future.result(timeout=60) for future in futures]

    assert first.plotted_rows == len(first_values) == _LIMIT
    assert (first.source_rows, first.filtered_rows) == (_ROWS, _ROWS)
    assert Counter(first_values) <= expected_values
    assert "sampl" in first.strategy.lower()
    warnings = " ".join(first.warnings).lower()
    assert "not a uniform random sample" in warnings
    assert "duckdb version" in warnings
    assert "null" in warnings
    for result in fresh_results:
        assert _value_tuples(result, chart_request) == first_values
        assert result.model_dump() == first.model_dump()


def test_concurrent_visualizer_charts_keep_connections_datasets_and_artifacts_separate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "artifacts"
    visualizer = Visualizer(output_dir=output, allowed_roots=[tmp_path], threads=2)
    datasets = [("first", _ROWS, 0), ("second", 3_171, 1_000_000)]
    for dataset_id, count, offset in datasets:
        visualizer.register(_write_csv(tmp_path / f"{dataset_id}.csv", count, offset), dataset_id)
    request = ChartRequest(chart_type="scatter", x="position", y="value", max_points=_LIMIT)

    barrier = Barrier(2)
    observation_lock = Lock()
    observations: list[tuple[DataSource, object, int, int]] = []
    original_query = engine.query_chart

    def observed_real_query(source: DataSource, planned: ChartRequest) -> QueryResult:
        # Keep references alive so Python cannot recycle connection identities.
        connection = source._require_connection()
        thread_count = source.scalar("SELECT current_setting('threads')")
        with observation_lock:
            observations.append((source, connection, get_ident(), thread_count))
        barrier.wait(timeout=30)
        return original_query(source, planned)

    monkeypatch.setattr(engine, "query_chart", observed_real_query)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(visualizer.chart, dataset_id, request) for dataset_id, _, _ in datasets]
        results = [future.result(timeout=60) for future in futures]

    assert len(observations) == 2
    assert observations[0][0] is not observations[1][0]
    assert observations[0][1] is not observations[1][1]
    assert observations[0][2] != observations[1][2]
    assert all(observation[3] == 2 for observation in observations)
    for source, _, _, _ in observations:
        with pytest.raises(RuntimeError, match="closed"):
            source.scalar("SELECT 1")

    assert len({result.chart_id for result in results}) == 2
    assert len({result.html_path for result in results}) == 2
    assert len({result.json_path for result in results}) == 2
    assert {path.name for path in output.iterdir()} == {
        f"{result.chart_id}.{extension}"
        for result in results
        for extension in ("html", "json")
    }
    for (dataset_id, count, offset), result in zip(datasets, results, strict=True):
        assert re.fullmatch(r"[0-9a-f]{32}", result.chart_id)
        assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (count, count, _LIMIT)
        assert visualizer.profile(dataset_id).row_count == count
        assert result.chart_type == "scatter"
        assert "sampl" in result.strategy.lower()
        figure_points = Counter(
            (x, y)
            for trace in result.figure["data"]
            for x, y in zip(trace["x"], trace["y"], strict=True)
        )
        assert figure_points.total() == _LIMIT
        assert figure_points <= _eligible_values(request, count, offset)

        html_path, json_path = Path(result.html_path), Path(result.json_path)
        assert html_path.is_absolute() and json_path.is_absolute()
        assert html_path.parent == json_path.parent == output.resolve()
        assert html_path.stem == json_path.stem == result.chart_id
        json_text = json_path.read_text(encoding="utf-8")
        assert json.loads(json_text) == result.figure
        assert len(pio.from_json(json_text).data) == len(result.figure["data"])
        html = html_path.read_text(encoding="utf-8")
        assert f"agentviz-{result.chart_id}" in html
        assert "plotly.js" in html.lower()
        assert not re.search(r"<script\b[^>]*\bsrc=", html, re.IGNORECASE)
        assert f"Source rows: {count:,}" in html
        assert f"Plotted rows: {_LIMIT}" in html
        assert result.strategy in html
