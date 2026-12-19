# Tool-Calling Assistant — learning rebuild

We are rebuilding this project one spec step at a time.

Current step: **5. Loop until the model gives a final answer, with a maximum of 5 steps.**

## Files so far

```text
src/tool_calling_assistant/tools/     Step 1 tools + Step 3 Pydantic + Step 4 run_tool
src/tool_calling_assistant/config.py  Step 2 settings + Step 5 MAX_STEPS
src/tool_calling_assistant/llm/       talk to the model, including tool results
src/tool_calling_assistant/agent/     Step 5: the tool-calling loop
try_tools.py                          Step 1 check, no model
try_model.py                          Step 2 check, model reply only
try_validate.py                       Step 3 check, accept or reject arguments
try_round_trip.py                     Step 4 check, one tool round trip
try_loop.py                           Step 5 check, loop with a 5-step limit
```

## Try Step 5

```powershell
cd "C:\AI Agents\tool-calling-assistant"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python try_loop.py
python try_loop.py "What is 12 * 7?"
python try_loop.py "Hello! How are you?"
```

The loop stops when:

- the model answers with text (`tool_calls` is empty), or
- 5 steps have been used

## Later steps (not built yet)

6. Send failures back as clear messages
7. Chat UI that shows which tool was called
