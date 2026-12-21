"""Check installed distribution boundaries without starting optional services."""

from __future__ import annotations

import importlib.metadata
import importlib.resources
import os
import re
import subprocess
import sys
import sysconfig
import textwrap
import tomllib
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_OPTIONAL_MODULES = (
    "fastapi",
    "starlette",
    "uvicorn",
    "multipart",
    "python_multipart",
    "langchain",
    "langchain_core",
    "langgraph",
    "langsmith",
    "openpyxl",
)


def _isolated_python(
    cwd: Path, script: str, *, blocked: tuple[str, ...] = ()
) -> subprocess.CompletedProcess[str]:
    # Deny only optional imports; exercise the actual installed core libraries.
    guard = f"""
import importlib.abc
import sys
blocked = {blocked!r}
class MissingOptionalDependency(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in blocked:
            raise ModuleNotFoundError('Optional dependency is unavailable', name=fullname)
sys.meta_path.insert(0, MissingOptionalDependency())
"""
    return subprocess.run(
        [sys.executable, "-I", "-c", textwrap.dedent(guard) + textwrap.dedent(script)],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


def _requirement_name(requirement: str) -> str:
    name = re.match(r"[A-Za-z0-9_.-]+", requirement)
    assert name is not None, requirement
    return re.sub(r"[-_.]+", "-", name.group()).lower()


def test_installed_metadata_matches_project_and_optional_dependency_groups() -> None:
    with (_ROOT / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)["project"]
    installed = importlib.metadata.distribution("agentviz-toolkit")
    assert installed.metadata["Name"] == project["name"]
    assert installed.version == project["version"]
    assert installed.metadata["Requires-Python"] == project["requires-python"] == ">=3.11"

    requirements = installed.requires or []
    mandatory = {_requirement_name(item) for item in requirements if ";" not in item}
    assert mandatory == {"duckdb", "plotly", "pydantic", "pytz"}
    assert mandatory == {_requirement_name(item) for item in project["dependencies"]}

    extras = project["optional-dependencies"]
    assert set(installed.metadata.get_all("Provides-Extra", [])) == set(extras)
    for extra, dependencies in extras.items():
        matching = {
            _requirement_name(item)
            for item in requirements
            if re.search(rf"extra\s*==\s*['\"]{re.escape(extra)}['\"]", item)
        }
        assert matching == {_requirement_name(item) for item in dependencies}, extra
    assert {_requirement_name(item) for item in extras["all"]} == {
        _requirement_name(item) for extra in ("web", "agents", "excel") for item in extras[extra]
    }


def test_installed_entry_point_loads_the_public_cli() -> None:
    from agentviz.cli import main

    installed = importlib.metadata.distribution("agentviz-toolkit")
    entries = [item for item in installed.entry_points if item.group == "console_scripts"]
    assert [(entry.name, entry.value) for entry in entries] == [("agentviz", "agentviz.cli:main")]
    assert entries[0].load() is main


@pytest.mark.parametrize("arguments,status", [(["--help"], 0), (["unknown-command"], 2)])
def test_console_and_module_entry_points_agree_outside_checkout(
    tmp_path: Path, arguments: list[str], status: int
) -> None:
    executable = Path(sysconfig.get_path("scripts")) / (
        "agentviz.exe" if os.name == "nt" else "agentviz"
    )
    assert executable.is_file(), "Install the distribution to generate its console entry point"
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    processes = [
        subprocess.run(
            [*command, *arguments],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )
        for command in ([str(executable)], [sys.executable, "-I", "-m", "agentviz"])
    ]
    assert [process.returncode for process in processes] == [status, status]
    assert processes[0].stdout == processes[1].stdout
    assert processes[0].stderr == processes[1].stderr
    assert "Traceback" not in processes[0].stderr
    assert list(tmp_path.iterdir()) == []


def test_static_assets_and_offline_plotly_bundle_are_installed_resources() -> None:
    static = importlib.resources.files("agentviz").joinpath("static")
    for filename in ("index.html", "app.js", "style.css"):
        asset = static.joinpath(filename)
        assert asset.is_file(), filename
        assert asset.read_text(encoding="utf-8").strip(), filename
    index = static.joinpath("index.html").read_text(encoding="utf-8")
    for filename in ("app.js", "style.css", "plotly.min.js"):
        assert f'"/static/{filename}"' in index
    bundle = importlib.resources.files("plotly").joinpath("package_data", "plotly.min.js")
    assert bundle.is_file()


def test_base_install_can_render_csv_with_all_optional_imports_unavailable(tmp_path: Path) -> None:
    process = _isolated_python(
        tmp_path,
        """
        from pathlib import Path
        import agentviz
        import agentviz.benchmark
        import agentviz.cli
        from agentviz.integrations import create_visualization_tools
        from agentviz import ChartRequest, Filter, Visualizer

        assert set(agentviz.__all__) == {'Visualizer', 'ChartRequest', 'Filter'}
        assert callable(create_visualization_tools)
        source = Path('sales.csv')
        source.write_text('region,sales\\nNorth,2\\nSouth,3\\nNorth,4\\n', encoding='utf-8')
        visualizer = Visualizer(output_dir='artifacts')
        profile = visualizer.register(source, dataset_id='sales')
        assert profile.row_count == 3
        result = visualizer.chart('sales', ChartRequest(
            chart_type='bar', x='region', y='sales', aggregation='sum',
            filters=[Filter(column='sales', op='gt', value=1)],
        ))
        assert result.source_rows == result.filtered_rows == 3
        assert result.plotted_rows == 2
        assert Path(result.html_path).is_file()
        assert Path(result.json_path).is_file()
        assert not any(name.split('.')[0] in blocked for name in sys.modules)
        """,
        blocked=_OPTIONAL_MODULES,
    )
    assert process.returncode == 0, (process.stdout, process.stderr)
    assert process.stdout == process.stderr == ""


@pytest.mark.parametrize("blocked", [("uvicorn",), ("fastapi",)])
def test_serve_explains_missing_web_extra_without_starting_server(
    tmp_path: Path, blocked: tuple[str, ...]
) -> None:
    process = _isolated_python(
        tmp_path,
        """
        from agentviz.cli import main
        assert main(['--help']) == 0
        raise SystemExit(main(['serve']))
        """,
        blocked=blocked,
    )
    assert process.returncode == 1
    assert "usage:" in process.stdout
    assert "agentviz-toolkit[web]" in process.stderr
    assert "pip install" in process.stderr
    assert "Traceback" not in process.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("extra", ["agents", "excel"])
def test_optional_features_raise_actionable_import_errors(tmp_path: Path, extra: str) -> None:
    scripts = {
        "agents": """
            from agentviz import Visualizer
            from agentviz.integrations import create_visualization_tools
            visualizer = Visualizer(output_dir='artifacts')
            try:
                create_visualization_tools(visualizer)
            except ImportError as error:
                assert 'agentviz-toolkit[agents]' in str(error)
            else:
                raise AssertionError('Missing agents dependency was not explained')
        """,
        "excel": """
            from pathlib import Path
            from agentviz.source import DataSource
            source = Path('unread.xlsx')
            source.touch()
            try:
                with DataSource(source):
                    raise AssertionError('XLSX unexpectedly opened without openpyxl')
            except ImportError as error:
                assert 'agentviz-toolkit[excel]' in str(error)
        """,
    }
    blocked = ("langchain_core", "langgraph") if extra == "agents" else ("openpyxl",)
    process = _isolated_python(tmp_path, scripts[extra], blocked=blocked)
    assert process.returncode == 0, (process.stdout, process.stderr)
    assert process.stdout == process.stderr == ""
