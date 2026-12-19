# Tool-Calling Assistant — learning rebuild

We are rebuilding this project one spec step at a time.

Current step: **1. Define 3 tools with names, descriptions, and JSON schemas.**

There is no model, agent loop, or chat UI yet. The tools must work on their own first.

## Step 1 files

```text
src/tool_calling_assistant/tools/
  calculator.py   math
  weather.py      Open-Meteo, no API key
  calendar.py     data/calendar.json
  registry.py     the list of tools the model will later see
try_tools.py      run the tools by hand, without a model
```

## Try Step 1

```powershell
cd "C:\AI Agents\tool-calling-assistant"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python try_tools.py
```

## Later steps (not built yet)

2. Send the user message and tool list to the model
3. Validate arguments with Pydantic
4. Run the tool and send the result back
5. Loop until a final answer, max 5 steps
6. Send failures back as clear messages
7. Chat UI that shows which tool was called
