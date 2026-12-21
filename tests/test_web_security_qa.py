"""Independent HTTP boundary checks against the real local workbench."""

from __future__ import annotations

import csv
import importlib
import io
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

CSV = b"category,value\nA,2\nB,4\n"
MIB = 1024 * 1024


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    create_app = importlib.import_module("agentviz.server").create_app
    with TestClient(
        create_app(data_dir=tmp_path / "workbench", max_upload_mb=1),
        base_url="http://127.0.0.1:8000",
        raise_server_exceptions=False,
    ) as test_client:
        yield test_client


def upload(client: TestClient, filename: str = "data.csv", data: bytes = CSV) -> Response:
    return client.post("/api/datasets", files={"file": (filename, data, "text/csv")})


def assert_sanitized(response: Response, tmp_path: Path, *secrets: str) -> None:
    for secret in (str(tmp_path), tmp_path.as_posix(), "Traceback", *secrets):
        assert secret not in response.text, response.text[:1000]


def assert_no_local_path_fields(value: Any) -> None:
    if isinstance(value, dict):
        assert not {"html_path", "json_path", "file_path", "dataset_path"}.intersection(value)
        for child in value.values():
            assert_no_local_path_fields(child)
    elif isinstance(value, list):
        for child in value:
            assert_no_local_path_fields(child)


@pytest.mark.parametrize("endpoint", ["/api/datasets", "/api/charts"])
@pytest.mark.parametrize(
    "headers",
    [
        {"origin": "https://attacker.invalid"},
        {"origin": "null"},
        {"origin": "http://127.0.0.1:8001"},
        {"origin": "https://127.0.0.1:8000"},
        {"origin": "http://localhost:8000"},
        {"origin": "http://127.0.0.1:8000.attacker.invalid"},
        {"origin": "http://user@127.0.0.1:8000"},
        {"origin": "http://127.0.0.1:8000/path"},
        {"origin": "http://127.0.0.1:8000?query=1"},
        {"origin": "http://127.0.0.1:8000#fragment"},
        {"host": "attacker.invalid"},
        {"host": "localhost.attacker.invalid:8000"},
        {"host": "127.0.0.1.attacker.invalid:8000"},
        {"host": "192.0.2.1:8000"},
        {"host": "0.0.0.0:8000"},
        {"host": "127.0.0.1@attacker.invalid:8000"},
        {"host": "2130706433:8000"},
        {"sec-fetch-site": "cross-site"},
        {"referer": "https://attacker.invalid/page"},
    ],
)
def test_untrusted_browser_headers_rejected_before_mutation(
    client: TestClient, tmp_path: Path, endpoint: str, headers: dict[str, str]
) -> None:
    if endpoint == "/api/datasets":
        response = client.post(
            endpoint, files={"file": ("data.csv", CSV, "text/csv")}, headers=headers
        )
    else:
        response = client.post(
            endpoint, json={"dataset_id": "a" * 32, "request": {}}, headers=headers
        )

    assert response.status_code == 403, response.text
    assert "access-control-allow-origin" not in response.headers
    assert client.get("/api/datasets").json() == []
    assert not list((tmp_path / "workbench" / "uploads").iterdir())
    assert not list((tmp_path / "workbench" / "artifacts").iterdir())
    assert_sanitized(response, tmp_path)


@pytest.mark.parametrize("endpoint", ["/api/datasets", "/api/charts"])
@pytest.mark.parametrize(
    "headers",
    [
        [("origin", "http://127.0.0.1:8000"), ("origin", "https://attacker.invalid")],
        [("origin", "https://attacker.invalid"), ("origin", "http://127.0.0.1:8000")],
        [("host", "127.0.0.1:8000"), ("host", "attacker.invalid")],
    ],
)
def test_duplicate_security_headers_cannot_hide_a_foreign_value(
    client: TestClient, endpoint: str, headers: list[tuple[str, str]]
) -> None:
    if endpoint == "/api/datasets":
        response = client.post(
            endpoint, files={"file": ("data.csv", CSV, "text/csv")}, headers=headers
        )
    else:
        response = client.post(
            endpoint, json={"dataset_id": "a" * 32, "request": {}}, headers=headers
        )
    assert response.status_code == 403, response.text


def test_same_origin_can_upload_and_create_chart(client: TestClient) -> None:
    headers = {"origin": "http://127.0.0.1:8000", "sec-fetch-site": "same-origin"}
    registered = client.post(
        "/api/datasets", files={"file": ("data.csv", CSV, "text/csv")}, headers=headers
    )
    assert registered.status_code == 201, registered.text
    result = client.post(
        "/api/charts",
        json={
            "dataset_id": registered.json()["dataset_id"],
            "request": {"chart_type": "bar", "x": "category", "y": "value"},
        },
        headers=headers,
    )
    assert result.status_code == 201, result.text


@pytest.mark.parametrize(
    "filename",
    ["payload.exe", "payload.csv.exe", "payload.html", "payload", "payload.csv.", "payload.csv "],
)
def test_invalid_extension_never_registers_or_leaves_upload(
    client: TestClient, tmp_path: Path, filename: str
) -> None:
    response = upload(client, filename)
    assert response.status_code == 415, response.text
    assert client.get("/api/datasets").json() == []
    assert not list((tmp_path / "workbench" / "uploads").iterdir())
    assert_sanitized(response, tmp_path, filename)


@pytest.mark.parametrize(
    "filename",
    [
        "../../outside.csv",
        "..\\..\\outside.csv",
        "C:\\private\\outside.csv",
        "/tmp/outside.csv",
        "..%2f..%2foutside.csv",
    ],
)
def test_hostile_filename_is_discarded_and_only_random_basename_written(
    client: TestClient, tmp_path: Path, filename: str
) -> None:
    response = upload(client, filename)
    assert response.status_code == 201, response.text
    files = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert len(files) == 1, files
    stored = files[0]
    assert stored.parent == tmp_path / "workbench" / "uploads"
    assert re.fullmatch(r"[0-9a-f]{32}\.csv", stored.name), stored.name
    assert stored.read_bytes() == CSV
    assert stored.stem == response.json()["dataset_id"]
    assert_sanitized(response, tmp_path, "outside.csv")


@pytest.mark.parametrize("extra_bytes", [0, 1])
def test_upload_limit_counts_file_bytes_at_exact_boundary(
    client: TestClient, tmp_path: Path, extra_bytes: int
) -> None:
    header = b"category,value\n"
    data = header + b"a" * (MIB + extra_bytes - len(header) - 3) + b",1\n"
    assert len(data) == MIB + extra_bytes
    response = upload(client, "boundary.csv", data)

    if extra_bytes:
        assert response.status_code == 413, response.text
        assert client.get("/api/datasets").json() == []
        assert not list((tmp_path / "workbench" / "uploads").iterdir())
    else:
        assert response.status_code == 201, response.text
        assert response.json()["row_count"] == 1
        assert next((tmp_path / "workbench" / "uploads").iterdir()).stat().st_size == MIB


def test_chunked_upload_without_content_length_cannot_evade_limit(
    client: TestClient, tmp_path: Path
) -> None:
    boundary = "agentviz-independent-qa-boundary"
    prefix = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
        'filename="overflow.csv"\r\nContent-Type: text/csv\r\n\r\n'
    ).encode()

    def chunks() -> Iterator[bytes]:
        yield prefix
        for _ in range(18):
            yield b"a" * (64 * 1024)
        yield f"\r\n--{boundary}--\r\n".encode()

    response = client.post(
        "/api/datasets",
        content=chunks(),
        headers={"content-type": f"multipart/form-data; boundary={boundary}"},
    )
    assert "content-length" not in response.request.headers
    assert response.status_code == 413, response.text
    assert client.get("/api/datasets").json() == []
    assert not list((tmp_path / "workbench" / "uploads").iterdir())


@pytest.mark.parametrize(
    "identifier",
    ["not-an-id", "a" * 31, "a" * 33, "A" * 32, "g" * 32, "_" * 32, "%00", "..%2Fsecret"],
)
def test_route_ids_are_validated_and_errors_are_generic(
    client: TestClient, tmp_path: Path, identifier: str
) -> None:
    for route in (
        f"/api/datasets/{identifier}",
        f"/api/artifacts/{identifier}/html",
        f"/api/artifacts/{identifier}/json",
    ):
        response = client.get(route)
        assert response.status_code in {400, 404, 422}, (route, response.text)
        assert_sanitized(response, tmp_path, identifier)


@pytest.mark.parametrize(
    "dataset_id", ["../secret.csv", "A" * 32, "a" * 31, 1, None, {"path": "private.csv"}]
)
def test_chart_body_rejects_invalid_id_without_echoing_input(
    client: TestClient, tmp_path: Path, dataset_id: Any
) -> None:
    response = client.post("/api/charts", json={"dataset_id": dataset_id, "request": {}})
    assert response.status_code == 422, response.text
    assert_sanitized(response, tmp_path, "private.csv", "../secret.csv")


def test_artifact_files_alone_do_not_grant_access_and_traversal_is_blocked(
    client: TestClient, tmp_path: Path
) -> None:
    artifact_id = "b" * 32
    artifacts = tmp_path / "workbench" / "artifacts"
    secret = "agentviz-unregistered-secret-marker"
    (artifacts / f"{artifact_id}.json").write_text(json.dumps({"secret": secret}), encoding="utf-8")
    (artifacts / f"{artifact_id}.html").write_text(secret, encoding="utf-8")
    (tmp_path / "private.csv").write_text(secret, encoding="utf-8")

    for route in (
        f"/api/artifacts/{artifact_id}/json",
        f"/api/artifacts/{artifact_id}/html",
        f"/api/artifacts/{artifact_id}/csv",
        "/api/artifacts/%2e%2e/private.csv",
        "/api/artifacts/..%2f..%2fprivate.csv/html",
        "/api/artifacts/%252e%252e/private.csv",
        "/static/..%2f..%2fprivate.csv",
        "/static/..%5c..%5cprivate.csv",
    ):
        response = client.get(route)
        assert response.status_code in {400, 404, 422}, (route, response.text)
        assert_sanitized(response, tmp_path, secret)


def test_success_responses_use_registered_urls_and_omit_filesystem_paths(
    client: TestClient, tmp_path: Path
) -> None:
    profile = upload(client)
    assert profile.status_code == 201, profile.text
    dataset_id = profile.json()["dataset_id"]
    chart = client.post(
        "/api/charts",
        json={"dataset_id": dataset_id, "request": {"chart_type": "bar", "x": "category"}},
    )
    assert chart.status_code == 201, chart.text
    result = chart.json()
    assert re.fullmatch(r"[0-9a-f]{32}", result["chart_id"])
    assert result["html_url"] == f"/api/artifacts/{result['chart_id']}/html"
    assert result["json_url"] == f"/api/artifacts/{result['chart_id']}/json"

    responses = [
        profile,
        client.get("/api/datasets"),
        client.get(f"/api/datasets/{dataset_id}"),
        chart,
        client.get(result["json_url"]),
    ]
    for response in responses:
        assert response.is_success, response.text
        assert response.headers["content-type"].startswith("application/json")
        assert_sanitized(response, tmp_path)
        assert_no_local_path_fields(response.json())
    assert responses[-1].json() == result["figure"]
    html = client.get(result["html_url"])
    assert html.status_code == 200
    assert html.headers["content-type"].startswith("text/html")
    assert_sanitized(html, tmp_path)


def test_parser_and_validation_errors_do_not_echo_path_inputs(
    client: TestClient, tmp_path: Path
) -> None:
    private_path = str(tmp_path / "secret-dataset.csv")
    registered = upload(client)
    assert registered.status_code == 201, registered.text
    dataset_id = registered.json()["dataset_id"]
    bad_requests = [
        {"dataset_id": dataset_id, "path": private_path},
        {"dataset_id": dataset_id, "request": {"unknown": private_path}},
        {"dataset_id": dataset_id, "request": {"x": private_path}},
        {"dataset_id": dataset_id, "request": {"filters": [{"column": "category", "op": private_path}]}},
    ]
    for body in bad_requests:
        response = client.post("/api/charts", json=body)
        assert response.status_code in {400, 422}, response.text
        assert_sanitized(response, tmp_path, "secret-dataset.csv")

    malformed = upload(client, "secret-dataset.csv", b"column,value\n\xff\x00,1\n")
    assert malformed.status_code == 400, malformed.text
    assert_sanitized(malformed, tmp_path, "secret-dataset.csv")
    assert len(client.get("/api/datasets").json()) == 1
    assert len(list((tmp_path / "workbench" / "uploads").iterdir())) == 1


def test_hostile_csv_labels_and_title_are_data_in_figure_and_html(
    client: TestClient,
) -> None:
    header = "<img src=x onerror=alert(38)>"
    label = "</script><script>globalThis.agentvizSecurityProbe=38</script>"
    series = "<svg onload=alert(38)>"
    title = label + header
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow([header, "value", "series"])
    writer.writerow([label, 2, series])
    registered = upload(client, data=buffer.getvalue().encode())
    assert registered.status_code == 201, registered.text
    assert registered.headers["content-type"].startswith("application/json")
    assert registered.json()["preview"][0][header] == label

    chart = client.post(
        "/api/charts",
        json={
            "dataset_id": registered.json()["dataset_id"],
            "request": {
                "chart_type": "bar", "x": header, "y": "value", "color": "series", "title": title
            },
        },
    )
    assert chart.status_code == 201, chart.text
    figure = chart.json()["figure"]
    serialized = json.dumps(figure)
    for markup in ("<script>", "</script>", "<img", "<svg"):
        assert markup not in serialized
    for escaped in ("&lt;script&gt;", "&lt;img", "&lt;svg"):
        assert escaped in serialized

    artifact_json = client.get(chart.json()["json_url"])
    assert artifact_json.status_code == 200
    assert artifact_json.json() == figure
    artifact_html = client.get(chart.json()["html_url"])
    assert artifact_html.status_code == 200
    assert label not in artifact_html.text
    assert title not in artifact_html.text
