"""Smoke-test the shipped examples against the real local chart pipeline."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_example(name: str, cwd: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """Run elsewhere with API-key and token environment variables removed."""
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().endswith(("_API_KEY", "_TOKEN"))
    }
    environment["PYTHONPATH"] = str(ROOT / "src")
    environment["LANGSMITH_TRACING"] = "false"
    environment["LANGCHAIN_TRACING_V2"] = "false"
    return subprocess.run(
        [sys.executable, str(ROOT / "examples" / name), *arguments],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )


def assert_sales_chart(payload: dict[str, Any], output_dir: Path) -> None:
    """The six synthetic rows sum to 40 North units and 28 South units."""
    assert payload["chart_type"] == "bar"
    assert payload["source_rows"] == payload["filtered_rows"] == 6
    assert payload["plotted_rows"] == 2
    assert payload["strategy"]
    assert "figure" not in payload
    html_path = Path(payload["html_path"])
    json_path = Path(payload["json_path"])
    assert html_path.parent == json_path.parent == output_dir.resolve()
    assert html_path.is_file()
    figure = json.loads(json_path.read_text(encoding="utf-8"))
    trace = figure["data"][0]
    assert dict(zip(trace["x"], trace["y"], strict=True)) == {"North": 40, "South": 28}


def test_quickstart_creates_real_chart_without_provider_keys(tmp_path: Path) -> None:
    output_dir = tmp_path / "quickstart output"
    result = run_example("quickstart.py", tmp_path, "--output", str(output_dir))

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["dataset_id"] == "synthetic-sales"
    assert_sales_chart(payload, output_dir)


def test_compiled_langgraph_runs_real_tools_without_provider_keys(tmp_path: Path) -> None:
    pytest.importorskip("langchain_core")
    pytest.importorskip("langgraph")
    output_dir = tmp_path / "graph output"
    result = run_example("langgraph_tool.py", tmp_path, "--output", str(output_dir))

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    results = payload["tool_results"]
    assert payload["dataset_id"] == "synthetic-sales"
    assert results["list_datasets"][0]["dataset_id"] == payload["dataset_id"]
    assert results["inspect_dataset"]["dataset_id"] == payload["dataset_id"]
    assert results["inspect_dataset"]["row_count"] == 6
    assert {column["name"] for column in results["inspect_dataset"]["columns"]} == {
        "date", "region", "units"
    }
    assert "preview" not in results["inspect_dataset"]
    assert_sales_chart(results["visualize_dataset"], output_dir)


def test_optional_provider_example_is_inert_without_credentials(tmp_path: Path) -> None:
    result = run_example("provider_agent.py", tmp_path)

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip()
    assert list(tmp_path.iterdir()) == []
