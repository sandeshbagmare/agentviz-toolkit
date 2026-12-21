"""Run real visualization tools in a compiled LangGraph, without an LLM.

Install the optional ``agents`` extra, then run from the repository root::

    python examples/langgraph_tool.py --output artifacts/langgraph

The graph is START -> tools -> END. A hand-authored AIMessage supplies three
tool calls instead of contacting a model. The host registers the synthetic CSV
first; tools receive its returned dataset ID, never a file registration path.
Output is JSON metadata, including local chart paths and reduction disclosures.
See provider_agent.py for a separate optional model integration.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from agentviz import Visualizer
from agentviz.integrations.langchain import create_visualization_tools


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/langgraph"))
    args = parser.parse_args(argv)

    data_path = Path(__file__).with_name("data.csv")
    visualizer = Visualizer(output_dir=args.output, allowed_roots=[data_path.parent])
    profile = visualizer.register(data_path, dataset_id="synthetic-sales")
    tools = create_visualization_tools(visualizer)

    builder = StateGraph(MessagesState)
    builder.add_node("tools", ToolNode(tools, handle_tool_errors=False))
    builder.add_edge(START, "tools")
    builder.add_edge("tools", END)
    graph = builder.compile()

    result = graph.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {"name": "list_datasets", "args": {}, "id": "list-sales"},
                        {
                            "name": "inspect_dataset",
                            "args": {"dataset_id": profile.dataset_id},
                            "id": "inspect-sales",
                        },
                        {
                            "name": "visualize_dataset",
                            "args": {
                                "dataset_id": profile.dataset_id,
                                "request": {
                                    "chart_type": "bar",
                                    "x": "region",
                                    "y": "units",
                                    "aggregation": "sum",
                                    "max_points": 20,
                                    "title": "Synthetic sales units by region",
                                },
                            },
                            "id": "chart-sales",
                        },
                    ],
                )
            ]
        }
    )
    tool_results = {
        message.name: json.loads(message.text)
        for message in result["messages"]
        if isinstance(message, ToolMessage)
    }
    print(json.dumps({"dataset_id": profile.dataset_id, "tool_results": tool_results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
