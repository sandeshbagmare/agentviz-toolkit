"""Reproducible, bounded-chart benchmark using a streamed synthetic CSV."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import duckdb

from agentviz.engine import Visualizer
from agentviz.models import ChartRequest

_MEMORY_LIMIT = "512MB"
_THREADS = 2
_MAX_POINTS = 2000
_SELECT_SQL = """SELECT
    i AS id,
    'category_' || lpad(CAST(i % 100 AS VARCHAR), 3, '0') AS category,
    DATE '2020-01-01' + CAST(i % 365 AS INTEGER) AS day,
    CAST(i % 10000 AS DOUBLE) / 100.0 AS value,
    CAST((i * 104729) % 10000019 AS DOUBLE) / 100000.0 AS score
FROM range({rows}) AS source(i)"""


def _generate_csv(path: Path, rows: int) -> None:
    """Stream fixed formulas through DuckDB; never materialize source rows in Python."""
    escaped_path = str(path).replace("'", "''")
    connection = duckdb.connect(config={"memory_limit": _MEMORY_LIMIT, "threads": 1})
    try:
        connection.execute(
            f"COPY ({_SELECT_SQL.format(rows=rows)}) TO '{escaped_path}' "
            "(FORMAT CSV, HEADER true, DELIMITER ',')"
        )
    finally:
        connection.close()


def _peak_process_memory() -> dict[str, Any]:
    """Read native process-lifetime high-water memory, with explicit units and scope."""
    scope = "process lifetime, including imports, generation, and any prior work"
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class ProcessMemoryCounters(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    *[
                        (name, ctypes.c_size_t)
                        for name in (
                            "PeakWorkingSetSize",
                            "WorkingSetSize",
                            "QuotaPeakPagedPoolUsage",
                            "QuotaPagedPoolUsage",
                            "QuotaPeakNonPagedPoolUsage",
                            "QuotaNonPagedPoolUsage",
                            "PagefileUsage",
                            "PeakPagefileUsage",
                        )
                    ],
                ]

            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            read_memory = psapi.GetProcessMemoryInfo
            read_memory.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(ProcessMemoryCounters),
                wintypes.DWORD,
            ]
            read_memory.restype = wintypes.BOOL
            counters = ProcessMemoryCounters()
            counters.cb = ctypes.sizeof(counters)
            if not read_memory(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
                raise OSError("GetProcessMemoryInfo failed")
            peak = int(counters.PeakWorkingSetSize)
            method = "Windows GetProcessMemoryInfo.PeakWorkingSetSize (bytes)"
        elif sys.platform.startswith("linux") or sys.platform == "darwin":
            import resource

            raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            factor = 1 if sys.platform == "darwin" else 1024
            peak = int(raw * factor)
            unit = "bytes" if factor == 1 else "KiB, multiplied by 1024"
            method = f"resource.getrusage(RUSAGE_SELF).ru_maxrss ({unit})"
        else:
            return {
                "peak_process_bytes": None,
                "memory_method": "unavailable",
                "memory_scope": scope,
                "memory_note": "Unsupported platform for native peak memory",
            }
        return {
            "peak_process_bytes": peak,
            "memory_method": method,
            "memory_scope": scope,
            "memory_note": "Not a per-stage peak or a process-tree metric",
        }
    except (OSError, AttributeError, ImportError) as exc:
        return {
            "peak_process_bytes": None,
            "memory_method": "unavailable",
            "memory_scope": scope,
            "memory_note": f"Native memory reading failed: {type(exc).__name__}",
        }


def run_benchmark(
    rows: int = 10_000_000,
    output: str | Path = "benchmarks/results.json",
) -> dict[str, Any]:
    """Generate, profile, and chart a CSV; write and return measured, sanitized metadata.

    The temporary dataset is always removed. Artifact paths in the report are
    relative to its parent. OS caches are uncontrolled; browser work is not timed.
    """
    if isinstance(rows, bool) or not isinstance(rows, int) or rows <= 0:
        raise ValueError("rows must be a positive integer")

    output_path = Path(output).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(UTC).isoformat()
    overall_start = time.perf_counter()
    cpu_start = time.process_time()
    charts: list[dict[str, Any]] = []
    with TemporaryDirectory(prefix="agentviz-benchmark-") as directory:
        source_path = Path(directory) / "synthetic.csv"
        start = time.perf_counter()
        _generate_csv(source_path, rows)
        generation_seconds = time.perf_counter() - start
        source_bytes = source_path.stat().st_size

        start = time.perf_counter()
        digest = hashlib.sha256()
        with source_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        hash_seconds = time.perf_counter() - start

        visualizer = Visualizer(
            output_dir=output_path.parent / "artifacts",
            allowed_roots=[directory],
            memory_limit=_MEMORY_LIMIT,
            threads=_THREADS,
        )
        start = time.perf_counter()
        profile = visualizer.register(source_path, dataset_id="benchmark")
        profile_seconds = time.perf_counter() - start
        if profile.row_count != rows:
            raise RuntimeError("Benchmark profile row count differs from generated row count")

        requests = [
            (
                "bar_mean",
                ChartRequest(
                    chart_type="bar",
                    x="category",
                    y="value",
                    aggregation="mean",
                    top_k=20,
                    max_points=_MAX_POINTS,
                ),
            ),
            (
                "scatter_sample",
                ChartRequest(
                    chart_type="scatter",
                    x="value",
                    y="score",
                    max_points=_MAX_POINTS,
                ),
            ),
        ]
        for name, request in requests:
            start = time.perf_counter()
            result = visualizer.chart(profile.dataset_id, request)
            chart_seconds = time.perf_counter() - start
            if result.source_rows != rows or result.filtered_rows != rows:
                raise RuntimeError("Benchmark chart source/filtered counts differ from input")
            if not 0 < result.plotted_rows <= request.max_points:
                raise RuntimeError("Benchmark chart violates its plotted-row bound")
            distinct_xy_pairs = len(
                {
                    (x, y)
                    for trace in result.figure["data"]
                    for x, y in zip(trace["x"], trace["y"], strict=True)
                }
            )
            artifacts = {}
            for kind, value in (("html", result.html_path), ("json", result.json_path)):
                path = Path(value).resolve()
                artifacts[kind] = {
                    "path": path.relative_to(output_path.parent).as_posix(),
                    "bytes": path.stat().st_size,
                }
            charts.append(
                {
                    "name": name,
                    "request": request.model_dump(mode="json"),
                    "wall_seconds": chart_seconds,
                    "source_rows": result.source_rows,
                    "filtered_rows": result.filtered_rows,
                    "plotted_rows": result.plotted_rows,
                    "distinct_xy_pairs": distinct_xy_pairs,
                    "strategy": result.strategy,
                    "warnings": result.warnings,
                    "artifacts": artifacts,
                    "tool_payload_bytes": len(
                        json.dumps(
                            result.tool_payload(),
                            ensure_ascii=False,
                            allow_nan=False,
                            separators=(",", ":"),
                        ).encode("utf-8")
                    ),
                }
            )

    versions = {"python": platform.python_version()}
    for package in ("agentviz-toolkit", "duckdb", "plotly", "pydantic"):
        try:
            versions[package] = version(package)
        except PackageNotFoundError:
            versions[package] = "unknown (source checkout)"
    resources = _peak_process_memory()
    resources["process_cpu_seconds"] = time.process_time() - cpu_start
    clock = time.get_clock_info("perf_counter")
    report: dict[str, Any] = {
        "benchmark_version": 1,
        "started_at_utc": started_at,
        "dataset": {
            "requested_rows": rows,
            "source_rows": profile.row_count,
            "format": "csv",
            "bytes": source_bytes,
            "sha256": digest.hexdigest(),
            "generator": "duckdb-range-v2",
            "generator_sql": _SELECT_SQL.format(rows=rows),
            "generation_threads": 1,
            "retained": False,
            "columns": [column.model_dump(mode="json") for column in profile.columns],
        },
        "settings": {"memory_limit": _MEMORY_LIMIT, "threads": _THREADS, "max_points": _MAX_POINTS},
        "timings_seconds": {
            "generate": generation_seconds,
            "hash_input": hash_seconds,
            "register_profile": profile_seconds,
            "charts_total": sum(chart["wall_seconds"] for chart in charts),
            "total": time.perf_counter() - overall_start,
        },
        "timing_method": {
            "clock": "time.perf_counter",
            "implementation": clock.implementation,
            "resolution_seconds": clock.resolution,
            "chart_scope": "public Visualizer.chart including query, figure, and artifact writes",
            "excluded": "interpreter/package imports, final report write, durable fsync, browser",
            "samples_per_chart": 1,
            "warmup_calls": 0,
        },
        "cache": {
            "state": "uncontrolled",
            "caveat": "Not OS-cache-cold: generation, hashing, and profiling precede charts; "
            "filesystem caches are not cleared. Each chart uses the production API.",
        },
        "versions": versions,
        "machine": {
            "system": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "processor": platform.processor() or None,
            "logical_cpu_count": os.cpu_count(),
        },
        "resources": resources,
        "browser_measured": False,
        "charts": charts,
        "profile_warnings": profile.warnings,
    }
    output_path.write_text(
        json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


def main(argv: list[str] | None = None) -> int:
    """Standalone entry point, also usable without the main package CLI."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=10_000_000)
    parser.add_argument("--output", default="benchmarks/results.json")
    args = parser.parse_args(argv)
    try:
        report = run_benchmark(rows=args.rows, output=args.output)
    except (ValueError, OSError, RuntimeError, duckdb.Error) as exc:
        print(f"Benchmark failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
