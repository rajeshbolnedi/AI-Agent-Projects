# Multi-Agent Content Team

Learning rebuild of a team of agents that turns one brief into a reviewed article.

This project uses Groq for model calls and Tavily for research. The team is hand-built in Python with Pydantic outputs. LangGraph, CrewAI, and AutoGen stay out of this rebuild.

## Setup

```powershell
cd "c:\AI Agents\multi-agent-content-team"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Then put `GROQ_API_KEY` and `TAVILY_API_KEY` in `.env`.

After you create `src/multi_agent_content_team/`:

```powershell
pip install -e .
```

## Build steps

1. Define each agent's role, goal, tools, and output format.
2. Use Pydantic so agents pass clean data to each other.
3. The planner creates an outline; the researcher fills it with sourced facts.
4. The writer drafts; the reviewer scores the draft against a checklist.
5. If the score is low, send feedback back to the writer, max 2 rounds.
6. Track shared state: brief, outline, facts, drafts, and feedback.
7. Compare the result with a single-agent baseline.
