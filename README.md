# AI Agent Projects

Workspace for AI agent projects.

## Project 01 — Tool-Calling Assistant

Learning rebuild in [`tool-calling-assistant/`](tool-calling-assistant/). All 7 steps are done: tools, model calls, Pydantic checks, tool results, a 5-step loop, error messages, and a chat UI. The chat also remembers earlier turns, writes request logs, and shows safe model errors.

## Project 02 — Research Agent with Web Search

Learning rebuild in [`research-agent/`](research-agent/). All 7 steps are done: search queries, Tavily search, cleaned pages, facts with source URLs, a cited report, a disagreement check, and a Streamlit UI. The agent also ranks sources by trust, caches search results, and saves each report as Markdown.

## Project 03 — Data Analyst Agent

Learning rebuild in [`data-analyst-agent/`](data-analyst-agent/). Step 1 profiles a CSV or SQLite file. Step 2 sends that schema to Groq. Step 3 lets Groq write Python or SQL and runs it with a time limit. Step 4 sends a code error back to Groq, with a maximum of 3 retries. Step 5 adds a Plotly chart and a 3-line summary. Step 6 blocks unsafe operations and keeps the data read-only. Step 7 will show the code that ran.
