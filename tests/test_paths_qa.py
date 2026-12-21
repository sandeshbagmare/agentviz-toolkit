"""Independent checks for local-file containment and registry path privacy."""

from __future__ import annotations

import errno
import json
import os
import re
from pathlib import Path

import pytest

from agentviz import Visualizer
from agentviz.profile import profile_source
from agentviz.source import DataSource


def write_csv(path: Path, value: int = 7) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"category,value\nalpha,{value}\n", encoding="utf-8")
    return path


def make_symlink(link: Path, target: Path, *, directory: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=directory)
    except OSError as error:
        if error.errno in {errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP} or getattr(
            error, "winerror", None
        ) == 1314:
            pytest.skip(f"OS does not permit this symlink operation: {error}")
        raise


@pytest.mark.parametrize("root_kind", ["absolute", "relative", "normalized"])
def test_allowed_roots_accept_real_nested_files_after_normalization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, root_kind: str,
) -> None:
    root = tmp_path / "allowed"
    source_path = write_csv(root / "nested" / "sales.csv")
    monkeypatch.chdir(tmp_path)
    roots = {
        "absolute": root,
        "relative": Path("allowed"),
        "normalized": root / "nested" / "..",
    }
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[roots[root_kind]])

    profile = visualizer.register(root / "nested" / ".." / "nested" / source_path.name)

    assert profile.row_count == 1
    assert profile.preview == [{"category": "alpha", "value": 7}]


def test_multiple_allowed_roots_accept_the_second_root(tmp_path: Path) -> None:
    first = tmp_path / "first"
    first.mkdir()
    second = tmp_path / "second"
    source_path = write_csv(second / "sales.csv")
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[first, second])

    assert visualizer.register(source_path).row_count == 1


@pytest.mark.parametrize("escape_kind", ["prefix-sibling", "parent-segment"])
def test_allowed_roots_reject_real_files_outside_resolved_root(
    tmp_path: Path, escape_kind: str,
) -> None:
    root = tmp_path / "allowed"
    root.mkdir()
    outside = write_csv(tmp_path / "allowed-private" / "secret.csv", value=900)
    candidate = outside if escape_kind == "prefix-sibling" else root / ".." / outside.parent.name / outside.name
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[root])

    with pytest.raises(PermissionError):
        visualizer.register(candidate)

    assert visualizer.datasets() == []
    assert not visualizer.output_dir.exists()


def test_empty_allowed_roots_deny_an_existing_file(tmp_path: Path) -> None:
    source_path = write_csv(tmp_path / "sales.csv")
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[])

    with pytest.raises(PermissionError):
        visualizer.register(source_path)

    assert visualizer.datasets() == []


@pytest.mark.parametrize("directory_link", [False, True], ids=["file-link", "directory-link"])
def test_allowed_roots_reject_symlink_escape(tmp_path: Path, directory_link: bool) -> None:
    root = tmp_path / "allowed"
    root.mkdir()
    outside = write_csv(tmp_path / "private" / "secret.csv")
    link = root / ("external" if directory_link else "alias.csv")
    make_symlink(link, outside.parent if directory_link else outside, directory=directory_link)
    candidate = link / outside.name if directory_link else link
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[root])

    with pytest.raises(PermissionError):
        visualizer.register(candidate)

    assert visualizer.datasets() == []


def test_allowed_root_symlink_is_resolved_to_its_actual_directory(tmp_path: Path) -> None:
    actual = tmp_path / "actual"
    source_path = write_csv(actual / "sales.csv")
    alias = tmp_path / "allowed-alias"
    make_symlink(alias, actual, directory=True)
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[alias])

    assert visualizer.register(source_path).row_count == 1


def test_chart_rechecks_roots_if_registered_file_becomes_external_symlink(tmp_path: Path) -> None:
    root = tmp_path / "allowed"
    source_path = write_csv(root / "sales.csv")
    outside = write_csv(tmp_path / "private" / "secret.csv", value=900)
    probe = root / "symlink-probe.csv"
    make_symlink(probe, outside)
    probe.unlink()
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[root])
    visualizer.register(source_path, "sales")
    source_path.unlink()
    make_symlink(source_path, outside)

    with pytest.raises(PermissionError):
        visualizer.chart("sales", {"chart_type": "bar", "x": "category", "y": "value"})

    assert not visualizer.output_dir.exists()


@pytest.mark.parametrize(
    "path",
    [
        "https://example.invalid/data.csv",
        "http://127.0.0.1/data.csv",
        "ftp://example.invalid/data.csv",
        "s3://bucket/data.csv",
        "file:///tmp/data.csv",
        "data:text/csv,value%0A1",
        r"\\server\share\data.csv",
        "//server/share/data.csv",
        r"\\?\C:\data.csv",
        r"\\.\C:\data.csv",
        "data*.csv",
        "data?.csv",
        "data[12].csv",
        "data\x00.csv",
        "",
    ],
    ids=[
        "https", "http", "ftp", "s3", "file-url", "data-url", "unc-backslash", "unc-slash",
        "extended-device", "win32-device", "glob-star", "glob-question", "glob-class", "nul", "empty",
    ],
)
def test_source_rejects_nonlocal_and_pattern_path_syntax(path: str) -> None:
    with pytest.raises(ValueError):
        with DataSource(path):
            pytest.fail("A forbidden path reached an open data source")


def test_existing_file_uri_is_rejected_at_both_file_boundaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = write_csv(tmp_path / "sales.csv")
    uri = source_path.as_uri()
    visualizer = Visualizer(tmp_path / "artifacts")
    # On Windows, premature URI normalization can create a drive-relative path.
    monkeypatch.chdir(source_path.anchor)

    with pytest.raises(ValueError):
        with DataSource(uri):
            pytest.fail("A file URL opened as a data source")
    with pytest.raises((ValueError, OSError)):
        visualizer.register(uri)

    assert visualizer.datasets() == []


@pytest.mark.parametrize("pattern", ["*.csv", "sales?.csv", "sales[1].csv"])
def test_register_rejects_globs_even_when_they_match_real_files(tmp_path: Path, pattern: str) -> None:
    write_csv(tmp_path / "sales1.csv")
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[tmp_path])

    with pytest.raises(ValueError):
        visualizer.register(tmp_path / pattern)

    assert visualizer.datasets() == []


@pytest.mark.skipif(os.name != "nt", reason="Win32 device namespace exists only on Windows")
@pytest.mark.parametrize("prefix", ["\\\\.\\", "\\\\?\\"], ids=["win32-device", "extended-device"])
def test_register_rejects_device_namespace_alias_of_existing_file(tmp_path: Path, prefix: str) -> None:
    source_path = write_csv(tmp_path / "sales.csv")
    device_path = prefix + str(source_path)
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[tmp_path])

    with pytest.raises(ValueError):
        with DataSource(device_path):
            pytest.fail("A device namespace opened as a data source")
    with pytest.raises((ValueError, PermissionError)):
        visualizer.register(device_path)

    assert visualizer.datasets() == []


@pytest.mark.parametrize("lookup", ["absolute", "relative", "file-url", "parent-segment"])
@pytest.mark.parametrize("method", ["profile", "chart"])
def test_unregistered_existing_paths_never_become_dataset_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lookup: str, method: str,
) -> None:
    source_path = write_csv(tmp_path / "sales.csv")
    monkeypatch.chdir(tmp_path)
    candidates = {
        "absolute": str(source_path),
        "relative": source_path.name,
        "file-url": source_path.as_uri(),
        "parent-segment": str(tmp_path / ".." / tmp_path.name / source_path.name),
    }
    visualizer = Visualizer(tmp_path / "artifacts")

    with pytest.raises(KeyError) as caught:
        getattr(visualizer, method)(candidates[lookup])

    assert source_path.name not in str(caught.value)
    assert str(tmp_path) not in str(caught.value)
    assert visualizer.datasets() == []
    assert not visualizer.output_dir.exists()


def test_path_shaped_registered_id_is_only_a_lookup_key(tmp_path: Path) -> None:
    source_path = write_csv(tmp_path / "allowed" / "sales.csv", value=7)
    unrelated_path = write_csv(tmp_path / "private" / "secret.csv", value=900)
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[source_path.parent])
    identifier = str(unrelated_path)
    profile = visualizer.register(source_path, dataset_id=identifier)

    assert profile.dataset_id == identifier
    assert visualizer.profile(identifier).preview == [{"category": "alpha", "value": 7}]
    result = visualizer.chart(identifier, {"chart_type": "bar", "x": "category", "y": "value"})
    assert list(result.figure["data"][0]["y"]) == [7]


def test_artifact_names_are_unique_uuid_hex_independent_of_dataset_id(tmp_path: Path) -> None:
    source_path = write_csv(tmp_path / "sales.csv")
    output = tmp_path / "artifacts"
    visualizer = Visualizer(output)
    identifier = "../../artifact-escape/not-a-filename"
    visualizer.register(source_path, dataset_id=identifier)
    results = [
        visualizer.chart(identifier, {"chart_type": "bar", "x": "category", "y": "value"})
        for _ in range(2)
    ]

    assert results[0].chart_id != results[1].chart_id
    for result in results:
        assert re.fullmatch(r"[0-9a-f]{32}", result.chart_id)
        for raw_path, suffix in [(result.html_path, ".html"), (result.json_path, ".json")]:
            artifact = Path(raw_path)
            assert artifact.is_absolute()
            assert artifact.parent == output.resolve()
            assert artifact.name == result.chart_id + suffix
            assert artifact.is_file()
        assert json.loads(Path(result.json_path).read_text(encoding="utf-8")) == result.figure
    assert {path.name for path in output.iterdir()} == {
        result.chart_id + suffix for result in results for suffix in [".html", ".json"]
    }
    assert not (tmp_path.parent / "artifact-escape").exists()


def test_profiles_do_not_add_private_source_path_metadata(tmp_path: Path) -> None:
    source_path = write_csv(tmp_path / "PRIVATE-DIRECTORY-MARKER" / "PRIVATE-FILE-MARKER.csv")
    visualizer = Visualizer(tmp_path / "artifacts", allowed_roots=[source_path.parent])
    registered = visualizer.register(source_path)
    with DataSource(source_path) as source:
        direct = profile_source(source)
    profiles = [registered, direct, visualizer.profile(registered.dataset_id), *visualizer.datasets()]

    for profile in profiles:
        payload = profile.model_dump(mode="json")
        assert set(payload) == {"dataset_id", "row_count", "columns", "preview", "warnings"}
        serialized = json.dumps(payload, allow_nan=False)
        assert "PRIVATE-DIRECTORY-MARKER" not in serialized
        assert "PRIVATE-FILE-MARKER" not in serialized
        assert source_path.as_posix() not in serialized
        assert profile.preview == [{"category": "alpha", "value": 7}]
