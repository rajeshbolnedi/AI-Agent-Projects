# Tool-Calling Assistant — learning rebuild

We are rebuilding this project one spec step at a time.

Current step: **3. Validate the arguments with Pydantic before running anything.**

Step 3 does **not** run tools yet. It only checks whether the model's arguments are safe to use.

## Files so far

```text
src/tool_calling_assistant/tools/     Step 1 tools + Step 3 Pydantic args models
src/tool_calling_assistant/config.py  Step 2: model settings from .env
src/tool_calling_assistant/llm/       Step 2: send messages + tools, read the reply
try_tools.py                          Step 1 check, no model
try_model.py                          Step 2 check, model reply only
try_validate.py                       Step 3 check, accept or reject arguments
```

## Try Step 3

```powershell
cd "C:\AI Agents\tool-calling-assistant"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python try_validate.py
```

You should see:

- `{ "expression": "12 * 7" }` → accepted
- missing `expression` → rejected
- `{ "city": "  " }` → rejected
- `{ "date": "tomorrow" }` → rejected

## Later steps (not built yet)

4. Run the tool and send the result back
5. Loop until a final answer, max 5 steps
6. Send failures back as clear messages
7. Chat UI that shows which tool was called
