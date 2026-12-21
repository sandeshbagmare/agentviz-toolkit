"""CLI output, validation, and optional-service boundaries."""

from __future__ import annotations

import builtins
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _main(argv: list[str]) -> int:
    return importlib.import_module("agentviz.cli").main(argv)


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    path = tmp_path / "records.csv"
    path.write_text("category,value,series\na,2,north\na,4,north\nb,8,south\n", encoding="utf-8")
    return path


def test_help_lists_commands_without_starting_services(capsys: pytest.CaptureFixture[str]):
    assert _main(["--help"]) == 0
    output = capsys.readouterr()
    assert all(command in output.out for command in ("profile", "chart", "serve", "benchmark"))
    assert output.err == ""


def test_missing_command_is_a_nonzero_readable_error(capsys: pytest.CaptureFixture[str]):
    assert _main([]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "error" in output.err.lower()
    assert "Traceback" not in output.err


def test_profile_prints_only_json(csv_path: Path, capsys: pytest.CaptureFixture[str]):
    assert _main(["profile", str(csv_path), "--dataset-id", "sales"]) == 0
    output = capsys.readouterr()
    profile = json.loads(output.out)
    assert profile["dataset_id"] == "sales"
    assert profile["row_count"] == 3
    assert [column["name"] for column in profile["columns"]] == ["category", "value", "series"]
    assert str(csv_path) not in output.out
    assert output.err == ""


def test_chart_exports_artifacts_and_prints_bounded_metadata(
    csv_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    destination = tmp_path / "charts"
    assert _main([
        "chart", str(csv_path), "--type", "bar", "--x", "category", "--y", "value",
        "--color", "series", "--aggregation", "sum", "--title", "Revenue summary",
        "--max-points", "20", "--top-k", "2", "--bins", "10", "--output", str(destination),
    ]) == 0
    output = capsys.readouterr()
    result = json.loads(output.out)
    assert result["chart_type"] == "bar"
    assert result["source_rows"] == 3
    assert result["filtered_rows"] == 3
    assert result["plotted_rows"] == 2
    assert result["strategy"]
    assert "figure" not in result
    for key, extension in (("html_path", ".html"), ("json_path", ".json")):
        artifact = Path(result[key])
        assert artifact.is_file()
        assert artifact.parent == destination
        assert artifact.suffix == extension
    figure = json.loads(Path(result["json_path"]).read_text(encoding="utf-8"))
    assert "Revenue summary" in figure["layout"]["title"]["text"]
    assert sorted(point for trace in figure["data"] for point in trace["y"]) == [6, 8]
    assert {trace["name"] for trace in figure["data"]} == {"north", "south"}
    assert output.err == ""


def test_benchmark_writes_report_and_prints_the_same_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    destination = tmp_path / "benchmark" / "results.json"
    assert _main(["benchmark", "--rows", "100", "--output", str(destination)]) == 0
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert report == json.loads(destination.read_text(encoding="utf-8"))
    assert report["dataset"]["requested_rows"] == 100
    assert report["dataset"]["source_rows"] == 100
    assert output.err == ""


@pytest.mark.parametrize("option,value", [
    ("--max-points", "19"), ("--max-points", "50001"),
    ("--top-k", "0"), ("--bins", "201"), ("--type", "python"),
    ("--aggregation", "execute"), ("--title", "x" * 201),
])
def test_invalid_chart_options_fail_before_reading_a_file(
    option: str, value: str, capsys: pytest.CaptureFixture[str]
):
    assert _main(["chart", "does-not-exist.csv", option, value]) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "error" in output.err.lower()
    assert "Traceback" not in output.err


def test_missing_file_error_hides_local_paths(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    private_path = tmp_path / "private-customer" / "secret.csv"
    assert _main(["profile", str(private_path)]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "error" in output.err.lower()
    assert "local file" in output.err.lower()
    assert "secret.csv" not in output.err
    assert str(tmp_path) not in output.err
    assert "Traceback" not in output.err


@pytest.mark.parametrize("extra,expected_host,expected_port", [
    ([], "127.0.0.1", 8000), (["--host", "localhost", "--port", "8765"], "localhost", 8765),
])
def test_serve_defaults_to_loopback_and_routes_configuration(
    extra: list[str], expected_host: str, expected_port: int,
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
):
    calls: dict[str, object] = {}
    app = object()
    server = ModuleType("agentviz.server")
    uvicorn = ModuleType("uvicorn")

    def create_app(*, data_dir: str, max_upload_mb: int) -> object:
        calls["data_dir"] = data_dir
        calls["max_upload_mb"] = max_upload_mb
        return app

    def run(actual_app: object, *, host: str, port: int) -> None:
        calls["app"] = actual_app
        calls["host"] = host
        calls["port"] = port

    server.create_app = create_app  # type: ignore[attr-defined]
    uvicorn.run = run  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "agentviz.server", server)
    monkeypatch.setitem(sys.modules, "uvicorn", uvicorn)
    data_dir = tmp_path / "data"
    assert _main(["serve", "--data-dir", str(data_dir), "--max-upload-mb", "64", *extra]) == 0
    assert calls == {
        "app": app, "host": expected_host, "port": expected_port,
        "data_dir": str(data_dir), "max_upload_mb": 64,
    }
    assert capsys.readouterr().out == ""


def test_missing_web_extra_is_actionable_and_does_not_break_help(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    import_module = builtins.__import__

    def without_web(name: str, *args: object, **kwargs: object) -> object:
        if name == "uvicorn" or name.startswith("fastapi"):
            raise ModuleNotFoundError("private dependency location", name=name)
        return import_module(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_web)
    monkeypatch.delitem(sys.modules, "agentviz.cli", raising=False)
    assert _main(["--help"]) == 0
    capsys.readouterr()
    assert _main(["serve"]) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert "agentviz-toolkit[web]" in output.err
    assert "pip install" in output.err
    assert "private dependency location" not in output.err


@pytest.mark.parametrize("argv", [
    ["serve", "--port", "0"], ["serve", "--port", "65536"],
    ["serve", "--max-upload-mb", "0"], ["benchmark", "--rows", "0"],
])
def test_nonpositive_limits_and_invalid_ports_are_usage_errors(
    argv: list[str], capsys: pytest.CaptureFixture[str]
):
    assert _main(argv) == 2
    output = capsys.readouterr()
    assert output.out == ""
    assert "error" in output.err.lower()


@pytest.mark.parametrize("argv,expected_status", [(["--help"], 0), ([], 2)])
def test_module_entry_point_exits_with_main_status(argv: list[str], expected_status: int):
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    process = subprocess.run(
        [sys.executable, "-m", "agentviz", *argv], capture_output=True,
        text=True, check=False, env=environment,
    )
    assert process.returncode == expected_status
    if expected_status == 0:
        assert "profile" in process.stdout
        assert process.stderr == ""
    else:
        assert process.stdout == ""
        assert "error" in process.stderr.lower()
        assert "Traceback" not in process.stderr
