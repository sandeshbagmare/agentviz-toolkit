"""Registered-dataset orchestration and self-contained local chart artifacts."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from html import escape
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

import plotly.io as pio

from agentviz.models import ChartRequest, ChartResult, DatasetProfile, QueryResult
from agentviz.planner import plan_chart
from agentviz.profile import profile_source
from agentviz.query import query_chart
from agentviz.renderer import render_chart
from agentviz.source import DataSource


@dataclass(frozen=True)
class _Dataset:
    path: Path
    profile: DatasetProfile


class Visualizer:
    """Turn explicitly registered local datasets into bounded Plotly charts.

    Dataset IDs are lookup keys, never paths. Profiles are cached at registration;
    each chart opens and closes its own source so connections are never shared
    between calling threads. Re-register a changed file under a new dataset ID to
    refresh its cached profile.
    """

    def __init__(
        self,
        output_dir: str | Path = "artifacts",
        allowed_roots: list[str | Path] | None = None,
        memory_limit: str = "512MB",
        threads: int = 2,
    ) -> None:
        self.output_dir = _resolve_local_path(output_dir)
        self._allowed_roots = (
            None
            if allowed_roots is None
            else tuple(_resolve_local_path(root) for root in allowed_roots)
        )
        self._memory_limit = memory_limit
        self._threads = threads
        self._registry: dict[str, _Dataset] = {}
        self._registry_lock = Lock()

    def register(self, path: str | Path, dataset_id: str | None = None) -> DatasetProfile:
        """Profile a local source, then register it under an opaque dataset ID.

        ``None`` roots permits any local source; an empty roots list permits none.
        File type, existence, and parsing validation belong to :class:`DataSource`.
        Failed registration never leaves a partially registered dataset.
        """
        identifier = uuid4().hex if dataset_id is None else dataset_id
        if not isinstance(identifier, str) or not identifier.strip():
            raise ValueError("Dataset ID must be a nonempty string.")
        with self._registry_lock:
            if identifier in self._registry:
                raise ValueError("Dataset ID is already registered.")

        resolved = self._resolve_source(path)
        with DataSource(resolved, memory_limit=self._memory_limit, threads=self._threads) as source:
            profile = profile_source(source, dataset_id=identifier)

        with self._registry_lock:
            if identifier in self._registry:
                raise ValueError("Dataset ID is already registered.")
            self._registry[identifier] = _Dataset(resolved, profile.model_copy(deep=True))
        return profile.model_copy(deep=True)

    def profile(self, dataset_id: str) -> DatasetProfile:
        """Return a detached copy of a registered dataset's cached profile."""
        return self._dataset(dataset_id).profile.model_copy(deep=True)

    def datasets(self) -> list[DatasetProfile]:
        """Return cached profiles in registration order without opening sources."""
        with self._registry_lock:
            return [entry.profile.model_copy(deep=True) for entry in self._registry.values()]

    def chart(
        self,
        dataset_id: str,
        request: ChartRequest | dict[str, Any] | None = None,
    ) -> ChartResult:
        """Validate, plan, query, and render a registered dataset to local artifacts."""
        entry = self._dataset(dataset_id)
        validated = ChartRequest.model_validate(
            request.model_dump()
            if isinstance(request, ChartRequest)
            else ({} if request is None else request)
        )
        planned = plan_chart(entry.profile.model_copy(deep=True), validated)
        path = self._resolve_source(entry.path)
        with DataSource(path, memory_limit=self._memory_limit, threads=self._threads) as source:
            data = query_chart(source, planned)
        warnings = list(dict.fromkeys([*entry.profile.warnings, *data.warnings]))
        data = data.model_copy(update={"warnings": warnings}, deep=True)
        figure = render_chart(data, planned)

        chart_id = uuid4().hex
        figure_json = pio.to_json(figure, validate=True, pretty=False)
        figure_data = json.loads(figure_json)
        html = pio.to_html(
            figure,
            include_plotlyjs=True,
            full_html=True,
            auto_play=False,
            div_id=f"agentviz-{chart_id}",
            config={"responsive": True},
        )
        html = html.replace("<body>", f"<body>\n{_summary_html(data)}", 1)

        self.output_dir.mkdir(parents=True, exist_ok=True)
        html_path = self.output_dir / f"{chart_id}.html"
        json_path = self.output_dir / f"{chart_id}.json"
        try:
            json_path.write_text(figure_json, encoding="utf-8")
            html_path.write_text(html, encoding="utf-8")
        except OSError:
            html_path.unlink(missing_ok=True)
            json_path.unlink(missing_ok=True)
            raise

        return ChartResult(
            chart_id=chart_id,
            chart_type=planned.chart_type,
            figure=figure_data,
            html_path=str(html_path),
            json_path=str(json_path),
            source_rows=data.source_rows,
            filtered_rows=data.filtered_rows,
            plotted_rows=data.plotted_rows,
            strategy=data.strategy,
            warnings=warnings,
        )

    def _dataset(self, dataset_id: str) -> _Dataset:
        if not isinstance(dataset_id, str):
            raise ValueError("Dataset ID must be a string.")
        with self._registry_lock:
            try:
                return self._registry[dataset_id]
            except KeyError:
                raise KeyError("Unknown dataset ID; register the dataset first.") from None

    def _resolve_source(self, path: str | Path) -> Path:
        resolved = _resolve_local_path(path)
        if self._allowed_roots is not None and not any(
            resolved.is_relative_to(root) for root in self._allowed_roots
        ):
            raise PermissionError("Dataset is outside the allowed roots.")
        return resolved


def _resolve_local_path(path: str | Path) -> Path:
    # Reject remote syntax before resolve can contact a network filesystem.
    raw = str(path)
    if raw.startswith(("\\\\", "//")) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]+:", raw):
        raise ValueError("Paths must be local; URLs and UNC paths are not supported.")
    return Path(path).expanduser().resolve()


def _summary_html(data: QueryResult) -> str:
    """Keep aggregation/sample disclosure readable even without JavaScript."""
    warnings = ""
    if data.warnings:
        items = "".join(f"<li>{escape(warning)}</li>" for warning in data.warnings)
        warnings = f"<h2>Warnings</h2><ul>{items}</ul>"
    return (
        '<section aria-label="Chart data summary" style="font-family:system-ui,sans-serif;'
        'margin:1rem 2rem;line-height:1.5">'
        "<h1>AgentViz chart</h1>"
        f"<p><strong>Strategy:</strong> {escape(data.strategy)}</p>"
        f"<p>Source rows: {data.source_rows:,} &middot; "
        f"Filtered rows: {data.filtered_rows:,} &middot; "
        f"Plotted rows: {data.plotted_rows:,}</p>"
        f"{warnings}</section>\n"
    )
