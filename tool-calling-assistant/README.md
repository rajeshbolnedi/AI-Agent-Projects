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
    UI[ui/app.py] -->|1. question and earlier turns| LOOP[agents/loop.py]
    LOOP -->|2. load settings| CFG[config.py]
    CFG --> ENV[.env]
    ENV --> CFG
    CFG --> LOOP

    LOOP -->|3. ask the model| INF[llm/inference_engine.py]
    INF --> FACT[llm/model_factory.py]
    FACT --> MODEL[Groq or Ollama]
    MODEL -->|4. raw reply| FACT
    FACT --> INF
    INF --> PARSE[llm/response_parser.py]
    PARSE -->|tool request or text| INF
    INF --> LOOP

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

    LOOP -->|tool failure| ERR[guardrails/errors.py]
    ERR -->|clear tool error for the model| LOOP
    LOOP -->|model call failure| ERR
    ERR -->|short chat error| LOOP

    LOOP -->|7. send result back| INF
    INF --> FACT
    FACT --> MODEL
    MODEL -->|8. final answer| FACT
    FACT --> INF
    INF --> PARSE
    PARSE --> INF
    INF --> LOOP
    LOOP -->|9. write request log| LOGS[agents/logging_setup.py]
    LOGS --> FILE[logs/agent.jsonl]
    LOOP -->|10. show answer, tool used, request id| UI
```

## Design patterns

This project uses a small set of patterns. Each one has a job in the code.

```mermaid
flowchart LR
    UI[Chat UI] --> FACADE[Facade: run_agent]
    FACADE --> LOOP[Agent loop]
    LOOP --> ADAPTER[Adapter: Groq or Ollama]
    LOOP --> REG[Registry: TOOLS]
    REG --> GATE[Validation gate: Pydantic]
    GATE --> TOOLS[calculator, weather, calendar]
    LOOP --> ERR[Error translator]
    LOOP --> LOG[Request log]
```

### 1. Agent loop

`run_agent()` in `agents/loop.py` repeats one cycle: ask the model, run any requested tools, send the results back, then ask again.

The loop stops when the model answers with text, or when `MAX_STEPS=5` is used.

### 2. Facade

The chat UI calls one function, `run_agent()`. That function hides the model call, the tool loop, the error handling, and the request log.

`ui/app.py` shows the answer after `run_agent()` returns.

### 3. Registry

`tools/registry.py` keeps one `TOOLS` map. Each entry has a name, a JSON schema, a Pydantic model, and a Python handler.

`list_tool_schemas()` gives the model the JSON list. `run_tool()` looks up the matching handler. Adding a tool means adding one registry entry.

### 4. Adapter

`chat_messages()` in `llm/inference_engine.py` asks `llm/model_factory.py` to call Groq or Ollama. `llm/response_parser.py` turns both replies into the same shape: `content` and `tool_calls`.

The loop uses that shared shape for both providers.

### 5. Validation gate

`validate_tool_arguments()` checks the model's arguments with Pydantic before any tool runs.

If the city is empty or the math expression is invalid, the tool stays idle and the loop gets a clear error.

### 6. Error translator

`format_tool_error()` turns a tool failure into a message the model can read.

`user_facing_model_error()` turns a model failure into a short chat message. The detailed provider text goes to `logs/agent.jsonl`.

## Simple questions

### 1. How does the model know whether it needs a tool call?

`llm/inference_engine.py` sends the model three things:
- the `SYSTEM_PROMPT` from `prompts/system_prompt.txt`
- the 3 tool schemas from `list_tool_schemas()`
- the user message, plus `history`

The `SYSTEM_PROMPT` says: call a tool only for math, weather, or calendar events. Otherwise answer directly.

Groq is called with `tool_choice="auto"`, so the model chooses:
- text, if it can answer now
- a tool call, if it needs `calculator`, `get_weather`, or `list_calendar_events`

`run_agent()` only reads that choice. If `tool_calls` is empty, the model answered with text. If the list has items, the model asked our code to run a tool.

### 2. How do you prevent infinite loops?

`run_agent()` uses a `for` loop with `max_steps`. The default is `MAX_STEPS=5`.

The loop also stops when:
- `tool_calls` is empty, so the model answered with text
- the model call fails
- a tool hits `TOOL_TIMEOUT_SECONDS`

Without `max_steps`, a confused model could keep requesting tools forever.

### 3. Why do we send the tool result back to the model instead of showing it directly?

The tool returns a raw result, such as `84` or the events from `calendar.json`.

The user asked a full question, such as `What is 12 * 7?` or `What time does it start?`

The loop appends a `role: tool` message and calls the model again. The model uses that result to write the final answer. It can also request another tool if the first result is not enough.

### 4. Why do we need tool calling if we can send the whole question to the LLM?

The model is good at reading the question and writing the answer. Our Python tools are good at getting the real facts.

If we sent everything only to the model:
- `12 * 7` could come back wrong
- Paris weather could be invented, because the model does not call Open-Meteo
- standup time could be invented, because the model never reads `data/calendar.json`

Tool calling lets the model choose the tool. `run_tool()` returns the true result.

### 5. What happens if the model sends bad tool arguments?

Before any tool runs, `validate_tool_arguments()` uses Pydantic.

Examples of bad arguments:
- `calculator` with no `expression`
- `get_weather` with an empty `city`
- `list_calendar_events` with a date like `tomorrow`

If Pydantic raises `ValidationError`, the tool does not run. `format_tool_error()` writes a clear message, and the loop sends that message back to the model.

### 6. How does the chat remember a follow-up like "what time does it start?"

`ui/app.py` keeps the chat in `st.session_state.messages`. On the next question, it calls `run_agent(prompt, history=history)`.

`history_messages()` keeps the last `MAX_HISTORY_MESSAGES`, which is 12 user and assistant messages. So after the calendar answer for `2026-12-22`, the follow-up `What time does it start?` can use that earlier turn.

### 7. What happens if a tool fails, such as a fake city or a timeout?

The chat does not crash.

`format_tool_error()` turns the failure into a clear message, such as a missing city or a timeout. The loop sends that message back to the model as a tool result. The `SYSTEM_PROMPT` tells the model to explain the error and not invent weather or calendar data.

### 8. How do Groq and Ollama fit into the same loop?

`run_agent()` always calls `chat_messages()` in `llm/inference_engine.py`. `llm/model_factory.py` reads `LLM_PROVIDER` from `.env` and calls Groq or Ollama.

The tools stay the same. `calculator`, `get_weather`, and `list_calendar_events` do not care which provider is used. Only the files in `llm/` know how to talk to each provider.

## Architect questions

### 1. Where is the trust boundary between the model and our code?

The model may return `tool_calls` with a name and arguments. Our code must run `validate_tool_arguments()`, then `run_tool()`, and decide what the chat shows.

We trust the model to choose. We do not trust the model to run the calculator, call Open-Meteo, or read `calendar.json`.

### 2. Why is a tool schema not enough protection?

The tool schema is only a hint for the model. The model can still send a missing `city`, a bad `date`, or an empty `expression`.

Pydantic in `validate_tool_arguments()` is the real check. If the arguments are invalid, the handler does not run.

### 3. What is the contract of one agent turn?

`run_agent()` receives `user_message` and `history`.

It returns:
- `answer`
- `tool_runs`
- `steps`
- `stopped_reason`
- `request_id`

### 4. Why send the tool result back to the model instead of showing the raw result?

The tool returns facts. The model uses those facts to answer the user's question.

The raw result may be `84`, a weather sentence, or events from `calendar.json`. The model turns that into the final `answer`. It can also return more `tool_calls` if needed.

### 5. How does the loop stay finite and safe?

The loop stops when `tool_calls` is empty. It also stops after `MAX_STEPS=5`. A slow tool is cut off after `TOOL_TIMEOUT_SECONDS=10`.

These limits keep one question from running forever.

### 6. What conversation state does the agent actually keep?

`ui/app.py` keeps the full chat in `st.session_state.messages`.

`history_messages()` sends the last 12 user and assistant messages to the model. The tool details shown under the answer stay in the UI. They are not sent back as `history`.

### 7. What is the failure policy for a tool error versus a model error?

If a tool fails, `format_tool_error()` builds a clear message and the loop sends it back to the model.

If the model call fails, `run_agent()` stops. `user_facing_model_error()` gives the chat a short message. The detailed error goes to `logs/agent.jsonl`.

### 8. What must never appear in the chat or in git?

`GROQ_API_KEY`, `.env`, and raw provider response text must stay out of the chat and out of git.

`logs/agent.jsonl` may keep a clipped error detail. It still must not store secrets.

### 9. Where can a tool return the wrong truth even when it succeeds?

`get_weather` keeps the first Open-Meteo city match, so `Paris` could match the wrong place.

`list_calendar_events` lists one date. It cannot search for `Team standup` by title. If `date` is omitted, it uses `date.today()` on this computer.

There is one shared `data/calendar.json`. It is not tied to a logged-in user.

### 10. What does the request log need to rebuild one failed chat?

`logs/agent.jsonl` needs:
- `request_id`
- `provider` and `model`
- `history_messages`
- `user_message`
- each `model_reply`
- each `tool_run`
- `stopped_reason`

The `request_id` on the chat screen is how you find that run in the log.

### 11. What changes if two users open this chat at once?

Each Streamlit session keeps its own `st.session_state.messages`.

`data/calendar.json`, `logs/agent.jsonl`, and `GROQ_API_KEY` are still shared. There is no login. There is no calendar for each user.

### 12. If this had to run in production next month, what is the architecture sequence?

Keep the same loop: the model returns `tool_calls`, and our code runs the tools.

Then add tests, login, a calendar for each user, stronger timeouts, an eval set, rate limits, and an API in front of `run_agent()`.

The model should stay the chooser. Our code should stay the source of math, weather, and calendar facts.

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
streamlit run src/tool_calling_assistant/ui/app.py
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
python scripts/try_tools.py
```

`12 * 7` becomes `84`.

Files: `src/tool_calling_assistant/tools/`

### Step 2 — Ask the model

We sent the user message and the tool list to the model. The model can reply in two ways:

- **text**, when no tool is needed
- **a tool request**, when it wants our code to run a tool

If the tool request list is empty, the model answered with text. If the list has items, the model asked for a tool.

```powershell
python scripts/try_model.py
```

Files: `src/tool_calling_assistant/llm/`, `src/tool_calling_assistant/prompts/system_prompt.txt`, `src/tool_calling_assistant/llm/`, `src/tool_calling_assistant/config.py`

### Step 3 — Check the inputs

The model can send bad inputs, such as a missing city or a date like `tomorrow`. Before any tool runs, Pydantic checks the inputs.

```powershell
python scripts/try_validate.py
```

Files: the Pydantic models in each tool file, and `validate_tool_arguments()` in `guardrails/arguments.py`

### Step 4 — Run the tool and send the result back

One question, one round trip:

1. Ask the model.
2. If it asks for a tool, check the inputs.
3. Run the tool.
4. Send the result back to the model.
5. Let the model write the final answer.

```powershell
python scripts/try_round_trip.py
```

File: `scripts/try_round_trip.py`

### Step 5 — Repeat until done, but stop at 5

Some questions need more than one tool, so Step 4 sits inside a loop. The loop stops when the model answers with text, or when 5 steps have been used. The limit keeps the helper from asking for tools forever.

```powershell
python scripts/try_loop.py
```

File: `src/tool_calling_assistant/agents/loop.py`

### Step 6 — If a tool fails, tell the model clearly

Tools can fail because the inputs are bad, the lookup takes too long, or the city does not exist. We turn the failure into a short message and send that message back to the model. The model then explains the problem. It should not invent weather or calendar data.

```powershell
python scripts/try_errors.py
```

Files: `src/tool_calling_assistant/guardrails/errors.py` and the error handling in `agents/loop.py`

### Step 7 — Add a chat screen

The chat page is the same loop with a screen on top. You type a question, see the answer, and see which tool was used.

File: `src/tool_calling_assistant/ui/app.py`

### After step 7 — Remember chat, write logs, show safe errors

The chat now sends earlier turns into the loop, so a follow-up like `What time does it start?` can use the last answer. Each request writes to `logs/agent.jsonl`. If Groq or Ollama fails, the chat shows a short message. The detailed error stays in the log.

Files: `src/tool_calling_assistant/ui/app.py`, `src/tool_calling_assistant/agents/loop.py`, `src/tool_calling_assistant/agents/logging_setup.py`, `src/tool_calling_assistant/guardrails/errors.py`

## What each file does

| File | Job |
|---|---|
| `ui/app.py` | Chat screen. Sends the question and earlier turns, then shows the answer, tool used, and request id. |
| `agents/loop.py` | Keeps recent chat history, asks the model, runs tools, writes logs, and repeats until a final answer. |
| `prompts/system_prompt.txt` | Holds `SYSTEM_PROMPT`, the instructions the model sees first. |
| `llm/model_factory.py` | Picks Groq or Ollama from `LLM_PROVIDER`. |
| `llm/groq_client.py` | Sends messages and tool schemas to Groq. |
| `llm/local_llm.py` | Sends messages and tool schemas to local Ollama. |
| `llm/inference_engine.py` | Asks the selected model, then reads text or a tool request. |
| `llm/response_parser.py` | Turns the provider reply into `content` and `tool_calls`. |
| `config.py` | Reads `.env`: provider, model, API key, max steps, timeouts. |
| `tools/registry.py` | Holds the 3 tools and runs the matching tool after guardrails accept the arguments. |
| `guardrails/arguments.py` | Checks tool arguments with Pydantic before any tool runs. |
| `tools/calculator.py` | Does the math in Python. |
| `tools/weather.py` | Calls Open-Meteo for a city. |
| `tools/calendar.py` | Reads `data/calendar.json`. |
| `guardrails/errors.py` | Turns a tool failure into a clear message for the model, and a model failure into a short chat message. |
| `agents/logging_setup.py` | Writes one JSON line per request event to `logs/agent.jsonl`. |
| `.env` | Local secrets and settings. Git ignores this file. |
| `data/calendar.json` | The calendar events. |
| `logs/agent.jsonl` | Request, tool, and error logs. Git ignores this file. |

## One question, file by file

Example: `What's the weather in Paris?`

1. **`ui/app.py`**  
   You type the question. The UI calls `run_agent("What's the weather in Paris?", history=...)` and also sends the earlier turns.

2. **`agents/loop.py`**  
   The loop loads settings from `config.py`, loads the 3 tool schemas from `tools/registry.py`, writes a start line to `logs/agent.jsonl`, and starts a conversation with the system prompt, earlier turns, and your question.

3. **`llm/inference_engine.py`**  
   The loop asks the model. The engine uses `prompts/system_prompt.txt` and `llm/model_factory.py`, which reads Groq/Ollama settings from `config.py` and sends the question plus the tool list. `llm/response_parser.py` reads the reply: please run `get_weather` with `city=Paris`.

4. **`tools/registry.py`**  
   The loop asks the registry to run that tool. The registry checks `Paris` with Pydantic, then calls the weather handler.

5. **`tools/weather.py`**  
   This file calls Open-Meteo, gets the live weather, and returns a short sentence.

6. **Back to `agents/loop.py`**  
   The loop puts that weather sentence into the conversation and calls `llm/inference_engine.py` again.

7. **`llm/inference_engine.py` again**  
   The model now has the real weather. It writes the final answer in normal language. `response_parser.py` sees that `tool_calls` is empty, so the loop stops.

8. **Back to `ui/app.py`**  
   The loop writes the end of the request to `logs/agent.jsonl`. The UI shows the model's sentence, and under it: which tool ran, the arguments, the tool result, and the request id.

If the city is fake, validation fails, or Open-Meteo times out, `agents/loop.py` catches the error and asks `guardrails/errors.py` for a clear message. That message goes back to `llm/inference_engine.py`. The model then explains the problem.

If the model call itself fails, the chat shows a short message such as `The model request failed. Please try again.` The detailed error stays in the log.

Math goes `registry.py` → `calculator.py`. Calendar goes `registry.py` → `calendar.py` → `data/calendar.json`. A greeting like `Hello!` never enters the tools folder. `inference_engine.py` returns text on the first model call, and `ui/app.py` shows "No tool was called."

## Project files

```text
prompts/system_prompt.txt   SYSTEM_PROMPT
src/tool_calling_assistant/
  config.py                 settings from .env
  tools/                    calculator, weather, calendar
  llm/                      Groq client, Ollama client, model factory, reply parser
  agents/loop.py            the 5-step loop
  guardrails/               argument checks and safe errors
  agents/logging_setup.py   write logs/agent.jsonl
  ui/app.py                 Streamlit chat
data/calendar.json          local calendar events
logs/agent.jsonl            request and tool logs
scripts/try_tools.py        Step 1
scripts/try_model.py        Step 2
scripts/try_validate.py     Step 3
scripts/try_round_trip.py   Step 4
scripts/try_loop.py         Step 5
scripts/try_errors.py       Step 6
tests/                      offline unit checks
evals/                      live question checks
```
