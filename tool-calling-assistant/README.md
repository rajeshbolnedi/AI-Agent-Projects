# Tool-Calling Assistant — learning rebuild

We are rebuilding this project one spec step at a time.

Current step: **2. Send the user message and the tool list to the model, then read its tool-call request.**

Step 2 does **not** run tools yet. It only shows whether the model answered directly or asked for a tool.

## Files so far

```text
src/tool_calling_assistant/tools/     Step 1: calculator, weather, calendar, registry
src/tool_calling_assistant/config.py  Step 2: model settings from .env
src/tool_calling_assistant/llm/       Step 2: send messages + tools, read the reply
try_tools.py                          Step 1 check, no model
try_model.py                          Step 2 check, model reply only
```

## Try Step 2

```powershell
cd "C:\AI Agents\tool-calling-assistant"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python try_model.py
python try_model.py "What's the weather in Paris?"
```

You should see two kinds of replies:

- `What is 12 * 7?` → the model requests `calculator`
- `Hello! How are you?` → the model answers with text and no tool

## Later steps (not built yet)

3. Validate arguments with Pydantic
4. Run the tool and send the result back
5. Loop until a final answer, max 5 steps
6. Send failures back as clear messages
7. Chat UI that shows which tool was called
