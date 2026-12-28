# AI Agent Projects

Workspace for AI agent projects.

Each project keeps prompts in `prompts/`, model calls in `llm/`, agent flow in `agents/`, and safety checks in `guardrails/`. Retrieval stays only in the research agent, because that is the project that searches the web.

## Project 01 — Tool-Calling Assistant

Learning rebuild in [`tool-calling-assistant/`](tool-calling-assistant/). All 7 steps are done: tools, model calls, Pydantic checks, tool results, a 5-step loop, error messages, and a chat UI. The chat also remembers earlier turns, writes request logs, and shows safe model errors. Design patterns: agent loop, facade, registry, adapter, validation gate, and error translator.

## Project 02 — Research Agent with Web Search

Learning rebuild in [`research-agent/`](research-agent/). All 7 steps are done: search queries, Tavily search, cleaned pages, facts with source URLs, a cited report, a disagreement check, and a Streamlit UI. The agent also ranks sources by trust, caches search results, and saves each report as Markdown. Design patterns: facade, pipeline, cache-aside, filter, source of truth, and retry.

## Project 03 — Data Analyst Agent

Learning rebuild in [`data-analyst-agent/`](data-analyst-agent/). All 7 steps are done: profile CSV or SQLite data, send the schema to Groq, run model-written code with a time limit, retry failures, add a chart and 3-line summary, block unsafe operations, and show the code that ran in a Streamlit UI. Design patterns: facade, adapter, schema projection, safety guard, worker sandbox, retry with error feedback, and result-table chart.

## Project 04 — Supervisor Multi-Agent Workflow

Learning rebuild in [`supervisor-workflow/`](supervisor-workflow/). All 9 stages are done: a LangGraph supervisor asks Groq for a structured routing decision, sends one support request to billing, technical, or sales, saves a Postgres checkpoint after each node, can resume a stopped run, retries a failed call with fallback and one specialist write, stops a run that hits a step cap or a cost cap, pauses before billing until a person approves or rejects it, prints the graph, scores 30 routing requests, and serves the workflow over FastAPI with a Redis cache. Design patterns: supervisor loop, shared state, structured routing, checkpoint resume, retry with fallback, approval gate, and cache-aside. The package groups shared shapes in `models/`, Postgres and Redis in `storage/`, and the HTTP service in `api/`.
