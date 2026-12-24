# Data Analyst Agent

## System flow

```mermaid
flowchart LR
    A[1. User chooses CSV or SQLite and asks a question in ui/app.py] --> B[2. analyze_question starts the run]
    B --> C[3. Profile the file: columns, types, missing values, sample rows]
    C --> D[4. Build a schema. The full table stays on disk]
    D --> E[5. Groq writes Python or SQL from the schema]
    E --> F{6. Is the code safe?}
    F -->|No| G[Block it: import, file write, delete, network, non-SELECT SQL]
    F -->|Yes| H[7. Worker runs the code with a time limit]
    G --> I{8. Retries left?}
    H --> J{9. Did the code succeed?}
    J -->|No| I
    I -->|Yes| K[10. Send the failed code and error back to Groq]
    K --> E
    I -->|No| L[Stop after 3 retries]
    J -->|Yes| M[11. Build a Plotly chart from the result table]
    M --> N[12. Groq writes a 3-line summary from the result rows]
    N --> O[13. UI shows summary, chart, table, and the code that ran]
```

## Implementation flow

```mermaid
flowchart LR
    S1[1. Profile the data first] --> S2[2. Give the model the schema, not the whole dataset]
    S2 --> S3[3. Let it write Python or SQL and run it with a time limit]
    S3 --> S4[4. If the code fails, send the error back, max 3 retries]
    S4 --> S5[5. Create a chart and a 3-line summary]
    S5 --> S6[6. Block unsafe operations]
    S6 --> S7[7. Show the code that ran]
```

## File flow

```mermaid
flowchart LR
    UI[ui/app.py] -->|1. file and question| AN[agents/analyze.py]
    AN -->|2. write and run with retries| LOOP[agents/loop.py]
    LOOP -->|3. load settings| CFG[config.py]
    CFG --> ENV[.env]
    ENV --> CFG
    CFG --> LOOP

    LOOP -->|4. question| WRITE[agents/code_writer.py]
    WRITE -->|5. profile and schema| SCH[data/schema.py]
    SCH --> PROF[data/profile.py]
    PROF --> LOAD[data/load.py]
    LOAD --> FILE[CSV or SQLite on disk]
    FILE --> LOAD
    LOAD --> PROF
    PROF --> SCH
    SCH --> WRITE

    WRITE -->|6. CODE_SYSTEM_PROMPT| LLM[llm/client.py]
    LLM --> GROQ[Groq]
    GROQ -->|7. language and code| LLM
    LLM --> WRITE
    WRITE --> LOOP

    LOOP -->|8. run the snippet| RUN[sandbox/runner.py]
    RUN -->|9. check safety| SAFE[guardrails/safety.py]
    SAFE -->|10. allowed code| RUN
    RUN -->|11. start worker| WORK[sandbox/worker.py]
    WORK --> FILE
    WORK -->|12. result table| RUN
    RUN --> LOOP

    LOOP -->|code error| WRITE
    LOOP -->|13. successful result| AN
    AN -->|14. result rows| CHART[charts/plot.py]
    CHART -->|15. chart HTML| OUT[output/]
    AN -->|16. result rows| SUM[writing/summary.py]
    SUM --> LLM
    LLM --> GROQ
    GROQ -->|17. 3 summary lines| LLM
    LLM --> SUM
    SUM --> AN
    AN -->|18. summary, chart, table, ran_code| UI
```

## Design patterns

This project uses a small set of patterns. Each one has a job in the code.

```mermaid
flowchart LR
    UI[Streamlit UI] --> FACADE[Facade: analyze_question]
    FACADE --> ADAPTER[Adapter: CSV or SQLite]
    ADAPTER --> SCHEMA[Schema projection]
    SCHEMA --> WRITER[Groq writes code]
    WRITER --> GUARD[Safety guard]
    GUARD --> WORKER[Worker sandbox]
    WORKER --> RETRY[Retry with error feedback]
    RETRY --> CHART[Chart from result table]
    CHART --> SUM[3-line summary]
```

### 1. Facade

The UI calls one function, `analyze_question()` in `agents/analyze.py`.

That function hides the retry loop, the sandbox, the chart, the summary, and `ran_code`. `scripts/try_show_code.py` uses the same function.

### 2. Adapter

`load_source()` in `data/load.py` reads a CSV file or a SQLite table and returns a pandas DataFrame.

Later steps profile and analyze that same DataFrame for both file types.

### 3. Schema projection

`build_schema_text()` sends Groq column names, types, missing counts, and 5 sample rows.

The full CSV or SQLite file stays on disk. The worker loads it only when the code runs.

### 4. Safety guard

`check_code()` in `guardrails/safety.py` inspects Python with the AST and inspects SQL for a read-only `SELECT` or `WITH`.

`runner.py` calls this check before the worker starts. The worker calls it again before the snippet runs.

### 5. Worker sandbox

`runner.py` starts `sandbox/worker.py` in a separate process and waits up to `CODE_TIMEOUT_SECONDS`.

A slow or broken snippet is stopped. The main program stays alive.

### 6. Retry with error feedback

`run_with_retries()` sends a failed snippet and its error back to Groq.

The first try is followed by at most `MAX_RETRIES=3` repairs. After that, the loop raises `RetryLimitError`.

### 7. Result-table chart

`build_chart()` draws the Plotly chart from the result rows. Groq writes the 3-line summary from those same rows.

The numbers on the page come from the code that ran.

## Simple questions

### 1. Why profile the data before asking the model?

The model needs to know the columns, types, and missing values before it writes code.

`profile_source()` in `data/profile.py` records:
- column names
- types
- missing counts
- the first 5 sample rows

The sample CSV has 40 rows. `customer_segment` and `sales_rep` each have 3 missing values.

### 2. Why send the schema, not the whole dataset?

All 40 sales rows are not needed to write `SUM(revenue) GROUP BY region`.

`build_schema_text()` in `data/schema.py` turns the profile into short schema text. The full CSV or SQLite file stays on disk. The worker loads it only when the code runs.

### 3. Who writes the analysis code?

Groq writes it. `write_analysis_code()` in `agents/code_writer.py` sends the schema and the question. The model returns JSON:

```json
{"language": "sql", "code": "SELECT region, SUM(revenue) AS total_revenue FROM sales GROUP BY region"}
```

Our code, not the model, runs that snippet.

### 4. How does a CSV file run SQL?

`sandbox/worker.py` loads the CSV with pandas and registers it in DuckDB as table `sales`.

SQLite is opened read-only. The SQLite file has two tables: `sales` and `products`.

### 5. What happens if the code fails?

`run_with_retries()` in `agents/loop.py` sends the failed code and the error back to Groq.

The Step 4 check starts with a fake column, `sales_amount`. The real column is `revenue`. Groq usually repairs that on the first retry.

The first try does not count as a retry. After that, `MAX_RETRIES=3`.

### 6. Who draws the chart?

Our code draws it. `build_chart()` in `charts/plot.py` reads the result table, picks a label column and a number column, prefers a revenue-like number when several numeric columns exist, and builds a Plotly bar chart.

The model does not draw the chart.

### 7. Where does the 3-line summary come from?

`write_summary()` in `writing/summary.py` sends Groq the question and the result rows only.

For `What is total revenue by region?`, a correct summary can say West is highest at 14330, because that number is in the result table.

### 8. What unsafe operations are blocked?

`check_code()` in `guardrails/safety.py` blocks:
- Python imports
- `open()` and file writes such as `to_csv`
- file deletes
- network reads such as `pd.read_csv('https://...')`
- SQL that is not a read-only `SELECT` or `WITH`

A prompt rule is not enough. This check runs before the worker executes the code.

### 9. Why show the code that ran?

The user should be able to verify the answer.

`analyze_question()` stores the successful snippet as `ran_code`. `ui/app.py` shows that code next to the summary, chart, and table.

### 10. What does the UI show?

`ui/app.py` lets you choose Sample CSV, Sample SQLite, or an uploaded file.

The page can also open a **Data profile** expander for the chosen file.

After **Analyze**, the page shows:
- the 3-line summary
- the chart
- the result table
- the code that ran
- earlier failed attempts, if a retry happened

## Architect questions

### 1. Where is the trust boundary between the model and our code?

The model may write Python, SQL, and summary sentences.

Our code must:
- profile the file in `profile_source()`
- keep the full table on disk
- check safety in `check_code()`
- run the code in the worker
- stop slow code after `CODE_TIMEOUT_SECONDS`
- retry at most 3 times
- draw the chart from the result table
- show the code that ran

We trust the model to propose code and wording. We do not trust the model to load the file, enforce safety, or be the only record of the numbers.

### 2. Why is a prompt rule not enough protection?

`CODE_SYSTEM_PROMPT` tells the model not to import, write files, or change the data. The model can still return `df.to_csv(...)` or `DELETE FROM sales`.

`check_code()` is the real check. If the snippet is unsafe, the worker does not run it.

### 3. What is the contract of one analysis run?

`analyze_question()` receives a file path and a question.

It returns:
- `language` and `code`
- `result`
- `attempts`
- `retries_used`
- `chart_path` and `figure`
- `summary`
- `ran_code` and `ran_language`

`ui/app.py` and `scripts/try_show_code.py` both use this result.

### 4. Why run the code in a worker process?

A bad snippet can hang. `runner.py` starts `sandbox/worker.py` and waits up to `CODE_TIMEOUT_SECONDS`, default 10.

If the time limit is hit, the worker is stopped. The main program stays alive.

### 5. How does the loop stay finite?

- one first try
- at most `MAX_RETRIES=3` repairs
- code timeout: `CODE_TIMEOUT_SECONDS=10`
- Groq timeout: `GROQ_TIMEOUT_SECONDS=30`
- result table display limit: 50 rows

These limits keep one question from running forever.

### 6. What state does the agent keep?

The UI keeps the last result in `st.session_state["result"]`.

Uploaded files are saved under `output/uploads`. Chart HTML files are saved under `output/`. Settings come from `.env` through `get_settings()`.

The agent does not keep a long chat history. Each Analyze click is one new run.

### 7. What is the failure policy for code errors versus model errors?

If the analysis code fails, the error goes back to Groq, up to 3 retries.

If every retry fails, `run_with_retries()` raises `RetryLimitError`.

If the UI run fails, `ui/app.py` shows `The analysis failed. Please try again.`

### 8. What must never appear in git?

`GROQ_API_KEY` and `.env` must stay out of git.

`.env.example` shows the setting names with an empty key. `.gitignore` ignores `.env`, `.venv/`, and `output/`.

### 9. Where can a successful run still be weak?

The chart helper picks the first non-numeric column as the label, then prefers a revenue-like numeric column. A result with unusual column names can still chart, but the axes may be less clear.

The summary is written by the model from the result rows. The 3-line check confirms the shape. It cannot prove every sentence is the best reading of the numbers.

Sample rows in the schema are only the first 5. Later rows stay on disk.

### 10. What can the safety check miss?

`check_code()` blocks known unsafe names and SQL verbs. It is a learning sandbox, not a full locked-down container.

The useful rule for this project is: analysis code may read the loaded table. It may not import, write files, delete files, call the network, or run non-SELECT SQL.

### 11. What changes when two people use the UI at once?

Each Streamlit session keeps its own `st.session_state["result"]`.

`data/sample_sales.csv`, `data/sample_sales.sqlite`, `output/`, and `GROQ_API_KEY` are shared. There is no login.

### 12. If this had to run in production next month, what is the architecture sequence?

Keep the same path: profile, schema, write code, safety check, timed run, retries, chart, summary, show the code.

Then add the stand-out extras: 20 test questions with known answers, detection of questions the data cannot answer, and export as PDF or notebook. After that, add tests, login, stronger sandboxing, and an API in front of `analyze_question()`.

The model should stay the writer of code and summary lines. Our code should stay the owner of the file, the safety check, the result table, the chart, and the displayed code.

## Run the app

```powershell
cd "C:\AI Agents\data-analyst-agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
python scripts/build_sample_db.py
```

Put your Groq key in `.env` as `GROQ_API_KEY`. Then start the UI:

```powershell
streamlit run src/data_analyst_agent/ui/app.py
```

Open the local URL Streamlit prints, usually [http://127.0.0.1:8501](http://127.0.0.1:8501).

Keep **Sample CSV**, leave the question as `What is total revenue by region?`, and click **Analyze**.

You should see:
- West as the highest region, revenue 14330
- a bar chart
- a result table with East 10450, North 10050, South 10870, West 14330
- the Python or SQL that produced those numbers

To run the same analysis in the terminal:

```powershell
python scripts/try_show_code.py
```

To check one earlier step:

```powershell
python scripts/try_profile.py
python scripts/try_schema.py
python scripts/try_run.py
python scripts/try_retry.py
python scripts/try_chart.py
python scripts/try_safety.py
```

## The big idea

Think of the model as a person who can write analysis code, and the CSV or SQLite file as the source of numbers.

1. Our code profiles the data.
2. Groq sees the schema, not the whole table.
3. Groq writes Python or SQL.
4. Our sandbox checks the code, then runs it with a time limit.
5. If the code fails, the error goes back to Groq, up to 3 retries.
6. Our code draws the chart from the result table.
7. Groq writes a 3-line summary from those result rows.
8. The UI shows the summary, chart, table, and the code that ran.

```text
Question: What is total revenue by region?
Schema: region, revenue, 40 rows, 5 sample rows
Code: SELECT region, SUM(revenue) AS total_revenue FROM sales GROUP BY region
Result: East 10450, North 10050, South 10870, West 14330
Chart: bar chart of those four totals
Summary: West is highest at 14330. North is lowest at 10050.
Shown code: the same SQL or pandas line that produced the table
```

The model should not invent a total that the code did not compute.

## How it was built

We built this one step at a time. All 7 steps are done.

### Step 1 — Profile the data first

We loaded a CSV or SQLite file and printed columns, types, missing values, and sample rows.

No model is called.

```powershell
python scripts/try_profile.py
```

Files: `src/data_analyst_agent/data/load.py`, `src/data_analyst_agent/data/profile.py`

### Step 2 — Give the model the schema, not the whole dataset

We turned the profile into short schema text and sent only that schema to Groq.

```powershell
python scripts/try_schema.py
```

Files: `src/data_analyst_agent/data/schema.py`, `src/data_analyst_agent/llm/client.py`, `src/data_analyst_agent/config.py`

### Step 3 — Let it write Python or SQL and run it with a time limit

Groq wrote analysis code. The worker ran it against the file on disk.

```powershell
python scripts/try_run.py
```

Files: `src/data_analyst_agent/agents/code_writer.py`, `src/data_analyst_agent/sandbox/runner.py`, `src/data_analyst_agent/sandbox/worker.py`

### Step 4 — If the code fails, send the error back

We started from broken SQL that used `sales_amount`. The error went back to Groq. The repaired code used `revenue`.

```powershell
python scripts/try_retry.py
```

File: `src/data_analyst_agent/agents/loop.py`

### Step 5 — Create a chart and a 3-line summary

Our code drew a Plotly chart from the result table. Groq wrote 3 summary lines from those same rows.

```powershell
python scripts/try_chart.py
```

Files: `src/data_analyst_agent/charts/plot.py`, `src/data_analyst_agent/writing/summary.py`, `src/data_analyst_agent/agents/analyze.py`

### Step 6 — Block unsafe operations

We blocked imports, file writes, deletes, network reads, and non-SELECT SQL. A normal read-only query still ran.

```powershell
python scripts/try_safety.py
```

File: `src/data_analyst_agent/guardrails/safety.py`

### Step 7 — Show the code that ran

The Streamlit page shows the summary, chart, table, and the exact code that produced the answer.

```powershell
python scripts/try_show_code.py
streamlit run src/data_analyst_agent/ui/app.py
```

File: `src/data_analyst_agent/ui/app.py`

## What each file does

| File | Job |
|---|---|
| `ui/app.py` | Lets you choose a file and a question, shows the data profile, then shows the summary, chart, table, and the code that ran. |
| `agents/analyze.py` | Runs one question, then adds the chart, summary, and `ran_code`. |
| `agents/loop.py` | Writes and runs code, and retries up to 3 times when the sandbox returns an error. |
| `agents/code_writer.py` | Asks Groq to write Python or SQL from the schema. On a retry, it also sends the failed code and the error. |
| `data/load.py` | Loads a CSV or one SQLite table into pandas. |
| `data/profile.py` | Counts rows, columns, types, missing values, and sample rows. |
| `data/schema.py` | Turns the profile into compact schema text for Groq. |
| `guardrails/safety.py` | Blocks imports, file writes, deletes, network reads, and non-SELECT SQL. |
| `sandbox/runner.py` | Checks safety, starts the worker, and stops it if the time limit is hit. |
| `sandbox/worker.py` | Loads the file and runs the Python or SQL code. |
| `charts/plot.py` | Builds a Plotly chart from the result table and saves HTML. |
| `writing/summary.py` | Asks Groq for exactly 3 summary lines from the result rows. |
| `llm/client.py` | Sends a prompt to Groq and returns the reply text. |
| `config.py` | Reads `.env`: Groq key, model, timeout, retry limit. |
| `data/sample_sales.csv` | Sample sales orders. |
| `data/sample_sales.sqlite` | Same sales rows, plus a `products` table. |
| `scripts/build_sample_db.py` | Builds the SQLite file from the CSV. |
| `.env` | Local Groq key. Git ignores this file. |
| `output/` | Saved charts and uploaded files. Git ignores this folder. |

## One question, file by file

Example: `What is total revenue by region?` on `data/sample_sales.csv`

1. **`ui/app.py`**  
   You keep Sample CSV, leave the question, and click **Analyze**. The page calls `analyze_question()`.

2. **`agents/analyze.py`**  
   This calls `run_with_retries()`.

3. **`agents/loop.py`**  
   The loop asks `write_analysis_code()` for Python or SQL.

4. **`data/schema.py`**  
   The schema is built from the Step 1 profile. Groq sees columns, types, missing counts, and 5 sample rows. Order `1040` stays out of the prompt.

5. **`agents/code_writer.py`**  
   Groq returns JSON with `language` and `code`.

6. **`sandbox/runner.py`**  
   `run_analysis_code()` calls `check_code()`, then starts `sandbox/worker.py` and waits up to 10 seconds.

7. **`guardrails/safety.py`**  
   The checker allows a read-only query. It would block `DELETE FROM sales` or `df.to_csv(...)`. The worker checks the same rules again before it runs the snippet.

8. **`sandbox/worker.py`**  
   DuckDB loads the CSV as table `sales`. The SQL runs. The worker returns the result rows.

9. **Back to `agents/loop.py`**  
   If the code failed, the error would go back to Groq. If it succeeded, the loop returns the result and the code that ran.

10. **`charts/plot.py`**  
    Our code builds a bar chart from `region` and `total_revenue`.

11. **`writing/summary.py`**  
    Groq writes 3 lines from the result rows.

12. **Back to `ui/app.py`**  
    The left side shows the summary, chart, and table. The right side shows the code that ran.

If the first code used `sales_amount`, step 8 would fail, step 9 would retry, and the page would show both attempts.

## Project files

```text
prompts/                    schema, code, and summary prompts
src/data_analyst_agent/
  config.py                 settings from .env
  llm/client.py             talk to Groq
  data/load.py              Step 1: load CSV or SQLite
  data/profile.py           Step 1: profile the data
  data/schema.py            Step 2: schema text for the model
  agents/code_writer.py     Step 3: Groq writes Python or SQL
  sandbox/runner.py         Step 3: timed worker
  sandbox/worker.py         Step 3: run the code
  agents/loop.py            Step 4: retries
  charts/plot.py            Step 5: Plotly chart
  writing/summary.py        Step 5: 3-line summary
  agents/analyze.py         Steps 5 and 7: chart, summary, ran_code
  guardrails/safety.py      Step 6: block unsafe code
  ui/app.py                 Step 7: Streamlit screen
data/sample_sales.csv       sample sales orders
data/sample_sales.sqlite    sales plus products
output/                     charts and uploads
scripts/try_profile.py      Step 1 check
scripts/try_schema.py       Step 2 check
scripts/try_run.py          Step 3 check
scripts/try_retry.py        Step 4 check
scripts/try_chart.py        Step 5 check
scripts/try_safety.py       Step 6 check
scripts/try_show_code.py    Step 7 check
tests/                      offline unit checks
evals/                      live question checks
```
