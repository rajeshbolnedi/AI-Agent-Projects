# Tool-Calling Assistant

This project is a chat helper that can use three tools:

- a calculator
- a weather lookup
- a calendar

The model does **not** do the math or look up the weather itself. It asks our Python code to run a tool. Then our code sends the result back, and the model writes the answer.

We built this one step at a time. All 7 steps are done.

## The big idea

Think of the model as a person who can talk, and think of the tools as machines.

1. You ask a question.
2. The model decides: "I can answer this myself" or "I need a tool."
3. If it needs a tool, our code checks the request, runs the tool, and hands the result back.
4. The model uses that result to write the final answer.

Example:

```text
You: What is 12 * 7?
Model: Please run calculator with expression "12 * 7"
Our code: 84
Model: 12 times 7 is 84.
```

If you say "Hello!", the model can answer with text. No tool is needed.

## Step 1 — Make the tools

First we wrote the three tools as normal Python functions.

Each tool has:

- a **name**, such as `calculator`
- a **description**, which tells the model when to use it
- a **list of inputs**, such as `expression` or `city`
- a **Python function** that does the real work

At this step there was no model yet. We ran the tools by hand.

Try it:

```powershell
$env:PYTHONPATH = "src"
python try_tools.py
```

You should see `12 * 7` become `84`.

Files: `tools/calculator.py`, `tools/weather.py`, `tools/calendar.py`, `tools/registry.py`

## Step 2 — Ask the model

Next we sent the user message and the tool list to the model.

The model can reply in two ways:

- **text**, when no tool is needed
- **a tool request**, when it wants our code to run a tool

If the tool request list is empty, the model answered with text.
If the tool request list has items, the model asked for a tool.

At this step we only printed the model's choice. We did not run the tool yet.

Try it:

```powershell
python try_model.py
```

`What is 12 * 7?` should ask for `calculator`.
`Hello! How are you?` should answer with text.

Files: `llm/client.py`, `config.py`

## Step 3 — Check the inputs

The model can send bad inputs, such as a missing city or a date like `tomorrow`.

Before any tool runs, we check the inputs with Pydantic.

- good inputs are accepted
- bad inputs are rejected

This is a safety check. The tool should not run on junk data.

Try it:

```powershell
python try_validate.py
```

Files: Pydantic models in each tool file, plus `validate_tool_arguments()` in `tools/registry.py`

## Step 4 — Run the tool and send the result back

Now the pieces connect:

1. Ask the model
2. If it asks for a tool, check the inputs
3. Run the tool
4. Send the tool result back to the model
5. Let the model write the final answer

This step did **one** round trip only.

Try it:

```powershell
python try_round_trip.py
```

You should see the model ask for `calculator`, the tool return `84`, and the model write the final answer.

File: `try_round_trip.py`

## Step 5 — Repeat until done, but stop at 5

Some questions need more than one tool. So we put Step 4 inside a loop.

The loop keeps going until:

- the model answers with text, or
- 5 steps have been used

The 5-step limit is a safety stop. It keeps the helper from asking for tools forever.

Try it:

```powershell
python try_loop.py
python try_loop.py "What is 12 * 7?"
python try_loop.py "Hello! How are you?"
```

File: `agent/loop.py`

## Step 6 — If a tool fails, tell the model clearly

Tools can fail. Examples:

- the model sent bad inputs
- the weather lookup took too long
- the city does not exist

Instead of crashing, we turn the failure into a short message and send that message back to the model. The model can then explain the problem to you. It should not invent weather or calendar data.

Try it:

```powershell
python try_errors.py
```

Files: `agent/errors.py`, plus the error handling in `agent/loop.py`

## Step 7 — Add a chat screen

The last step is a simple chat page. You type a question, see the answer, and see which tool was used.

```powershell
streamlit run src/tool_calling_assistant/ui.py
```

Then open the local URL Streamlit prints.

File: `ui.py`

## How to run the current project

```powershell
cd "C:\AI Agents\tool-calling-assistant"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python try_loop.py
streamlit run src/tool_calling_assistant/ui.py
```

Put your Groq key in `.env`. A blank example is in `.env.example`.
