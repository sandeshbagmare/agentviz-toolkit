"""Exercise the installed-interpreter CLI boundary with real local datasets."""

from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

_SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"


def _run_cli(cwd: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(
        filter(None, (str(_SOURCE_ROOT), environment.get("PYTHONPATH", "")))
    )
    return subprocess.run(
        [sys.executable, "-m", "agentviz", *arguments],
        cwd=cwd,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _success_json(process: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    assert process.returncode == 0, (process.stdout, process.stderr)
    assert process.stderr == ""
    payload = json.loads(process.stdout)
    assert isinstance(payload, dict)
    json.dumps(payload, allow_nan=False)
    return payload


def _assert_readable_error(process: subprocess.CompletedProcess[str]) -> None:
    assert process.returncode != 0
    assert process.stdout == ""
    assert "error" in process.stderr.lower()
    assert "Traceback" not in process.stderr


class _ScriptSources(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.sources: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self.sources.extend(value for key, value in attrs if key == "src" and value)


def _assert_artifacts(
    result: dict[str, Any], output: Path, *, source_rows: int, plotted_rows: int
) -> dict[str, Any]:
    assert "figure" not in result
    assert re.fullmatch(r"[0-9a-f]{32}", result["chart_id"])
    assert result["source_rows"] == result["filtered_rows"] == source_rows
    assert result["plotted_rows"] == plotted_rows
    assert isinstance(result["warnings"], list)
    assert result["strategy"]
    html_path, json_path = Path(result["html_path"]), Path(result["json_path"])
    assert html_path.is_absolute() and json_path.is_absolute()
    assert html_path.parent == json_path.parent == output.resolve()
    assert html_path.name == f'{result["chart_id"]}.html'
    assert json_path.name == f'{result["chart_id"]}.json'
    assert set(output.iterdir()) == {html_path, json_path}

    figure = json.loads(json_path.read_text(encoding="utf-8"))
    json.dumps(figure, allow_nan=False)
    assert figure["data"]
    assert figure["layout"]
    html = html_path.read_text(encoding="utf-8")
    scripts = _ScriptSources()
    scripts.feed(html)
    assert scripts.sources == [], "Offline HTML must embed its JavaScript dependencies"
    assert "plotly.js" in html.lower()
    assert "Plotly.newPlot" in html
    assert "</html>" in html.lower()
    assert result["strategy"] in html
    assert f"Source rows: {source_rows}" in html
    assert f"Filtered rows: {source_rows}" in html
    assert f"Plotted rows: {plotted_rows}" in html
    return figure


@pytest.fixture
def quoted_csv(tmp_path: Path) -> Path:
    folder = tmp_path / "input files ' données 東京"
    folder.mkdir()
    path = folder / "l'été ' sales 東京.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(['group "label"', "valeur €"])
        writer.writerows([("café", 2), ("café", 3), ("東京", 7), ("naïve", 11)])
    return path


@pytest.mark.parametrize("command", [None, "profile", "chart", "serve", "benchmark"])
def test_module_help_completes_without_services(tmp_path: Path, command: str | None) -> None:
    arguments = ["--help"] if command is None else [command, "--help"]
    process = _run_cli(tmp_path, *arguments)
    assert process.returncode == 0, process.stderr
    assert "usage:" in process.stdout.lower()
    assert process.stderr == ""
    if command is None:
        assert all(name in process.stdout for name in ("profile", "chart", "serve", "benchmark"))
    assert list(tmp_path.iterdir()) == []


def test_profile_subprocess_round_trips_quoted_unicode_paths(
    tmp_path: Path, quoted_csv: Path
) -> None:
    process = _run_cli(tmp_path, "profile", str(quoted_csv))
    profile = _success_json(process)
    assert profile["row_count"] == 4
    assert [column["name"] for column in profile["columns"]] == ['group "label"', "valeur €"]
    assert profile["preview"][0] == {'group "label"': "café", "valeur €": 2}
    assert len(profile["preview"]) <= 5
    assert str(quoted_csv) not in process.stdout
    assert set(profile) == {"dataset_id", "row_count", "columns", "preview", "warnings"}
    assert not (tmp_path / "artifacts").exists()


def test_chart_subprocess_writes_offline_artifacts_with_exact_top_k_aggregation(
    tmp_path: Path, quoted_csv: Path
) -> None:
    output = tmp_path / "output charts ' résumé 東京"
    process = _run_cli(
        tmp_path,
        "chart", str(quoted_csv.relative_to(tmp_path)),
        "--type", "bar", "--x", 'group "label"', "--y", "valeur €",
        "--aggregation", "sum", "--top-k", "2", "--max-points", "20",
        "--title", "Ventes à 東京", "--output", output.name,
    )
    result = _success_json(process)
    assert len(process.stdout) < 10_000
    assert result["chart_type"] == "bar"
    assert result["warnings"], "Truncation to top-k must be disclosed"
    figure = _assert_artifacts(result, output, source_rows=4, plotted_rows=2)
    trace = figure["data"][0]
    assert trace["type"] == "bar"
    assert dict(zip(trace["x"], trace["y"], strict=True)) == {"naïve": 11, "東京": 7}
    assert "Ventes à 東京" in figure["layout"]["title"]["text"]


def test_scatter_subprocess_bounds_the_actual_payload_and_discloses_sampling(tmp_path: Path) -> None:
    path = tmp_path / "points.csv"
    path.write_text("x,y\n" + "".join(f"{i},{i * 3}\n" for i in range(80)), encoding="utf-8")
    output = tmp_path / "sampled"
    process = _run_cli(
        tmp_path, "chart", path.name, "--type", "scatter", "--x", "x", "--y", "y",
        "--max-points", "20", "--output", output.name,
    )
    result = _success_json(process)
    assert 0 < result["plotted_rows"] <= 20
    assert "sampl" in (result["strategy"] + " ".join(result["warnings"])).lower()
    figure = _assert_artifacts(
        result, output, source_rows=80, plotted_rows=result["plotted_rows"]
    )
    points = [
        (x, y)
        for trace in figure["data"]
        for x, y in zip(trace["x"], trace["y"], strict=True)
    ]
    assert len(points) == result["plotted_rows"]
    assert all(x in range(80) and y == x * 3 for x, y in points)


@pytest.mark.parametrize("kind", ["missing", "directory", "unsupported", "malformed"])
def test_profile_subprocess_rejects_bad_local_sources(tmp_path: Path, kind: str) -> None:
    path = tmp_path / "private ' source.csv"
    if kind == "directory":
        path.mkdir()
    elif kind == "unsupported":
        path = path.with_suffix(".exe")
        path.write_text("value\n1\n", encoding="utf-8")
    elif kind == "malformed":
        path.write_text('category,value\n"unterminated\n', encoding="utf-8")
    process = _run_cli(tmp_path, "profile", str(path))
    _assert_readable_error(process)
    assert not (tmp_path / "artifacts").exists()


@pytest.mark.parametrize("options", [
    ("--type", "arbitrary-python"),
    ("--max-points", "19"),
    ("--max-points", "50001"),
    ("--aggregation", "exec"),
    ("--top-k", "0"),
    ("--bins", "201"),
    ("--x", "missing column"),
    ("--type", "scatter", "--x", 'group "label"', "--y", "valeur €"),
])
def test_chart_subprocess_rejects_invalid_specs_without_artifacts(
    tmp_path: Path, quoted_csv: Path, options: tuple[str, ...]
) -> None:
    output = tmp_path / "rejected charts"
    process = _run_cli(tmp_path, "chart", str(quoted_csv), "--output", str(output), *options)
    _assert_readable_error(process)
    assert not output.exists() or list(output.iterdir()) == []


def test_no_command_returns_a_nonzero_process_status(tmp_path: Path) -> None:
    _assert_readable_error(_run_cli(tmp_path))
