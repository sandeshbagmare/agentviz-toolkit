"""Independent, provider-free checks of the registered-dataset agent boundary."""

from __future__ import annotations

import asyncio
import csv
import importlib.util
import json
import socket
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from agentviz import Visualizer
from agentviz.integrations import create_visualization_tools

if TYPE_CHECKING:
    from langchain_core.tools import BaseTool
    from langgraph.graph.state import CompiledStateGraph


@pytest.fixture(autouse=True)
def offline_without_provider_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "MISTRAL_API_KEY",
        "GROQ_API_KEY",
        "LANGSMITH_API_KEY",
        "LANGCHAIN_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")

    def unexpected_network(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Agent visualization tests must run without network access")

    original_connect = socket.socket.connect

    def offline_connect(sock: socket.socket, address: Any) -> Any:
        # Windows asyncio implements its internal wakeup pipe using a loopback socket pair.
        if isinstance(address, tuple) and address[0] in {"127.0.0.1", "::1"}:
            return original_connect(sock, address)
        return unexpected_network(sock, address)

    monkeypatch.setattr(socket, "create_connection", unexpected_network)
    monkeypatch.setattr(socket, "getaddrinfo", unexpected_network)
    monkeypatch.setattr(socket.socket, "connect", offline_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", unexpected_network)


@pytest.fixture
def registered(tmp_path: Path) -> Visualizer:
    source = tmp_path / "private-sales.csv"
    source.write_text(
        "region,revenue,note\n"
        "North,10,AGENTVIZ_PRIVATE_ROW\n"
        "North,20,AGENTVIZ_PRIVATE_ROW\n"
        "South,5,AGENTVIZ_PRIVATE_ROW\n"
        "South,15,AGENTVIZ_PRIVATE_ROW\n"
        "West,3,AGENTVIZ_PRIVATE_ROW\n"
        "West,7,AGENTVIZ_PRIVATE_ROW\n",
        encoding="utf-8",
    )
    instance = Visualizer(output_dir=tmp_path / "artifacts", allowed_roots=[tmp_path])
    instance.register(source, dataset_id="sales")
    return instance


@pytest.fixture
def agent_tools(registered: Visualizer) -> dict[str, BaseTool]:
    if importlib.util.find_spec("langchain_core") is None:
        pytest.skip("The optional langchain-core dependency is not installed")
    return {tool.name: tool for tool in create_visualization_tools(registered)}


@pytest.fixture
def compiled_tools(agent_tools: dict[str, BaseTool]) -> CompiledStateGraph:
    if importlib.util.find_spec("langgraph") is None:
        pytest.skip("The optional langgraph dependency is not installed")
    from langgraph.graph import END, START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode

    builder = StateGraph(MessagesState)
    builder.add_node("tools", ToolNode(list(agent_tools.values()), handle_tool_errors=False))
    builder.add_edge(START, "tools")
    builder.add_edge("tools", END)
    return builder.compile()


def assert_safe_error(content: str, code: str) -> None:
    payload = json.loads(content)
    assert isinstance(payload, dict), content
    assert payload["error"]["code"] == code
    assert isinstance(payload["error"]["message"], str)
    assert payload["error"]["message"]
    assert len(content) < 1024
    for secret in ("PRIVATE_INPUT", "AGENTVIZ_PRIVATE_ROW", "private-sales.csv", "Traceback"):
        assert secret not in content


def assert_chart_metadata(content: str, output_dir: Path) -> None:
    payload = json.loads(content)
    assert set(payload) == {
        "chart_id",
        "chart_type",
        "html_path",
        "json_path",
        "source_rows",
        "filtered_rows",
        "plotted_rows",
        "strategy",
        "warnings",
    }
    assert payload["chart_type"] == "bar"
    assert payload["source_rows"] == 6
    assert payload["filtered_rows"] == 6
    assert payload["plotted_rows"] == 2
    assert payload["strategy"]
    assert payload["warnings"]  # Three groups were reduced to the requested top two.
    assert len(content) < 4096
    assert "AGENTVIZ_PRIVATE_ROW" not in content
    assert "<html" not in content.lower()

    html_path = Path(payload["html_path"])
    json_path = Path(payload["json_path"])
    assert html_path.parent == output_dir
    assert json_path.parent == output_dir
    assert html_path.stem == json_path.stem == payload["chart_id"]
    assert html_path.is_file()
    figure = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(figure["data"]) == 1
    assert figure["data"][0]["type"] == "bar"
    assert figure["data"][0]["x"] == ["North", "South"]
    assert figure["data"][0]["y"] == [30, 20]
    assert figure["layout"]["meta"]["plotted_rows"] == 2


def test_public_tool_schemas_only_accept_registered_ids_and_declarative_requests(
    agent_tools: dict[str, BaseTool],
) -> None:
    from langchain_core.tools import BaseTool

    expected_fields = {
        "list_datasets": set(),
        "inspect_dataset": {"dataset_id"},
        "visualize_dataset": {"dataset_id", "request"},
    }
    assert set(agent_tools) == set(expected_fields)
    for name, fields in expected_fields.items():
        tool = agent_tools[name]
        assert isinstance(tool, BaseTool)
        schema = tool.get_input_schema().model_json_schema()
        assert set(schema["properties"]) == fields
        assert set(schema.get("required", [])) == fields
        assert schema["additionalProperties"] is False
        assert tool.description
    assert agent_tools["visualize_dataset"].args["request"]["type"] == "object"


def test_real_tool_lifecycle_returns_metadata_and_correct_aggregated_artifacts(
    registered: Visualizer,
    agent_tools: dict[str, BaseTool],
) -> None:
    listed = agent_tools["list_datasets"].invoke({})
    assert json.loads(listed) == [{"dataset_id": "sales", "row_count": 6, "column_count": 3}]
    inspected = agent_tools["inspect_dataset"].invoke({"dataset_id": "sales"})
    profile = json.loads(inspected)
    assert profile["row_count"] == 6
    assert [column["name"] for column in profile["columns"]] == ["region", "revenue", "note"]
    assert profile["columns"][1]["kind"] == "numeric"
    assert "preview" not in profile
    assert "AGENTVIZ_PRIVATE_ROW" not in listed + inspected
    assert "private-sales.csv" not in listed + inspected
    assert len(inspected) < 4096

    content = agent_tools["visualize_dataset"].invoke(
        {
            "dataset_id": "sales",
            "request": {
                "chart_type": "bar",
                "x": "region",
                "y": "revenue",
                "aggregation": "sum",
                "top_k": 2,
                "max_points": 20,
            },
        }
    )
    assert_chart_metadata(content, registered.output_dir)


@pytest.mark.parametrize(
    "tool_name,arguments",
    [
        ("list_datasets", {"path": "PRIVATE_INPUT.csv"}),
        ("inspect_dataset", {}),
        ("inspect_dataset", {"dataset_id": ""}),
        ("inspect_dataset", {"dataset_id": 123}),
        ("inspect_dataset", {"dataset_id": "sales", "path": "PRIVATE_INPUT.csv"}),
        ("visualize_dataset", {"dataset_id": "sales"}),
        ("visualize_dataset", {"dataset_id": "sales", "request": "PRIVATE_INPUT"}),
        ("visualize_dataset", {"dataset_id": "sales", "request": None}),
        ("visualize_dataset", {"dataset_id": "sales", "request": {}, "code": "PRIVATE_INPUT"}),
    ],
)
def test_malformed_invocations_are_sanitized_and_create_no_artifacts(
    registered: Visualizer,
    agent_tools: dict[str, BaseTool],
    tool_name: str,
    arguments: dict[str, Any],
) -> None:
    content = agent_tools[tool_name].invoke(arguments)
    assert_safe_error(content, "invalid_arguments")
    assert not registered.output_dir.exists()
    assert [dataset.dataset_id for dataset in registered.datasets()] == ["sales"]


@pytest.mark.parametrize(
    "chart_request",
    [
        {"python": "PRIVATE_INPUT"},
        {"sql": "SELECT * FROM read_csv('PRIVATE_INPUT.csv')"},
        {"path": "PRIVATE_INPUT.csv"},
        {"max_points": 19},
        {"max_points": 50001},
        {"x": "PRIVATE_INPUT"},
        {"chart_type": "scatter", "x": "region", "y": "revenue"},
        {"filters": [{"column": "revenue", "op": "raw_sql", "value": "PRIVATE_INPUT"}]},
    ],
)
def test_bad_chart_requests_return_repair_guidance_without_echoing_inputs(
    registered: Visualizer,
    agent_tools: dict[str, BaseTool],
    chart_request: dict[str, Any],
) -> None:
    content = agent_tools["visualize_dataset"].invoke(
        {"dataset_id": "sales", "request": chart_request}
    )
    assert_safe_error(content, "invalid_chart_request")
    assert "inspect_dataset" in json.loads(content)["error"]["message"]
    assert not registered.output_dir.exists()


@pytest.mark.parametrize("tool_name", ["inspect_dataset", "visualize_dataset"])
def test_unknown_and_file_like_ids_never_register_or_open_sources(
    registered: Visualizer,
    agent_tools: dict[str, BaseTool],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    tool_name: str,
) -> None:
    unregistered = tmp_path / "PRIVATE_INPUT.csv"
    unregistered.write_text("secret\nPRIVATE_INPUT\n", encoding="utf-8")
    original = unregistered.read_bytes()

    def forbidden_file_access(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("An unknown dataset ID must never open or register a file")

    # Registration above used real DuckDB; the guard catches any later attempt to open a source.
    monkeypatch.setattr("agentviz.engine.DataSource", forbidden_file_access)
    monkeypatch.setattr(registered, "register", forbidden_file_access)
    for identifier in (
        "PRIVATE_INPUT_DATASET",
        str(unregistered),
        unregistered.as_uri(),
        "../PRIVATE_INPUT.csv",
        r"C:\PRIVATE_INPUT\secret.csv",
        "https://PRIVATE_INPUT.invalid/data.csv",
    ):
        arguments: dict[str, Any] = {"dataset_id": identifier}
        if tool_name == "visualize_dataset":
            arguments["request"] = {}
        content = agent_tools[tool_name].invoke(arguments)
        assert_safe_error(content, "unknown_dataset")
        assert identifier not in content
    assert unregistered.read_bytes() == original
    assert [dataset.dataset_id for dataset in registered.datasets()] == ["sales"]
    assert not registered.output_dir.exists()


def test_real_missing_registered_source_errors_do_not_reveal_local_paths(
    registered: Visualizer,
    agent_tools: dict[str, BaseTool],
    tmp_path: Path,
) -> None:
    (tmp_path / "private-sales.csv").unlink()
    content = agent_tools["visualize_dataset"].invoke({"dataset_id": "sales", "request": {}})
    assert_safe_error(content, "visualization_failed")
    assert str(tmp_path) not in content
    assert not registered.output_dir.exists()


def test_inspection_of_200_columns_is_bounded_without_preview_values(
    registered: Visualizer,
    agent_tools: dict[str, BaseTool],
    tmp_path: Path,
) -> None:
    source = tmp_path / "wide.csv"
    with source.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow([f"column_{index}" for index in range(200)])
        writer.writerow(["AGENTVIZ_PRIVATE_ROW"] * 200)
    registered.register(source, dataset_id="wide")
    content = agent_tools["inspect_dataset"].invoke({"dataset_id": "wide"})
    profile = json.loads(content)
    assert profile["column_count"] == 200
    assert len(profile["columns"]) == 50
    assert any("50" in warning and "200" in warning for warning in profile["warnings"])
    assert "preview" not in profile
    assert "AGENTVIZ_PRIVATE_ROW" not in content


@pytest.mark.parametrize("asynchronous", [False, True], ids=["invoke", "ainvoke"])
def test_compiled_toolnode_runs_real_tools_without_a_provider(
    registered: Visualizer,
    compiled_tools: CompiledStateGraph,
    asynchronous: bool,
) -> None:
    from langchain_core.messages import AIMessage, ToolMessage

    message = AIMessage(
        content="",
        tool_calls=[
            {"name": "list_datasets", "args": {}, "id": "list-call"},
            {"name": "inspect_dataset", "args": {"dataset_id": "sales"}, "id": "inspect-call"},
            {
                "name": "visualize_dataset",
                "args": {
                    "dataset_id": "sales",
                    "request": {
                        "chart_type": "bar",
                        "x": "region",
                        "y": "revenue",
                        "aggregation": "sum",
                        "top_k": 2,
                        "max_points": 20,
                    },
                },
                "id": "chart-call",
            },
        ],
    )
    initial = {"messages": [message]}
    state = (
        asyncio.run(compiled_tools.ainvoke(initial))
        if asynchronous
        else compiled_tools.invoke(initial)
    )
    responses = state["messages"][1:]
    assert len(responses) == 3
    assert all(isinstance(response, ToolMessage) for response in responses)
    by_id = {response.tool_call_id: response for response in responses}
    assert set(by_id) == {"list-call", "inspect-call", "chart-call"}
    assert json.loads(by_id["list-call"].content) == [
        {"dataset_id": "sales", "row_count": 6, "column_count": 3}
    ]
    inspected = json.loads(by_id["inspect-call"].content)
    assert inspected["dataset_id"] == "sales"
    assert "preview" not in inspected
    assert "AGENTVIZ_PRIVATE_ROW" not in by_id["inspect-call"].content
    assert_chart_metadata(by_id["chart-call"].content, registered.output_dir)


def test_compiled_toolnode_returns_sanitized_errors_and_remains_usable(
    registered: Visualizer,
    compiled_tools: CompiledStateGraph,
) -> None:
    from langchain_core.messages import AIMessage, ToolMessage

    state = compiled_tools.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "inspect_dataset",
                            "args": {"dataset_id": "../PRIVATE_INPUT.csv"},
                            "id": "unknown-call",
                        },
                        {
                            "name": "visualize_dataset",
                            "args": {"dataset_id": "sales", "request": None},
                            "id": "argument-call",
                        },
                        {
                            "name": "visualize_dataset",
                            "args": {
                                "dataset_id": "sales",
                                "request": {"python": "PRIVATE_INPUT"},
                            },
                            "id": "request-call",
                        },
                        {
                            "name": "list_datasets",
                            "args": {"path": "PRIVATE_INPUT.csv"},
                            "id": "list-argument-call",
                        },
                        {
                            "name": "inspect_dataset",
                            "args": {"dataset_id": "sales"},
                            "id": "valid-call",
                        },
                    ],
                )
            ]
        }
    )
    responses = state["messages"][1:]
    assert len(responses) == 5
    assert all(isinstance(response, ToolMessage) for response in responses)
    by_id = {response.tool_call_id: response for response in responses}
    for call_id, code in {
        "unknown-call": "unknown_dataset",
        "argument-call": "invalid_arguments",
        "request-call": "invalid_chart_request",
        "list-argument-call": "invalid_arguments",
    }.items():
        assert_safe_error(by_id[call_id].content, code)
    assert json.loads(by_id["valid-call"].content)["dataset_id"] == "sales"
    assert [dataset.dataset_id for dataset in registered.datasets()] == ["sales"]
    assert not registered.output_dir.exists()
