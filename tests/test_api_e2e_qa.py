"""Independent HTTP upload-to-artifact checks against real DuckDB and Plotly."""

from __future__ import annotations

import re
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from agentviz.server import create_app

CSV = (
    b"date,category,segment,value,quantity\n"
    b"2026-01-01,A,North,2,1\n"
    b"2026-01-01,A,South,4,2\n"
    b"2026-01-02,B,North,6,3\n"
    b"2026-01-02,B,South,8,4\n"
    b"2026-01-03,C,North,10,5\n"
    b"2026-01-03,C,South,12,6\n"
    b"2026-01-04,D,North,14,7\n"
    b"2026-01-04,D,South,16,8\n"
)
EXPECTED_SUMS = {"A": 6, "B": 14, "C": 22, "D": 30}
CHART_CASES = [
    ("auto", {"x": "date", "y": "value"}, None),
    ("bar", {"x": "category", "y": "value", "aggregation": "sum"}, 4),
    ("line", {"x": "date", "y": "value", "aggregation": "sum"}, 4),
    ("scatter", {"x": "quantity", "y": "value"}, 8),
    ("histogram", {"x": "quantity", "bins": 4}, 4),
    ("heatmap", {"x": "category", "y": "segment", "aggregation": "count"}, 8),
    ("box", {"x": "category", "y": "value"}, 8),
    ("pie", {"x": "category", "y": "value", "aggregation": "sum"}, 4),
]


class AssetLinks(HTMLParser):
    """Collect browser dependencies without depending on template whitespace."""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[str] = []
        self.stylesheets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "script" and attributes.get("src"):
            self.scripts.append(str(attributes["src"]))
        if tag == "link" and attributes.get("rel") == "stylesheet":
            self.stylesheets.append(str(attributes["href"]))


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(
        create_app(data_dir=tmp_path / "workbench"), base_url="http://127.0.0.1:8000"
    ) as test_client:
        yield test_client


def upload(client: TestClient, contents: bytes = CSV) -> dict[str, Any]:
    response = client.post(
        "/api/datasets",
        files={"file": ("observations.csv", contents, "text/csv")},
        headers={"origin": "http://127.0.0.1:8000", "sec-fetch-site": "same-origin"},
    )
    assert response.is_success, response.text
    return response.json()


def chart(
    client: TestClient, dataset_id: str, request: dict[str, Any]
) -> dict[str, Any]:
    response = client.post(
        "/api/charts",
        json={"dataset_id": dataset_id, "request": request},
        headers={"origin": "http://127.0.0.1:8000", "sec-fetch-site": "same-origin"},
    )
    assert response.is_success, response.text
    return response.json()


def assert_artifacts(client: TestClient, result: dict[str, Any]) -> None:
    assert re.fullmatch(r"[0-9a-f]{32}", result["chart_id"])
    assert "html_path" not in result and "json_path" not in result
    for kind in ("html", "json"):
        url = result[f"{kind}_url"]
        parsed = urlsplit(url)
        assert parsed.scheme in ("", "http")
        assert parsed.netloc in ("", "127.0.0.1:8000")
        assert parsed.path == f"/api/artifacts/{result['chart_id']}/{kind}"
        response = client.get(url)
        assert response.status_code == 200, response.text
        if kind == "json":
            assert "json" in response.headers["content-type"]
            assert response.json() == result["figure"]
        else:
            assert "text/html" in response.headers["content-type"]
            assert "plotly.js" in response.text.lower()
            links = AssetLinks()
            links.feed(response.text)
            assert not links.scripts, "downloaded HTML must embed its Plotly runtime"
            for label, key in (
                ("Source rows", "source_rows"),
                ("Filtered rows", "filtered_rows"),
                ("Plotted rows", "plotted_rows"),
            ):
                assert re.search(rf"{label}:\s*{result[key]:,}(?!\d)", response.text)
            assert "strategy" in response.text.lower()


def test_upload_list_and_profile_are_the_same_dataset(
    client: TestClient, tmp_path: Path
) -> None:
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/datasets").json() == []
    profile = upload(client)
    assert profile["row_count"] == 8
    assert profile["dataset_id"]
    assert {column["name"] for column in profile["columns"]} == {
        "date", "category", "segment", "value", "quantity"
    }
    assert 0 < len(profile["preview"]) <= 5
    assert profile["preview"][0]["category"] == "A"
    assert "path" not in profile
    listed = client.get("/api/datasets")
    assert listed.status_code == 200
    assert listed.json() == [profile]
    inspected = client.get(f"/api/datasets/{profile['dataset_id']}")
    assert inspected.status_code == 200
    assert inspected.json() == profile
    assert str(tmp_path) not in inspected.text


@pytest.mark.parametrize(("chart_type", "options", "plotted_rows"), CHART_CASES)
def test_every_chart_type_completes_upload_to_download(
    client: TestClient,
    chart_type: str,
    options: dict[str, Any],
    plotted_rows: int | None,
) -> None:
    profile = upload(client)
    result = chart(client, profile["dataset_id"], {"chart_type": chart_type, **options})
    assert result["chart_type"] in {case[0] for case in CHART_CASES} - {"auto"}
    if chart_type != "auto":
        assert result["chart_type"] == chart_type
    assert result["source_rows"] == result["filtered_rows"] == 8
    assert 0 < result["plotted_rows"] <= 2000
    if plotted_rows is not None:
        assert result["plotted_rows"] == plotted_rows
    assert isinstance(result["strategy"], str) and result["strategy"].strip()
    assert isinstance(result["warnings"], list)
    figure = result["figure"]
    assert isinstance(figure["layout"], dict)
    assert figure["data"]
    traces = figure["data"]
    if chart_type in {"bar", "pie"}:
        labels = "labels" if chart_type == "pie" else "x"
        values = "values" if chart_type == "pie" else "y"
        actual = {
            label: value
            for trace in traces
            for label, value in zip(trace[labels], trace[values], strict=True)
        }
        assert actual == EXPECTED_SUMS
    elif chart_type == "line":
        assert sorted(value for trace in traces for value in trace["y"]) == [6, 14, 22, 30]
        assert all("lines" in trace.get("mode", "") for trace in traces)
    elif chart_type == "scatter":
        points = {
            (x, y)
            for trace in traces
            for x, y in zip(trace["x"], trace["y"], strict=True)
        }
        assert points == {(value, 2 * value) for value in range(1, 9)}
    elif chart_type == "histogram":
        assert [value for trace in traces for value in trace["y"]] == [2, 2, 2, 2]
    elif chart_type == "heatmap":
        assert traces[0]["type"] == "heatmap"
        assert sum(sum(cell or 0 for cell in row) for row in traces[0]["z"]) == 8
    elif chart_type == "box":
        assert all(trace["type"] == "box" for trace in traces)
        assert sorted(value for trace in traces for value in trace["y"]) == list(range(2, 17, 2))
    assert_artifacts(client, result)


def test_filtered_counts_and_group_values_survive_artifact_download(client: TestClient) -> None:
    profile = upload(client)
    result = chart(client, profile["dataset_id"], {
        "chart_type": "bar", "x": "category", "y": "value", "aggregation": "sum",
        "filters": [{"column": "segment", "op": "eq", "value": "North"}],
    })
    assert (result["source_rows"], result["filtered_rows"], result["plotted_rows"]) == (8, 4, 4)
    trace = result["figure"]["data"][0]
    assert dict(zip(trace["x"], trace["y"], strict=True)) == {"A": 2, "B": 6, "C": 10, "D": 14}
    assert_artifacts(client, result)


def test_scatter_http_payload_is_bounded_and_keeps_real_points(client: TestClient) -> None:
    contents = ("x,y\n" + "".join(f"{value},{value * 3}\n" for value in range(80))).encode()
    profile = upload(client, contents)
    request = {"chart_type": "scatter", "x": "x", "y": "y", "max_points": 20}
    result = chart(client, profile["dataset_id"], request)
    assert (result["source_rows"], result["filtered_rows"], result["plotted_rows"]) == (80, 80, 20)
    traces = result["figure"]["data"]
    points = [
        (x, y)
        for trace in traces
        for x, y in zip(trace["x"], trace["y"], strict=True)
    ]
    assert len(points) == 20
    assert all(0 <= x < 80 and y == x * 3 for x, y in points)
    assert result["warnings"] or "sampl" in result["strategy"].lower()
    repeated = chart(client, profile["dataset_id"], request)
    assert repeated["figure"]["data"] == traces
    assert_artifacts(client, result)


def test_bar_top_k_reports_group_count_and_discloses_truncation(client: TestClient) -> None:
    profile = upload(client)
    result = chart(client, profile["dataset_id"], {
        "chart_type": "bar", "x": "category", "y": "value", "aggregation": "sum", "top_k": 2,
    })
    assert (result["source_rows"], result["filtered_rows"], result["plotted_rows"]) == (8, 8, 2)
    assert result["warnings"]
    assert sum(len(trace["x"]) for trace in result["figure"]["data"]) == 2
    assert_artifacts(client, result)


def test_same_filename_uploads_keep_distinct_ids_data_and_artifacts(client: TestClient) -> None:
    first = upload(client)
    first_result = chart(client, first["dataset_id"], {
        "chart_type": "bar", "x": "category", "y": "value", "aggregation": "sum",
    })
    second = upload(client, b"category,value\nOnlySecond,100\nOnlySecond,200\n")
    assert second["dataset_id"] != first["dataset_id"]
    profiles = client.get("/api/datasets").json()
    assert {profile["dataset_id"]: profile["row_count"] for profile in profiles} == {
        first["dataset_id"]: 8, second["dataset_id"]: 2,
    }
    assert client.get(f"/api/datasets/{first['dataset_id']}").json() == first
    second_result = chart(client, second["dataset_id"], {
        "chart_type": "bar", "x": "category", "y": "value", "aggregation": "sum",
    })
    assert first_result["chart_id"] != second_result["chart_id"]
    assert second_result["source_rows"] == 2
    trace = second_result["figure"]["data"][0]
    assert dict(zip(trace["x"], trace["y"], strict=True)) == {"OnlySecond": 300}
    assert client.get(first_result["json_url"]).json() == first_result["figure"]
    repeated = chart(client, first["dataset_id"], {
        "chart_type": "bar", "x": "category", "y": "value", "aggregation": "sum",
    })
    trace = repeated["figure"]["data"][0]
    assert repeated["source_rows"] == 8
    assert dict(zip(trace["x"], trace["y"], strict=True)) == EXPECTED_SUMS


def test_independent_app_registries_do_not_share_datasets_or_artifacts(
    client: TestClient, tmp_path: Path
) -> None:
    profile = upload(client)
    result = chart(client, profile["dataset_id"], {"chart_type": "histogram", "x": "value"})
    with TestClient(
        create_app(data_dir=tmp_path / "other-workbench"), base_url="http://127.0.0.1:8000"
    ) as other:
        assert other.get("/api/datasets").json() == []
        assert other.get(f"/api/datasets/{profile['dataset_id']}").status_code == 404
        response = other.post(
            "/api/charts", json={"dataset_id": profile["dataset_id"], "request": {}}
        )
        assert response.status_code == 404
        assert other.get(result["html_url"]).status_code == 404
        assert other.get(result["json_url"]).status_code == 404


def test_browser_shell_serves_only_local_javascript_and_styles(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    links = AssetLinks()
    links.feed(response.text)
    assert "/static/plotly.min.js" in links.scripts
    assert any(script != "/static/plotly.min.js" for script in links.scripts)
    assert links.stylesheets
    for url in [*links.scripts, *links.stylesheets]:
        parsed = urlsplit(url)
        assert not parsed.scheme and not parsed.netloc
        assert parsed.path.startswith("/static/")
        asset = client.get(url)
        assert asset.status_code == 200, url
        assert asset.content
        expected_type = "css" if url in links.stylesheets else "javascript"
        assert expected_type in asset.headers["content-type"]
        assert "access-control-allow-origin" not in asset.headers
        if url == "/static/plotly.min.js":
            assert "plotly.js" in asset.text[:500].lower()
