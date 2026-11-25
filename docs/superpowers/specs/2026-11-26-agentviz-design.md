# AgentViz design

The user requests a provider-independent visualization tool for LangChain/LangGraph, public provider research, large CSV support, a pleasant browser interface, public GitHub publication and a full SDLC executed by 60 subagents. The binding interface and implementation details are in ../../CONTRACT.md. User delegated all remaining choices and explicitly requested no further questions.

Data flow: local file -> validated reader -> DuckDB metadata -> schema-bound chart request -> bounded SQL -> Plotly -> HTML/JSON artifacts -> tool response with metadata. Model access to raw data and arbitrary code execution are unnecessary. Large-data behavior must expose reduction rather than imply the browser rendered every source row.

Six delivery slices: research; typed query/plot engine; agent adapters; browser workbench/CLI; adversarial validation; release. Root integrates disjoint work and owns Git; independent reviewers inspect each slice. Public sources support claims; unavailable provider internals remain unknown. Format scope and operational limits are explicit, not universal claims.
