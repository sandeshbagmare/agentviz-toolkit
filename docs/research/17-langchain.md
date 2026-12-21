# LangChain and LangGraph: bounded visualization tools

Verified against official public Python documentation on **2026-11-26**. This is documentation research and a contract-aligned reference design, not a claim about private assistant implementations. No provider credentials, paid model call, or live agent evaluation was used.

## Recommendation

Keep AgentViz's three tools in the optional `agents` integration and use `langchain_core` abstractions. Host code registers files first; the model sees dataset IDs and bounded metadata. `ToolNode` can execute these tools in a compiled, deterministic LangGraph example without an LLM. Add a provider-backed decision loop separately when an operator chooses a compatible model and supplies its integration and credentials. These are distinct demonstrations: local tool execution proves the integration path, not natural-language chart selection quality. [S1], [S2], [S7]

The exact public interface and data limits are defined by [the implementation contract](../CONTRACT.md). The recommendations below preserve that interface.

## Verified API surface

| Concern | Documented fact | AgentViz implication |
| --- | --- | --- |
| Core tools | `langchain_core.tools.tool` converts functions or Runnables to `BaseTool`; inferred schemas use type hints. It accepts `args_schema`, a description, and `response_format`. | Keep provider and high-level agent packages out of the core toolkit import path. Use explicit descriptions and schemas. [S1] |
| Explicit schema | The tools guide supports Pydantic models and JSON Schema dictionaries for complex arguments. Tool names should use provider-compatible characters; `snake_case` is recommended. | Preserve `list_datasets`, `inspect_dataset`, and `visualize_dataset`; validate the request at the application boundary. [S3] |
| Function wrapper | `StructuredTool.from_function` supports sync `func`, async `coroutine`, explicit `args_schema`, and schema inference. Its default response format is `content`. | A small closure over the supplied `Visualizer` is sufficient; no model client belongs in the tool factory. [S4] |
| Execution | `ToolNode` accepts `BaseTool` instances or callables, supports parallel tool execution, and accepts graph state, a message list, or direct tool-call records. With ordinary tools, dictionary input produces a dictionary of `ToolMessage` results. | Pass the factory's returned tools directly to `ToolNode`; accommodate concurrent calls without sharing a DuckDB connection. [S5] |
| Routing | `tools_condition` returns `tools` when the latest AI message has tool calls, otherwise `__end__`; it supports a configurable messages key. | In a model loop, use a node named `tools` or an explicit routing map. [S6] |
| Models | A model's `bind_tools` advertises tools; the returned call request still needs local execution and a correlated result. Standard interfaces span provider integrations, but capabilities vary. | The same tool factory can serve multiple compatible providers; it does not make every model capable of tool calling. [S7] |

## Tool boundary and concise outputs

This section is an AgentViz design recommendation derived from the contract, rather than a LangChain guarantee.

| Tool | Model-supplied input | Recommended model-visible JSON string |
| --- | --- | --- |
| `list_datasets` | No arguments | A compact list of registered dataset IDs, exact row counts, and column counts; avoid repeating every full profile. |
| `inspect_dataset` | `dataset_id` | Bounded column names/types/kinds, row count, warnings, and at most the contract's five preview rows. Treat preview values and column labels as untrusted data. |
| `visualize_dataset` | `dataset_id`, `request: dict` | Serialize `ChartResult.tool_payload()`: chart identity/type, source/filtered/plotted counts, strategy, warnings, and local artifact references; exclude `figure`, raw rows, HTML, and image/base64 blobs. |

The host-owned `Visualizer` maps IDs to already registered files. The tools must not accept file paths, URLs, directories, arbitrary Python, or SQL, and must not offer a registration tool. An ID is a lookup key, not an authorization mechanism: the host must give each agent access only to an appropriate registry. Keep the public `request` dictionary shape and run `ChartRequest` validation before planning/querying. Describe allowed chart fields and limits in the tool schema/description; schema guidance is not a substitute for runtime validation.

Use `max_points`, `top_k`, filter limits, validated column references, and the generated query pipeline regardless of model choice. The response must retain reduction disclosures and row counts so the model can explain that a sampled scatter, grouped line, or top-k bar chart does not show every source row. A model-visible artifact path is only a local reference: it does not upload the chart to a provider, cause the model to inspect it, or make it a browser URL. The server's separate response contract rewrites artifact references to URLs and must not expose local paths.

## Content, artifacts, and graph state are different

For ordinary tools, returned strings become model-visible tool content; returned objects are serialized for the model. Returning a dictionary alone does not write arbitrary graph state. Therefore a JSON string is consistent with AgentViz's current contract and avoids accidental full-figure output. [S3]

LangChain also supports `response_format="content_and_artifact"`: the implementation returns a two-tuple `(content, artifact)`. `ToolMessage.artifact` is for application-side material that is not intended for the model; `tool_call_id` correlates the result with its requested call. An HTML file is an AgentViz output artifact, while `ToolMessage.artifact` is a LangChain message field; these terms are not interchangeable. [S1], [S8]

Do not silently switch the contracted tools to tuple returns. If a future adapter adopts this optional convention, retain concise JSON in `content`, place application references in `artifact`, and add separate tests for direct invocation and invocation as a full tool-call record. Keep bulk files and figure payloads out of graph messages/checkpoints when references suffice. The artifact field is a transport convention, not a confidentiality boundary: host persistence and tracing policy still require review. This paragraph is an implementation recommendation, not a documented security guarantee.

## Provider-free reference flow and optional model execution

**Deterministic integration example:** host code registers a small local dataset, creates the three tools, builds `StateGraph(MessagesState)`, adds a `ToolNode`, connects `START` to that node and the node to `END`, then compiles and invokes the graph with an explicit `AIMessage.tool_calls` record. Give each call a name, arguments, and unique ID. Check the returned `ToolMessage` correlation and parse its JSON content. LangGraph's overview explicitly demonstrates a compiled graph with a mock node; the ToolNode reference documents the necessary message/direct-call inputs. This flow validates real local chart execution without asking a model to select a chart. [S2], [S5], [S8]

**Optional real-model loop:** install the chosen provider's package, configure that provider's model and credentials, bind the same tools, and add a model node. Route tool requests to `ToolNode`, return results to the model node, and terminate when there are no further tool calls. Add a finite recursion/step budget and handle unsupported schemas or model capabilities explicitly. Provider packages are independently installed, and provider-hosted execution may incur its own charges; no such call was made for this report. Tool schema availability and tool execution are separate from the quality of a model's reasoning. [S6], [S7], [S9]

The current ToolNode documentation recommends `create_agent` for a standard high-level ReAct loop, while retaining `ToolNode` for custom workflow control. Because AgentViz's optional dependency contract is `langchain-core` plus `langgraph`, its baseline example should use the Graph API; a `langchain`/`create_agent` example can be an explicitly additional integration. LangGraph itself does not require LangChain, although this particular toolkit intentionally uses core tool/message abstractions. [S2], [S5]

## Error handling and verification handoff

The reviewed ToolNode reference says its default handler returns descriptive tool-invocation/argument errors but re-raises execution errors. Setting `handle_tool_errors=True` catches all errors using a default template containing exception details. Do not depend on that option for sanitized AgentViz errors. [S5]

At the adapter boundary, translate expected invalid IDs, invalid chart fields, and unsupported requests into short corrective messages. Never return a traceback, raw DuckDB exception, source file path, or exception string that may contain one. `BaseTool` supports configured `handle_tool_error` and `handle_validation_error` handlers, but the application must choose safe content. Unexpected internal failures should be logged under the host's policy and exposed only as a generic failure. [S10]

Recommended integration checks, not tests executed by this research worker:

- Importing the normal package succeeds without the optional agent dependencies; the factory gives an actionable missing-extra error.
- The factory returns exactly the contracted tool names; schema JSON exposes only intended arguments and no `Visualizer`, file path, or provider secret.
- Direct invocation returns parseable JSON strings, with bounded inspect previews and no figure/HTML/raw-data payload in chart metadata.
- A compiled provider-free graph executes an actual chart request and returns a correlated `ToolMessage` and existing offline artifacts.
- Unknown IDs, extra request fields, invalid columns, malformed inputs, and execution errors do not leak paths or tracebacks.
- Parallel calls remain isolated; chart counts, reduction warnings, and `max_points` bounds survive the adapter.

## Evidence limits

Public documentation confirms the APIs and orchestration patterns above; it does not establish compatibility with every provider's schema subset, measured latency, natural-language accuracy, a ten-million-row benchmark, or a particular installed dependency version. No package installation, runtime test, model call, or private implementation inspection was performed. The repository's implementation owner must verify the example against its locked environment. Recheck the linked reference signatures on future dependency upgrades.

## Official sources

All pages accessed **2026-11-26**. These are official LangChain documentation/reference sources; linked repository source from reference pages is also public. No third-party tutorial is used as evidence.

- **[S1]** [Core `tool` function](https://reference.langchain.com/python/langchain-core/tools/convert/tool): schema inference, options, response-format tuple contract.
- **[S2]** [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview): independence from LangChain, deterministic/model-driven steps, compiled mock-node example.
- **[S3]** [Tools guide](https://docs.langchain.com/oss/python/langchain/tools): Create tools, Advanced schema definition, Tool return values.
- **[S4]** [`StructuredTool.from_function`](https://reference.langchain.com/python/langchain-core/tools/structured/StructuredTool/from_function): sync/async callable parameters and schema options.
- **[S5]** [`ToolNode` reference](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode): input/output formats, parallel execution, error-handling defaults, high-level agent recommendation.
- **[S6]** [`tools_condition` reference](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/tools_condition): routing destinations and messages-key contract.
- **[S7]** [Models guide](https://docs.langchain.com/oss/python/langchain/models): standard model interfaces, Tool calling, execution loop, provider capabilities.
- **[S8]** [`ToolMessage` reference](https://reference.langchain.com/python/langchain-core/messages/tool/ToolMessage): content, artifact, and call correlation.
- **[S9]** [Install LangChain](https://docs.langchain.com/oss/python/langchain/install): independent provider packages.
- **[S10]** [`BaseTool` reference](https://reference.langchain.com/python/langchain-core/tools/base/BaseTool): tool/validation error handlers and tool-call schema.
