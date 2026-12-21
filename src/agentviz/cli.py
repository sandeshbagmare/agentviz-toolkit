"""Command-line entry points for local data inspection and chart artifacts."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def _port(value: str) -> int:
    number = _positive_int(value)
    if number > 65535:
        raise argparse.ArgumentTypeError("must be between 1 and 65535")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentviz", description="Create bounded, interactive charts from local tabular files."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    profile = commands.add_parser("profile", help="Print dataset metadata as JSON")
    profile.add_argument("path", metavar="PATH", help="Local CSV, TSV, Parquet, JSON, JSONL, NDJSON, or XLSX")
    profile.add_argument("--dataset-id", default="dataset", help="Identifier included in metadata")

    chart = commands.add_parser("chart", help="Write offline HTML and Plotly JSON artifacts")
    chart.add_argument("path", metavar="PATH", help="Local tabular dataset")
    chart.add_argument("--type", dest="chart_type", default="auto", choices=(
        "auto", "bar", "line", "scatter", "histogram", "heatmap", "box", "pie",
    ))
    chart.add_argument("--x", help="X-axis column")
    chart.add_argument("--y", help="Y-axis column")
    chart.add_argument("--color", help="Series/grouping column")
    chart.add_argument("--aggregation", default="mean", choices=(
        "count", "sum", "mean", "min", "max", "median",
    ))
    chart.add_argument("--title", help="Chart title (at most 200 characters)")
    chart.add_argument("--max-points", type=int, default=2000, help="Maximum plotted rows (20–50000)")
    chart.add_argument("--top-k", type=int, default=20, help="Maximum aggregate groups (1–200)")
    chart.add_argument("--bins", type=int, default=40, help="Histogram bins (2–200)")
    chart.add_argument("--output", default="artifacts", metavar="DIRECTORY", help="Artifact directory")

    for command in (profile, chart):
        command.add_argument("--memory-limit", default="512MB", help="DuckDB memory limit, for example 512MB")
        command.add_argument("--threads", type=_positive_int, default=2, help="DuckDB worker threads")

    serve = commands.add_parser("serve", help="Start the local browser workbench (requires web extra)")
    serve.add_argument("--host", default="127.0.0.1", help="Bind address (default: loopback only)")
    serve.add_argument("--port", type=_port, default=8000)
    serve.add_argument("--data-dir", default=".agentviz-data", metavar="DIRECTORY")
    serve.add_argument("--max-upload-mb", type=_positive_int, default=1024)

    benchmark = commands.add_parser("benchmark", help="Run the deterministic local data benchmark")
    benchmark.add_argument("--rows", type=_positive_int, default=10_000_000)
    benchmark.add_argument("--output", default="benchmarks/results.json", metavar="FILE")
    return parser


def _print_json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=True, allow_nan=False, indent=2))


def _run(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.command == "profile":
        from agentviz.profile import profile_source
        from agentviz.source import DataSource

        with DataSource(args.path, memory_limit=args.memory_limit, threads=args.threads) as source:
            profile = profile_source(source, dataset_id=args.dataset_id)
        _print_json(profile.model_dump(mode="json"))
        return 0

    if args.command == "chart":
        from pydantic import ValidationError

        from agentviz.engine import Visualizer
        from agentviz.models import ChartRequest

        try:
            request = ChartRequest(
                chart_type=args.chart_type, x=args.x, y=args.y, color=args.color,
                aggregation=args.aggregation, title=args.title, max_points=args.max_points,
                top_k=args.top_k, bins=args.bins,
            )
        except ValidationError as error:
            issues = "; ".join(
                f"{'.'.join(str(part) for part in issue['loc'])}: {issue['msg']}"
                for issue in error.errors(include_url=False, include_input=False)
            )
            parser.error(issues)
        visualizer = Visualizer(
            output_dir=args.output, memory_limit=args.memory_limit, threads=args.threads
        )
        profile = visualizer.register(args.path)
        _print_json(visualizer.chart(profile.dataset_id, request).tool_payload())
        return 0

    if args.command == "serve":
        try:
            import uvicorn

            from agentviz.server import create_app
        except ImportError:
            print(
                'agentviz: error: The browser workbench requires the web extra. '
                'Install it with: python -m pip install "agentviz-toolkit[web]"',
                file=sys.stderr,
            )
            return 1
        app = create_app(data_dir=args.data_dir, max_upload_mb=args.max_upload_mb)
        uvicorn.run(app, host=args.host, port=args.port)
        return 0

    from agentviz.benchmark import run_benchmark

    _print_json(run_benchmark(rows=args.rows, output=args.output))
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run a command, returning 0 on success, 2 for usage, or 1 for runtime errors.

    Successful profile/chart/benchmark commands write one JSON value to stdout.
    Runtime exceptions are deliberately not printed: their text can contain local
    paths, raw dataset values, or connection details.
    """
    parser = _parser()
    try:
        args = parser.parse_args(argv)
        return _run(args, parser)
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 1
    except KeyboardInterrupt:
        print("agentviz: error: Command interrupted.", file=sys.stderr)
        return 130
    except Exception:
        messages = {
            "profile": "Could not profile the dataset. Check that the input is a supported, readable local file.",
            "chart": "Could not create the chart. Check the local file, column names, chart options, and output directory.",
            "serve": "Could not start the workbench. Check the host, port, and data directory.",
            "benchmark": "Could not run the benchmark. Check available disk space and the output file location.",
        }
        print(f"agentviz: error: {messages[args.command]}", file=sys.stderr)
        return 1
