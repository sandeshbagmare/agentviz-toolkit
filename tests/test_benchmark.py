"""Reproducible benchmark behavior against real DuckDB and chart artifacts."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest


def test_generator_is_repeatable_and_emits_expected_rows(tmp_path: Path) -> None:
    from agentviz.benchmark import _generate_csv

    first = tmp_path / "first's.csv"
    second = tmp_path / "second.csv"
    _generate_csv(first, 5)
    _generate_csv(second, 5)

    assert first.read_bytes() == second.read_bytes()
    with first.open(newline="", encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    assert len(records) == 5
    assert records[0] == {
        "id": "0",
        "category": "category_000",
        "day": "2020-01-01",
        "value": "0.0",
        "score": "0.0",
    }
    assert records[1] == {
        "id": "1",
        "category": "category_001",
        "day": "2020-01-02",
        "value": "0.01",
        "score": "1.04729",
    }


@pytest.mark.parametrize("rows", [0, -1, True, 1.5, "20", None])
def test_invalid_rows_fail_before_writing_output(rows: object, tmp_path: Path) -> None:
    from agentviz.benchmark import run_benchmark

    output = tmp_path / "uncreated" / "results.json"
    with pytest.raises(ValueError, match="positive integer"):
        run_benchmark(rows=rows, output=output)  # type: ignore[arg-type]
    assert not output.parent.exists()


def test_small_run_records_real_counts_timings_and_artifact_sizes(tmp_path: Path) -> None:
    from agentviz.benchmark import run_benchmark

    output = tmp_path / "nested" / "results.json"
    report = run_benchmark(rows=2500, output=output)

    assert json.loads(output.read_text(encoding="utf-8")) == report
    assert report["dataset"]["requested_rows"] == 2500
    assert report["dataset"]["source_rows"] == 2500
    assert report["dataset"]["bytes"] > 0
    assert report["dataset"]["retained"] is False
    assert report["dataset"]["generator"] == "duckdb-range-v2"
    assert all(value >= 0 for value in report["timings_seconds"].values())
    assert report["timings_seconds"]["generate"] > 0
    assert report["timings_seconds"]["register_profile"] > 0
    assert report["versions"]["duckdb"]
    assert report["versions"]["plotly"]
    assert report["machine"]["system"]
    assert report["resources"]["memory_method"]
    assert "lifetime" in report["resources"]["memory_scope"]
    peak = report["resources"]["peak_process_bytes"]
    assert peak is None or peak > 0
    assert report["cache"]["state"] == "uncontrolled"
    assert "cold" in report["cache"]["caveat"].lower()
    assert report["browser_measured"] is False

    charts = {chart["name"]: chart for chart in report["charts"]}
    assert charts["bar_mean"]["plotted_rows"] == 20
    assert charts["scatter_sample"]["plotted_rows"] == 2000
    for chart in charts.values():
        assert chart["source_rows"] == chart["filtered_rows"] == 2500
        assert chart["plotted_rows"] <= chart["request"]["max_points"]
        assert chart["wall_seconds"] > 0
        assert chart["strategy"]
        assert chart["tool_payload_bytes"] > 0
        assert "figure" not in chart
        for kind in ("html", "json"):
            artifact = chart["artifacts"][kind]
            assert not Path(artifact["path"]).is_absolute()
            path = output.parent / artifact["path"]
            assert path.stat().st_size == artifact["bytes"] > 0
        figure = json.loads((output.parent / chart["artifacts"]["json"]["path"]).read_text())
        assert figure["data"]
    assert not list(tmp_path.rglob("*.csv"))
    assert str(tmp_path) not in output.read_text(encoding="utf-8")


def test_module_cli_writes_report_and_returns_readable_failure(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from agentviz.benchmark import main

    output = tmp_path / "cli.json"
    assert main(["--rows", "12", "--output", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["dataset"]["source_rows"] == 12
    assert output.is_file()
    assert main(["--rows", "0", "--output", str(output)]) == 1
    assert "positive integer" in capsys.readouterr().err


def test_scatter_sample_retains_distinct_positions_beyond_old_generator_period(
    tmp_path: Path,
) -> None:
    from agentviz.benchmark import run_benchmark

    output = tmp_path / "larger.json"
    report = run_benchmark(rows=25_000, output=output)
    scatter = next(chart for chart in report["charts"] if chart["name"] == "scatter_sample")
    figure = json.loads((output.parent / scatter["artifacts"]["json"]["path"]).read_text())
    positions = {
        (x, y) for trace in figure["data"] for x, y in zip(trace["x"], trace["y"], strict=True)
    }

    assert scatter["source_rows"] == 25_000
    assert len(positions) == scatter["plotted_rows"] == 2000
    assert scatter["distinct_xy_pairs"] == 2000
