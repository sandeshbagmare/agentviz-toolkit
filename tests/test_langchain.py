"""Provider-free tests for the optional LangChain tool boundary."""

from __future__ import annotations

import asyncio
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agentviz.integrations.langchain import create_visualization_tools

langchain_tools = pytest.importorskip("langchain_core.tools")


@pytest.fixture
def visualizer(tmp_path: Path):
    from agentviz.engine import Visualizer

    source = tmp_path / "private-sales.csv"
    source.write_text("region,sales\nNorth,10\nSouth,20\nNorth,30\nSouth,40\n")
    instance = Visualizer(output_dir=tmp_path / "artifacts")
    instance.register(source, dataset_id="sales")
    return instance


def tools_by_name(visualizer):
    return {tool.name: tool for tool in create_visualization_tools(visualizer)}


def test_factory_exposes_only_registered_dataset_tool_schemas():
    tools = create_visualization_tools(object())
    assert [tool.name for tool in tools] == [
        "list_datasets",
        "inspect_dataset",
        "visualize_dataset",
    ]
    expected = [set(), {"dataset_id"}, {"dataset_id", "request"}]
    for tool, properties in zip(tools, expected, strict=True):
        assert isinstance(tool, langchain_tools.BaseTool)
        schema = tool.get_input_schema().model_json_schema()
        assert set(schema["properties"]) == properties
        assert schema.get("additionalProperties") is False
        assert set(schema.get("required", [])) == properties


def test_list_returns_only_compact_dataset_metadata(visualizer):
    payload = json.loads(tools_by_name(visualizer)["list_datasets"].invoke({}))
    assert payload == [{"dataset_id": "sales", "row_count": 4, "column_count": 2}]


def test_inspect_returns_column_metadata_without_raw_preview(visualizer):
    payload = json.loads(
        tools_by_name(visualizer)["inspect_dataset"].invoke({"dataset_id": "sales"})
    )
    assert payload["dataset_id"] == "sales"
    assert payload["row_count"] == 4
    assert [column["name"] for column in payload["columns"]] == ["region", "sales"]
    assert payload["columns"][1]["kind"] == "numeric"
    assert "preview" not in payload
    assert "North" not in json.dumps(payload)
    assert "path" not in payload


def test_inspect_bounds_wide_profiles_and_discloses_truncation(tmp_path: Path):
    from agentviz.engine import Visualizer

    source = tmp_path / "wide.csv"
    with source.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([f"c{index}" for index in range(55)])
        writer.writerow(range(55))
    visualizer = Visualizer(output_dir=tmp_path / "artifacts")
    visualizer.register(source, dataset_id="wide")
    payload = json.loads(
        tools_by_name(visualizer)["inspect_dataset"].invoke({"dataset_id": "wide"})
    )
    assert len(payload["columns"]) == 50
    assert payload["column_count"] == 55
    assert any("50" in warning and "55" in warning for warning in payload["warnings"])
    assert "preview" not in payload


def test_visualize_returns_metadata_and_existing_artifacts(visualizer):
    content = tools_by_name(visualizer)["visualize_dataset"].invoke(
        {
            "dataset_id": "sales",
            "request": {"chart_type": "bar", "x": "region", "y": "sales", "aggregation": "sum"},
        }
    )
    payload = json.loads(content)
    assert payload["chart_type"] == "bar"
    assert payload["source_rows"] == 4
    assert payload["filtered_rows"] == 4
    assert payload["plotted_rows"] == 2
    assert payload["strategy"]
    assert Path(payload["html_path"]).is_file()
    assert Path(payload["json_path"]).is_file()
    assert "figure" not in payload
    assert "rows" not in payload
    assert "<html" not in content.lower()


@pytest.mark.parametrize(
    "tool_name,arguments",
    [
        ("list_datasets", {"path": "/private/must-not-be-exposed.csv"}),
        ("inspect_dataset", {}),
        ("inspect_dataset", {"dataset_id": 7}),
        ("visualize_dataset", {"dataset_id": "sales", "request": "invalid"}),
        ("visualize_dataset", {"dataset_id": "sales", "request": {}, "path": "/private/secret"}),
    ],
)
def test_malformed_tool_arguments_return_sanitized_recoverable_json(
    visualizer, tool_name, arguments
):
    content = tools_by_name(visualizer)[tool_name].invoke(arguments)
    payload = json.loads(content)
    assert payload["error"]["code"] == "invalid_arguments"
    assert payload["error"]["message"]
    assert "/private" not in content
    assert "Traceback" not in content


@pytest.mark.parametrize("tool_name", ["inspect_dataset", "visualize_dataset"])
def test_unknown_ids_do_not_register_paths_or_leak_them(visualizer, tool_name):
    arguments = {"dataset_id": "/private/secret.csv"}
    if tool_name == "visualize_dataset":
        arguments["request"] = {}
    content = tools_by_name(visualizer)[tool_name].invoke(arguments)
    payload = json.loads(content)
    assert payload["error"]["code"] == "unknown_dataset"
    assert "list_datasets" in payload["error"]["message"]
    assert "/private" not in content
    assert len(visualizer.datasets()) == 1


@pytest.mark.parametrize(
    "chart_request",
    [
        {"python": "/private/secret.py"},
        {"chart_type": "bar", "x": "/private/nonexistent-column"},
        {"max_points": 1},
    ],
)
def test_invalid_chart_requests_return_repair_guidance_without_input_echo(
    visualizer, chart_request
):
    content = tools_by_name(visualizer)["visualize_dataset"].invoke(
        {"dataset_id": "sales", "request": chart_request}
    )
    payload = json.loads(content)
    assert payload["error"]["code"] == "invalid_chart_request"
    assert "inspect_dataset" in payload["error"]["message"]
    assert "/private" not in content


def test_unexpected_execution_errors_do_not_expose_paths(visualizer, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("backend failed opening /private/secret.csv")

    monkeypatch.setattr(visualizer, "profile", fail)
    content = tools_by_name(visualizer)["inspect_dataset"].invoke({"dataset_id": "sales"})
    payload = json.loads(content)
    assert payload["error"]["code"] == "visualization_failed"
    assert "/private" not in content
    assert "RuntimeError" not in content


def test_tool_call_record_produces_correlated_json_message(visualizer):
    result = tools_by_name(visualizer)["inspect_dataset"].invoke(
        {
            "name": "inspect_dataset",
            "args": {"dataset_id": "sales"},
            "id": "inspect-call",
            "type": "tool_call",
        }
    )
    assert result.tool_call_id == "inspect-call"
    assert json.loads(result.content)["dataset_id"] == "sales"


def test_tools_support_async_invocation_without_provider_keys(visualizer):
    tool = tools_by_name(visualizer)["list_datasets"]
    payload = json.loads(asyncio.run(tool.ainvoke({})))
    assert payload[0]["dataset_id"] == "sales"


def test_tools_execute_in_a_compiled_langgraph_without_a_model(visualizer):
    graph_api = pytest.importorskip("langgraph.graph")
    prebuilt = pytest.importorskip("langgraph.prebuilt")
    from langchain_core.messages import AIMessage

    builder = graph_api.StateGraph(graph_api.MessagesState)
    builder.add_node(
        "tools", prebuilt.ToolNode(create_visualization_tools(visualizer), handle_tool_errors=False)
    )
    builder.add_edge(graph_api.START, "tools")
    builder.add_edge("tools", graph_api.END)
    graph = builder.compile()
    result = graph.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {"name": "list_datasets", "args": {}, "id": "list"},
                        {
                            "name": "inspect_dataset",
                            "args": {"dataset_id": "sales"},
                            "id": "inspect",
                        },
                        {
                            "name": "visualize_dataset",
                            "args": {
                                "dataset_id": "sales",
                                "request": {
                                    "chart_type": "bar",
                                    "x": "region",
                                    "aggregation": "count",
                                },
                            },
                            "id": "chart",
                        },
                    ],
                )
            ]
        }
    )
    messages = {message.tool_call_id: message for message in result["messages"][1:]}
    assert set(messages) == {"list", "inspect", "chart"}
    assert json.loads(messages["list"].content)[0]["dataset_id"] == "sales"
    assert "preview" not in json.loads(messages["inspect"].content)
    payload = json.loads(messages["chart"].content)
    assert payload["source_rows"] == 4
    assert payload["plotted_rows"] == 2
    assert Path(payload["html_path"]).is_file()
    assert "figure" not in payload


def test_optional_dependency_import_is_lazy_and_missing_extra_is_actionable():
    script = """
import builtins
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name == 'langchain_core' or name.startswith('langchain_core.'):
        raise ModuleNotFoundError('blocked optional package', name='langchain_core')
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
from agentviz.integrations import create_visualization_tools
try:
    create_visualization_tools(object())
except ImportError as error:
    assert 'agents' in str(error)
else:
    raise AssertionError('Factory did not explain missing optional dependency')
"""
    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, env=environment
    )
    assert result.returncode == 0, result.stderr
