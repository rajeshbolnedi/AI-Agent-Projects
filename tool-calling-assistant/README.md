# Tool-Calling Assistant

## System flow

```mermaid
flowchart LR
    A[1. User types a question in the chat] --> B[2. Chat UI sends the question and earlier turns]
    B --> C[3. Loop sends history, the question, and 3 tool schemas to the model]
    C --> D{4. Did the model call fail?}
    D -->|Yes| SAFE[Show a short error and keep details in the log]
    D -->|No| E{5. Does the model need a tool?}
    E -->|No, tool_calls is empty| F[Answer with text]
    E -->|Yes| G[6. Read the tool name and arguments]
    G --> H{7. Are the inputs valid?}
    H -->|No| I[Write a clear error message]
    H -->|Yes| J[8. Run calculator, weather, or calendar]
    J --> K{Did the tool succeed?}
    K -->|Yes| L[9. Tool result, such as 84]
    K -->|No| I
    I --> M[10. Send the result or error back to the model]
    L --> M
    M --> N{11. Final text, or 5 steps used?}
    N -->|Keep going| C
    N -->|Done| O[12. Chat shows the answer, tool used, and request id]
    F --> O
    SAFE --> P[13. Write the request to logs/agent.jsonl]
    O --> P
```

## Implementation flow

```mermaid
flowchart LR
    S1[1. Make the tools based on requirements] --> S2[2. Ask the model by sending user message and the tool list]
    S2 --> S3[3. Check the inputs, add Pydantic validation]
    S3 --> S4[4. Run the tool and send the result back]
    S4 --> S5[5. Repeat until done]
    S5 --> S6[6. If a tool fails, tell the model clearly]
    S6 --> S7[7. Add a chat screen]
    S7 --> S8[8. Remember chat, write logs, show safe errors]
```

## File flow

```mermaid
flowchart LR
    UI[ui.py] -->|1. question and earlier turns| LOOP[agent/loop.py]
    LOOP -->|2. load settings| CFG[config.py]
    CFG --> ENV[.env]
    ENV --> CFG
    CFG --> LOOP

    LOOP -->|3. ask the model| LLM[llm/client.py]
    LLM --> MODEL[Groq or Ollama]
    MODEL -->|4. tool request| LLM
    LLM --> LOOP

    LOOP -->|5. run the tool| REG[tools/registry.py]
    REG -->|math| CALC[calculator.py]
    REG -->|weather| WEA[weather.py]
    REG -->|calendar| CAL[calendar.py]
    WEA --> OM[Open-Meteo]
    OM --> WEA
    CAL --> JSON[data/calendar.json]
    JSON --> CAL
    CALC --> REG
    WEA --> REG
    CAL --> REG
    REG -->|6. tool result| LOOP

    LOOP -->|tool failure| ERR[agent/errors.py]
    ERR -->|clear tool error for the model| LOOP
    LOOP -->|model call failure| ERR
    ERR -->|short chat error| LOOP

    LOOP -->|7. send result back| LLM
    LLM --> MODEL
    MODEL -->|8. final answer| LLM
    LLM --> LOOP
    LOOP -->|9. write request log| LOGS[logging_setup.py]
    LOGS --> FILE[logs/agent.jsonl]
    LOOP -->|10. show answer, tool used, request id| UI
```

A chat helper that can use three tools:

- a calculator
- a weather lookup
- a calendar

The model does not do the math or look up the weather itself. It asks our Python code to run a tool. Our code sends the result back, and the model writes the answer.

## Run the chat

```powershell
cd "C:\AI Agents\tool-calling-assistant"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
```

Put your free Groq key in `.env` as `GROQ_API_KEY`. Then start the chat:

```powershell
$env:PYTHONPATH = "src"
streamlit run src/tool_calling_assistant/ui.py
```

Open the local URL Streamlit prints, usually [http://127.0.0.1:8501](http://127.0.0.1:8501).

Try these questions:

- `What is 12 * 7?` — calls `calculator` and shows `84`
- `What's the weather in Paris?` — calls `get_weather`
- `What's on my calendar on 2026-12-19?` — calls `list_calendar_events`
- `Hello! How are you?` — answers with text and shows that no tool was called
- After a calendar answer, ask `What time does it start?` — uses the earlier turn

The chat shows the tool name, the arguments, the result, and a request id under the answer.

The chat remembers earlier turns, so a follow-up can use the previous question. Each request writes JSON lines to `logs/agent.jsonl`. If the model call fails, the chat shows a short message. The detailed error stays in the log.

To use the local model instead of Groq, set `LLM_PROVIDER=ollama` in `.env` and run `ollama pull qwen3:4b`.

## The big idea

Think of the model as a person who can talk, and the tools as machines.

1. You ask a question. The chat also sends the earlier turns.
2. The model decides: "I can answer this myself" or "I need a tool."
3. If it needs a tool, our code checks the request, runs the tool, and hands the result back.
4. The model uses that result to write the final answer.
5. The loop writes a log line for the request, the tool, and the answer.

```text
You: What is 12 * 7?
Model: Please run calculator with expression "12 * 7"
Our code: 84
Model: 12 times 7 is 84.
```

If you say "Hello!", the model answers with text. No tool is needed.

## How it was built

We built this one step at a time. All 7 steps are done.

### Step 1 — Make the tools

We wrote the three tools as normal Python functions. Each tool has:

- a **name**, such as `calculator`
- a **description**, which tells the model when to use it
- a **list of inputs**, such as `expression` or `city`
- a **Python function** that does the real work

There was no model yet. We ran the tools by hand.

```powershell
$env:PYTHONPATH = "src"
python try_tools.py
```

`12 * 7` becomes `84`.

Files: `src/tool_calling_assistant/tools/`

### Step 2 — Ask the model

We sent the user message and the tool list to the model. The model can reply in two ways:

- **text**, when no tool is needed
- **a tool request**, when it wants our code to run a tool

If the tool request list is empty, the model answered with text. If the list has items, the model asked for a tool.

```powershell
python try_model.py
```

Files: `src/tool_calling_assistant/llm/client.py`, `src/tool_calling_assistant/config.py`

### Step 3 — Check the inputs

The model can send bad inputs, such as a missing city or a date like `tomorrow`. Before any tool runs, Pydantic checks the inputs.

```powershell
python try_validate.py
```

Files: the Pydantic models in each tool file, and `validate_tool_arguments()` in `tools/registry.py`

### Step 4 — Run the tool and send the result back

One question, one round trip:

1. Ask the model.
2. If it asks for a tool, check the inputs.
3. Run the tool.
4. Send the result back to the model.
5. Let the model write the final answer.

```powershell
python try_round_trip.py
```

File: `try_round_trip.py`

### Step 5 — Repeat until done, but stop at 5

Some questions need more than one tool, so Step 4 sits inside a loop. The loop stops when the model answers with text, or when 5 steps have been used. The limit keeps the helper from asking for tools forever.

```powershell
python try_loop.py
```

File: `src/tool_calling_assistant/agent/loop.py`

### Step 6 — If a tool fails, tell the model clearly

Tools can fail because the inputs are bad, the lookup takes too long, or the city does not exist. We turn the failure into a short message and send that message back to the model. The model then explains the problem. It should not invent weather or calendar data.

```powershell
python try_errors.py
```

Files: `src/tool_calling_assistant/agent/errors.py` and the error handling in `agent/loop.py`

### Step 7 — Add a chat screen

The chat page is the same loop with a screen on top. You type a question, see the answer, and see which tool was used.

File: `src/tool_calling_assistant/ui.py`

### After step 7 — Remember chat, write logs, show safe errors

The chat now sends earlier turns into the loop, so a follow-up like `What time does it start?` can use the last answer. Each request writes to `logs/agent.jsonl`. If Groq or Ollama fails, the chat shows a short message. The detailed error stays in the log.

Files: `src/tool_calling_assistant/ui.py`, `src/tool_calling_assistant/agent/loop.py`, `src/tool_calling_assistant/logging_setup.py`, `src/tool_calling_assistant/agent/errors.py`

## What each file does

| File | Job |
|---|---|
| `ui.py` | Chat screen. Sends the question and earlier turns, then shows the answer, tool used, and request id. |
| `agent/loop.py` | Keeps recent chat history, asks the model, runs tools, writes logs, and repeats until a final answer. |
| `llm/client.py` | Sends messages and tool schemas to Groq or Ollama, then reads text or a tool request. |
| `config.py` | Reads `.env`: provider, model, API key, max steps, timeouts. |
| `tools/registry.py` | Holds the 3 tools, checks arguments with Pydantic, then runs the matching tool. |
| `tools/calculator.py` | Does the math in Python. |
| `tools/weather.py` | Calls Open-Meteo for a city. |
| `tools/calendar.py` | Reads `data/calendar.json`. |
| `agent/errors.py` | Turns a tool failure into a clear message for the model, and a model failure into a short chat message. |
| `logging_setup.py` | Writes one JSON line per request event to `logs/agent.jsonl`. |
| `.env` | Local secrets and settings. Git ignores this file. |
| `data/calendar.json` | The calendar events. |
| `logs/agent.jsonl` | Request, tool, and error logs. Git ignores this file. |

## One question, file by file

Example: `What's the weather in Paris?`

1. **`ui.py`**  
   You type the question. The UI calls `run_agent("What's the weather in Paris?", history=...)` and also sends the earlier turns.

2. **`agent/loop.py`**  
   The loop loads settings from `config.py`, loads the 3 tool schemas from `tools/registry.py`, writes a start line to `logs/agent.jsonl`, and starts a conversation with the system prompt, earlier turns, and your question.

3. **`llm/client.py`**  
   The loop asks the model. `client.py` reads Groq/Ollama settings from `config.py` and sends the question plus the tool list. The model replies: please run `get_weather` with `city=Paris`.

4. **`tools/registry.py`**  
   The loop asks the registry to run that tool. The registry checks `Paris` with Pydantic, then calls the weather handler.

5. **`tools/weather.py`**  
   This file calls Open-Meteo, gets the live weather, and returns a short sentence.

6. **Back to `agent/loop.py`**  
   The loop puts that weather sentence into the conversation and calls `llm/client.py` again.

7. **`llm/client.py` again**  
   The model now has the real weather. It writes the final answer in normal language. `tool_calls` is empty, so the loop stops.

8. **Back to `ui.py`**  
   The loop writes the end of the request to `logs/agent.jsonl`. The UI shows the model's sentence, and under it: which tool ran, the arguments, the tool result, and the request id.

If the city is fake, validation fails, or Open-Meteo times out, `agent/loop.py` catches the error and asks `agent/errors.py` for a clear message. That message goes back to `llm/client.py`. The model then explains the problem.

If the model call itself fails, the chat shows a short message such as `The model request failed. Please try again.` The detailed error stays in the log.

Math goes `registry.py` → `calculator.py`. Calendar goes `registry.py` → `calendar.py` → `data/calendar.json`. A greeting like `Hello!` never enters the tools folder. `client.py` returns text on the first model call, and `ui.py` shows "No tool was called."

## Project files

```text
src/tool_calling_assistant/
  config.py          settings from .env
  tools/             calculator, weather, calendar
  llm/client.py      talk to Groq or Ollama
  agent/loop.py      the 5-step loop
  agent/errors.py    clear failure messages
  logging_setup.py   write logs/agent.jsonl
  ui.py              Streamlit chat
data/calendar.json   local calendar events
logs/agent.jsonl     request and tool logs
try_tools.py         Step 1
try_model.py         Step 2
try_validate.py      Step 3
try_round_trip.py    Step 4
try_loop.py          Step 5
try_errors.py        Step 6
```
