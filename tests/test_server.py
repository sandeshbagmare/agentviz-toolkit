"""Local workbench boundaries exercised with real uploads and chart artifacts."""

from __future__ import annotations

import importlib
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

CSV = b"category,value\nA,2\nA,4\nB,9\n"


def make_client(tmp_path: Path, *, max_upload_mb: int = 1) -> TestClient:
    create_app = importlib.import_module("agentviz.server").create_app
    return TestClient(
        create_app(data_dir=tmp_path / "workbench", max_upload_mb=max_upload_mb),
        base_url="http://127.0.0.1:8000",
    )


def upload(client: TestClient, filename: str = "example.csv"):
    return client.post("/api/datasets", files={"file": (filename, CSV, "text/csv")})


def test_upload_profile_and_listing_never_expose_local_paths(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        assert client.get("/api/datasets").json() == []
        response = upload(client)
        assert response.status_code == 201, response.text
        profile = response.json()
        assert re.fullmatch(r"[0-9a-f]{32}", profile["dataset_id"])
        assert profile["row_count"] == 3
        assert {column["name"] for column in profile["columns"]} == {"category", "value"}
        assert "path" not in profile
        assert str(tmp_path) not in response.text
        assert client.get(f"/api/datasets/{profile['dataset_id']}").json() == profile
        assert client.get("/api/datasets").json() == [profile]


def test_filename_is_never_a_destination_path(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = upload(client, "../../outside.CSV")
        assert response.status_code == 201, response.text
        stored = list((tmp_path / "workbench" / "uploads").iterdir())
        assert len(stored) == 1
        assert re.fullmatch(r"[0-9a-f]{32}\.csv", stored[0].name)
        assert stored[0].read_bytes() == CSV
        assert not (tmp_path / "outside.CSV").exists()


def test_chart_round_trip_returns_urls_and_registered_artifacts(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        dataset_id = upload(client).json()["dataset_id"]
        response = client.post(
            "/api/charts",
            json={
                "dataset_id": dataset_id,
                "request": {"chart_type": "bar", "x": "category", "y": "value"},
            },
        )
        assert response.status_code == 201, response.text
        result = response.json()
        assert result["source_rows"] == result["filtered_rows"] == 3
        assert result["plotted_rows"] == 2
        assert result["figure"]["data"]
        assert "html_path" not in result and "json_path" not in result
        assert str(tmp_path) not in response.text
        assert result["html_url"] == f"/api/artifacts/{result['chart_id']}/html"
        assert result["json_url"] == f"/api/artifacts/{result['chart_id']}/json"
        html = client.get(result["html_url"])
        assert html.status_code == 200
        assert "text/html" in html.headers["content-type"]
        assert "plotly" in html.text.lower()
        assert client.get(result["json_url"]).json() == result["figure"]


@pytest.mark.parametrize(
    ("filename", "media_type"),
    [
        ("data.exe", "application/octet-stream"),
        ("data.csv.exe", "text/csv"),
        ("data", "text/csv"),
        ("data.csv", "text/html"),
    ],
)
def test_upload_rejects_unvalidated_file_types(
    tmp_path: Path, filename: str, media_type: str
) -> None:
    with make_client(tmp_path) as client:
        response = client.post("/api/datasets", files={"file": (filename, CSV, media_type)})
        assert response.status_code == 415
        assert client.get("/api/datasets").json() == []
        assert not list((tmp_path / "workbench" / "uploads").iterdir())


def test_oversized_file_is_removed_and_never_registered(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/datasets", files={"file": ("large.csv", b"x" * (1024 * 1024 + 1), "text/csv")}
        )
        assert response.status_code == 413
        assert client.get("/api/datasets").json() == []
        assert not list((tmp_path / "workbench" / "uploads").iterdir())


def test_file_at_exact_upload_limit_is_accepted(tmp_path: Path) -> None:
    csv = b"v\n" + b"1\n" * 524287
    assert len(csv) == 1024 * 1024
    with make_client(tmp_path) as client:
        response = client.post("/api/datasets", files={"file": ("exact.csv", csv, "text/csv")})
        assert response.status_code == 201, response.text
        assert response.json()["row_count"] == 524287


def test_streamed_request_cannot_bypass_size_limit_without_content_length(tmp_path: Path) -> None:
    boundary = "agentviz-boundary"
    prefix = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
        'filename="large.csv"\r\nContent-Type: text/csv\r\n\r\n'
    ).encode()
    chunks = iter([prefix, *([b"x" * 65536] * 18), f"\r\n--{boundary}--\r\n".encode()])
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/datasets",
            content=chunks,
            headers={"content-type": f"multipart/form-data; boundary={boundary}"},
        )
        assert response.status_code == 413, response.text
        assert not list((tmp_path / "workbench" / "uploads").iterdir())


def test_declared_oversize_is_rejected_before_body_consumption(tmp_path: Path) -> None:
    def body():
        raise AssertionError("oversized request body should not be consumed")
        yield b"unreachable"

    with make_client(tmp_path) as client:
        response = client.post(
            "/api/datasets",
            content=body(),
            headers={"content-length": str(2 * 1024 * 1024), "content-type": "multipart/form-data"},
        )
        assert response.status_code == 413


@pytest.mark.parametrize(
    "headers",
    [
        {"origin": "https://evil.example"},
        {"origin": "null"},
        {"origin": "http://127.0.0.1:9000"},
        {"origin": "http://127.0.0.1:8000.evil.example"},
        {"origin": "http://user@127.0.0.1:8000"},
        {"origin": "http://127.0.0.1:8000/path"},
        {"host": "evil.example"},
        {"host": "localhost.evil.example"},
        {"host": "127.0.0.1.evil.example"},
        {"sec-fetch-site": "cross-site"},
        {"referer": "https://evil.example/page"},
    ],
)
def test_foreign_browser_requests_cannot_mutate(tmp_path: Path, headers: dict[str, str]) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/datasets", files={"file": ("data.csv", CSV, "text/csv")}, headers=headers
        )
        assert response.status_code == 403
        assert "access-control-allow-origin" not in response.headers
        assert client.get("/api/datasets").json() == []


def test_same_origin_browser_upload_is_allowed(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/datasets",
            files={"file": ("data.csv", CSV, "text/csv")},
            headers={"origin": "http://127.0.0.1:8000", "sec-fetch-site": "same-origin"},
        )
        assert response.status_code == 201, response.text


def test_upload_rejects_extra_fields_and_multiple_files(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/datasets",
            data={"path": "private.csv"},
            files={"file": ("data.csv", CSV, "text/csv")},
        )
        assert response.status_code == 400
        response = client.post(
            "/api/datasets", files=[("file", ("a.csv", CSV)), ("file", ("b.csv", CSV))]
        )
        assert response.status_code == 400
        assert client.get("/api/datasets").json() == []


def test_no_route_accepts_arbitrary_paths_and_errors_do_not_echo_input(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        private_path = str(tmp_path / "private-secret.csv")
        response = client.post("/api/charts", json={"dataset_id": "0" * 32, "path": private_path})
        assert response.status_code == 422
        assert private_path not in response.text
        response = client.post("/api/datasets", json={"path": private_path})
        assert response.status_code == 400
        assert private_path not in response.text
        assert client.get("/api/datasets/not-an-id").status_code == 404
        assert client.get(f"/api/datasets/{'0' * 32}").status_code == 404
        response = client.post("/api/charts", json={"dataset_id": "0" * 32, "request": {}})
        assert response.status_code == 404


def test_parse_errors_are_sanitized_and_failed_upload_is_removed(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.post(
            "/api/datasets", files={"file": ("private-secret.csv", b"a,b\n\xff\x00\n", "text/csv")}
        )
        assert response.status_code == 400
        assert str(tmp_path) not in response.text
        assert "private-secret" not in response.text
        assert "Traceback" not in response.text
        assert not list((tmp_path / "workbench" / "uploads").iterdir())


def test_artifact_route_requires_registration_not_just_a_file(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        artifact_dir = tmp_path / "workbench" / "artifacts"
        artifact_dir.mkdir(exist_ok=True)
        (artifact_dir / f"{'a' * 32}.json").write_text('{"secret": true}', encoding="utf-8")
        assert client.get(f"/api/artifacts/{'a' * 32}/json").status_code == 404
        assert client.get(f"/api/artifacts/{'a' * 32}/csv").status_code == 404
        assert client.get("/api/artifacts/not-an-id/html").status_code == 404


def test_plotly_javascript_is_served_from_installed_package(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.get("/static/plotly.min.js")
        assert response.status_code == 200
        assert "javascript" in response.headers["content-type"]
        assert "plotly.js" in response.text[:500].lower()
        assert "access-control-allow-origin" not in response.headers


def test_index_serves_local_workbench_and_its_assets(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "/static/plotly.min.js" in response.text
        assert client.get("/static/app.js").status_code == 200
        assert client.get("/static/style.css").status_code == 200


def test_parallel_charts_use_independent_operation_connections(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        dataset_id = upload(client).json()["dataset_id"]

        def chart(_: int):
            return client.post(
                "/api/charts",
                json={"dataset_id": dataset_id, "request": {"chart_type": "bar", "x": "category"}},
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(chart, range(4)))
        assert [response.status_code for response in responses] == [201, 201, 201, 201]
        assert len({response.json()["chart_id"] for response in responses}) == 4
        for response in responses:
            assert client.get(response.json()["json_url"]).status_code == 200


@pytest.mark.parametrize("limit", [0, -1, True, 1.5])
def test_upload_limit_configuration_must_be_positive_integer(tmp_path: Path, limit: int) -> None:
    create_app = importlib.import_module("agentviz.server").create_app
    with pytest.raises(ValueError, match="positive integer"):
        create_app(data_dir=tmp_path, max_upload_mb=limit)
