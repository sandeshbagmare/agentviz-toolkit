"""Public orchestration behavior, using real local data and Plotly artifacts."""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pytest


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    path = tmp_path / "sales.csv"
    path.write_text("category,value\na,1\na,3\nb,10\n", encoding="utf-8")
    return path


def test_package_exports_public_types() -> None:
    from agentviz import ChartRequest, Filter, Visualizer

    assert ChartRequest().chart_type == "auto"
    assert Filter(column="value", op="gte", value=1).value == 1
    assert callable(Visualizer)


def test_register_generates_opaque_id_without_exposing_source_path(
    csv_path: Path, tmp_path: Path
) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    profile = visualizer.register(csv_path)

    assert re.fullmatch(r"[0-9a-f]{32}", profile.dataset_id)
    assert profile.row_count == 3
    assert [column.name for column in profile.columns] == ["category", "value"]
    assert str(csv_path) not in profile.model_dump_json()
    assert visualizer.datasets()[0].dataset_id == profile.dataset_id


def test_registry_treats_custom_ids_as_opaque_lookup_keys(csv_path: Path, tmp_path: Path) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    profile = visualizer.register(csv_path, dataset_id="../a registered label")

    assert visualizer.profile("../a registered label").dataset_id == profile.dataset_id
    with pytest.raises((KeyError, ValueError), match="[Uu]nknown|[Rr]egister"):
        visualizer.chart(str(csv_path))


def test_duplicate_or_blank_ids_do_not_replace_registered_dataset(
    csv_path: Path, tmp_path: Path
) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    visualizer.register(csv_path, dataset_id="sales")
    with pytest.raises(ValueError, match="[Aa]lready|[Dd]uplicate"):
        visualizer.register(csv_path, dataset_id="sales")
    with pytest.raises(ValueError, match="[Ii][Dd]|[Ee]mpty|[Bb]lank"):
        visualizer.register(csv_path, dataset_id=" ")
    assert len(visualizer.datasets()) == 1
    assert visualizer.profile("sales").row_count == 3


def test_profiles_are_cached_and_caller_mutations_do_not_poison_registry(
    csv_path: Path, tmp_path: Path
) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    profile = visualizer.register(csv_path, dataset_id="sales")
    profile.columns.clear()
    profile.preview.clear()
    visualizer.datasets()[0].warnings.append("caller mutation")
    csv_path.unlink()

    cached = visualizer.profile("sales")
    assert cached.row_count == 3
    assert [column.name for column in cached.columns] == ["category", "value"]
    assert len(cached.preview) == 3
    assert "caller mutation" not in cached.warnings


def test_allowed_roots_use_containment_instead_of_string_prefix(tmp_path: Path) -> None:
    from agentviz import Visualizer

    root = tmp_path / "allowed"
    sibling = tmp_path / "allowed-secret"
    root.mkdir()
    sibling.mkdir()
    outside = sibling / "secret.csv"
    outside.write_text("value\n1\n", encoding="utf-8")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts", allowed_roots=[root])

    with pytest.raises((PermissionError, ValueError), match="[Rr]oot|[Aa]llow|[Oo]utside"):
        visualizer.register(outside)
    assert visualizer.datasets() == []


def test_empty_allowed_roots_authorize_no_files(csv_path: Path, tmp_path: Path) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts", allowed_roots=[])
    with pytest.raises((PermissionError, ValueError), match="[Rr]oot|[Aa]llow|[Oo]utside"):
        visualizer.register(csv_path)


def test_allowed_root_accepts_resolved_descendants(csv_path: Path, tmp_path: Path) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts", allowed_roots=[tmp_path])
    profile = visualizer.register(csv_path.parent / "." / csv_path.name)
    assert profile.row_count == 3


@pytest.mark.parametrize(
    "path",
    [r"\\server\share\table.csv", "//server/share/table.csv", "https://example.invalid/table.csv"],
)
def test_remote_paths_are_rejected_before_filesystem_resolution(
    path: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")

    def disallow_resolution(self: Path, *args, **kwargs) -> Path:
        pytest.fail("Remote path reached filesystem resolution")

    monkeypatch.setattr(Path, "resolve", disallow_resolution)
    with pytest.raises(ValueError, match="[Ll]ocal|URL|[Rr]emote|UNC"):
        visualizer.register(path)
    assert visualizer.datasets() == []


@pytest.mark.parametrize(
    "configuration",
    [
        {"output_dir": "//server/share/artifacts"},
        {"allowed_roots": ["//server/share/data"]},
    ],
)
def test_remote_configuration_paths_are_rejected_before_resolution(
    configuration: dict,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agentviz import Visualizer

    original_resolve = Path.resolve

    def disallow_remote_resolution(self: Path, *args, **kwargs) -> Path:
        if str(self).startswith(("\\\\", "//")):
            pytest.fail("Remote configuration path reached filesystem resolution")
        return original_resolve(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", disallow_remote_resolution)
    kwargs = {"output_dir": tmp_path / "artifacts", **configuration}
    with pytest.raises(ValueError, match="[Ll]ocal|URL|[Rr]emote|UNC"):
        Visualizer(**kwargs)


def test_symlink_to_outside_allowed_root_is_rejected(tmp_path: Path) -> None:
    from agentviz import Visualizer

    root = tmp_path / "allowed"
    root.mkdir()
    outside = tmp_path / "outside.csv"
    outside.write_text("value\n1\n", encoding="utf-8")
    link = root / "alias.csv"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("File symlink privileges unavailable on this host")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts", allowed_roots=[root])
    with pytest.raises((PermissionError, ValueError), match="[Rr]oot|[Aa]llow|[Oo]utside"):
        visualizer.register(link)


@pytest.mark.parametrize(
    "name,content", [("unsupported.exe", "value\n1\n"), ("broken.csv", 'a,b\n"bad\n')]
)
def test_failed_registration_does_not_leave_a_dataset(
    name: str, content: str, tmp_path: Path
) -> None:
    from agentviz import Visualizer

    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    with pytest.raises((ValueError, OSError, RuntimeError, duckdb.Error)):
        visualizer.register(path, dataset_id="bad")
    assert visualizer.datasets() == []


def test_chart_uses_registered_data_and_writes_self_contained_artifacts(
    csv_path: Path, tmp_path: Path
) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    visualizer.register(csv_path, dataset_id="sales")
    result = visualizer.chart("sales", {"chart_type": "bar", "x": "category", "y": "value"})

    assert re.fullmatch(r"[0-9a-f]{32}", result.chart_id)
    assert result.chart_type == "bar"
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 3, 2)
    assert result.strategy
    assert "figure" not in result.tool_payload()
    json.dumps(result.tool_payload(), allow_nan=False)
    html_path, json_path = Path(result.html_path), Path(result.json_path)
    assert html_path.is_absolute() and json_path.is_absolute()
    assert html_path.parent == (tmp_path / "artifacts").resolve()
    assert html_path.stem == json_path.stem == result.chart_id
    assert json.loads(json_path.read_text(encoding="utf-8")) == result.figure
    assert result.figure["data"][0]["type"] == "bar"
    html = html_path.read_text(encoding="utf-8")
    assert "plotly.js" in html.lower()
    assert not re.search(r"<script\b[^>]*\bsrc=", html, re.IGNORECASE)
    assert result.strategy in html
    assert "Source rows: 3" in html
    assert "Filtered rows: 3" in html
    assert "Plotted rows: 2" in html


def test_chart_applies_filters_and_discloses_top_k(csv_path: Path, tmp_path: Path) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    visualizer.register(csv_path, "sales")
    result = visualizer.chart(
        "sales",
        {
            "chart_type": "bar",
            "x": "category",
            "aggregation": "count",
            "top_k": 1,
            "filters": [{"column": "value", "op": "gte", "value": 3}],
        },
    )
    assert (result.source_rows, result.filtered_rows, result.plotted_rows) == (3, 2, 1)
    assert result.warnings
    html = Path(result.html_path).read_text(encoding="utf-8")
    assert "Warnings" in html
    assert "Filtered rows: 2" in html


def test_chart_defaults_to_auto_and_accepts_request_model(csv_path: Path, tmp_path: Path) -> None:
    from agentviz import ChartRequest, Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    visualizer.register(csv_path, "sales")
    automatic = visualizer.chart("sales")
    request = ChartRequest(chart_type="bar", x="category", y="value")
    original = request.model_dump()
    explicit = visualizer.chart("sales", request)
    assert automatic.chart_type == explicit.chart_type == "bar"
    assert automatic.chart_id != explicit.chart_id
    assert request.model_dump() == original


def test_invalid_request_is_rejected_before_any_artifacts(csv_path: Path, tmp_path: Path) -> None:
    from agentviz import Visualizer

    output = tmp_path / "artifacts"
    visualizer = Visualizer(output_dir=output)
    visualizer.register(csv_path, "sales")
    with pytest.raises(ValueError):
        visualizer.chart("sales", {"chart_type": "bar", "x": "category", "sql": "DROP TABLE data"})
    assert not output.exists() or list(output.iterdir()) == []


def test_mutated_request_model_cannot_bypass_request_validation(
    csv_path: Path, tmp_path: Path
) -> None:
    from agentviz import ChartRequest, Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    visualizer.register(csv_path, "sales")
    request = ChartRequest(chart_type="bar", x="category")
    request.max_points = 100_000
    with pytest.raises(ValueError):
        visualizer.chart("sales", request)


def test_chart_escapes_and_preserves_profile_warnings(
    csv_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agentviz import Visualizer, engine
    from agentviz.models import DatasetProfile
    from agentviz.source import DataSource

    original_profile = engine.profile_source
    unsafe_warning = '</section><script>alert("profile-warning")</script>'

    def profile_with_warning(source: DataSource, dataset_id: str = "dataset") -> DatasetProfile:
        profile = original_profile(source, dataset_id=dataset_id)
        profile.warnings.append(unsafe_warning)
        return profile

    monkeypatch.setattr(engine, "profile_source", profile_with_warning)
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    visualizer.register(csv_path, "sales")
    result = visualizer.chart("sales", {"chart_type": "bar", "x": "category"})
    assert unsafe_warning in result.warnings
    html = Path(result.html_path).read_text(encoding="utf-8")
    assert unsafe_warning not in html
    assert "&lt;/section&gt;&lt;script&gt;" in html


def test_chart_profiles_and_json_handle_temporal_data(tmp_path: Path) -> None:
    from agentviz import Visualizer

    path = tmp_path / "daily.csv"
    path.write_text("day,value\n2026-01-01,1\n2026-01-02,2\n", encoding="utf-8")
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    profile = visualizer.register(path)
    json.dumps(profile.model_dump(mode="json"), allow_nan=False)
    result = visualizer.chart(profile.dataset_id, {"chart_type": "line", "x": "day", "y": "value"})
    json.dumps(result.figure, allow_nan=False)
    assert "2026-01-01" in Path(result.json_path).read_text(encoding="utf-8")


def test_artifact_write_failure_cleans_up_incomplete_chart_pair(
    csv_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from agentviz import Visualizer

    output = tmp_path / "artifacts"
    visualizer = Visualizer(output_dir=output)
    visualizer.register(csv_path, "sales")
    original_write = Path.write_text

    def fail_html_write(self: Path, *args, **kwargs) -> int:
        if self.suffix == ".html":
            raise OSError("simulated artifact write failure")
        return original_write(self, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_html_write)
    with pytest.raises(OSError, match="simulated artifact write failure"):
        visualizer.chart("sales", {"chart_type": "bar", "x": "category"})
    assert output.is_dir()
    assert list(output.iterdir()) == []


def test_concurrent_charts_keep_dataset_connections_and_artifacts_independent(
    tmp_path: Path,
) -> None:
    from agentviz import Visualizer

    visualizer = Visualizer(output_dir=tmp_path / "artifacts", threads=1)
    for name, value in [("first", 1), ("second", 20)]:
        path = tmp_path / f"{name}.csv"
        path.write_text(f"category,value\na,{value}\n", encoding="utf-8")
        visualizer.register(path, name)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda name: visualizer.chart(
                    name, {"chart_type": "bar", "x": "category", "y": "value"}
                ),
                ["first", "second"],
            )
        )
    assert results[0].chart_id != results[1].chart_id
    assert list(results[0].figure["data"][0]["y"]) == [1]
    assert list(results[1].figure["data"][0]["y"]) == [20]
    assert all(Path(result.html_path).is_file() for result in results)
