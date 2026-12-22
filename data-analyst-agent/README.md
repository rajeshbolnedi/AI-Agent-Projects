# Data Analyst Agent

## The big idea

This agent will answer business questions about a CSV file or a SQLite database.

The model should not guess the numbers. Our code loads the data, runs the analysis, and shows the result.

We are building it one step at a time, so you can run each piece yourself.

## Step 1 — Profile the data first

Before any model is called, look at the data:

1. What columns exist?
2. What type is each column?
3. How many values are missing?
4. What do the first few rows look like?

This step uses two sample files with the same sales rows:

- `data/sample_sales.csv`
- `data/sample_sales.sqlite`

The SQLite file also has a second table, `products`, so later SQL questions can join tables.

No Groq key is needed yet.

## Run Step 1

```powershell
cd "C:\AI Agents\data-analyst-agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
python scripts/build_sample_db.py
$env:PYTHONPATH = "src"
python scripts/try_profile.py
```

You should see:

- 40 sales rows
- 10 columns, such as `region`, `product`, and `revenue`
- a few missing values in `customer_segment` and `sales_rep`
- 5 sample rows
- for SQLite, both the `sales` table and the `products` table

You can also profile one file:

```powershell
python scripts/try_profile.py data/sample_sales.csv
python scripts/try_profile.py data/sample_sales.sqlite
```

## Step 1 flow

```text
file on disk
  -> load.py reads CSV or SQLite into pandas
  -> profile.py counts columns, types, missing values, sample rows
  -> try_profile.py prints the profile
```

## Step 2 — Give the model the schema, not the whole dataset

Groq does not need all 40 sales rows to understand the table.

Step 2 builds a short schema from the Step 1 profile:

- file name and kind
- row count and column count
- each column name, type, and missing count
- the first 5 sample rows

The full CSV or SQLite file stays on disk. Later steps will run code against that file.

Then Groq is asked a schema-only question:

`Which columns have missing values?`

For the sales data, the answer should name `customer_segment` and `sales_rep`.

## Run Step 2

Put your Groq key in `.env` as `GROQ_API_KEY`. Then:

```powershell
cd "C:\AI Agents\data-analyst-agent"
.\.venv\Scripts\Activate.ps1
pip install -e .
$env:PYTHONPATH = "src"
python scripts/try_schema.py
```

You should see:

- the schema text, with 5 sample rows
- a size check: schema characters are fewer than full table characters
- a Groq answer that names the columns with missing values

You can also send one file:

```powershell
python scripts/try_schema.py data/sample_sales.csv
python scripts/try_schema.py data/sample_sales.sqlite
```

## Step 2 flow

```text
CSV or SQLite on disk
  -> Step 1 profile
  -> schema.py writes a short schema
  -> size check: schema is smaller than the full table
  -> llm/client.py sends only that schema to Groq
  -> Groq answers from the schema
```

The model still does not write or run analysis code. That is Step 3.

## Step 3 — Let the model write Python or SQL, then run it

Groq now writes analysis code. Our code runs that code against the file on disk.

The model still sees only the schema. The sandbox loads the full CSV or SQLite file when the code runs.

Step 3 uses a time limit. If the code runs longer than `CODE_TIMEOUT_SECONDS`, it is stopped.

The Step 3 question has a known answer:

`What is total revenue by region?`

- East: 10450
- North: 10050
- South: 10870
- West: 14330

If the code fails, Step 3 prints the error. Retrying a failed run is Step 4.

## Run Step 3

```powershell
cd "C:\AI Agents\data-analyst-agent"
.\.venv\Scripts\Activate.ps1
pip install -e .
$env:PYTHONPATH = "src"
python scripts/try_run.py
```

You should see:

- the language Groq chose, `sql` or `python`
- the code it wrote
- a result table with the four region totals
- `Known-answer check: passed`

You can also run one file:

```powershell
python scripts/try_run.py data/sample_sales.csv
python scripts/try_run.py data/sample_sales.sqlite
```

## Step 3 flow

```text
question + schema
  -> Groq writes Python or SQL
  -> runner.py starts a worker process with a time limit
  -> worker.py loads the CSV or SQLite file
  -> the code runs
  -> try_run.py prints the code and the result
  -> our code checks the known region totals
```

## Step 4 — If the code fails, send the error back

A first snippet can use a wrong column name, such as `sales_amount` instead of `revenue`.

Step 4 does not stop at that error. It sends the failed code and the error back to Groq. Groq writes a new snippet. Our sandbox runs it again.

The first try does not count as a retry. After that, the loop may repair the code at most 3 times. `MAX_RETRIES=3`.

The Step 4 check starts from broken SQL on purpose:

```sql
SELECT region, SUM(sales_amount) AS total_revenue FROM sales GROUP BY region
```

The real column is `revenue`. After the retry, the known region totals must still match.

## Run Step 4

```powershell
cd "C:\AI Agents\data-analyst-agent"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python scripts/try_retry.py
```

You should see:

- attempt 1 fails because `sales_amount` is not a column
- attempt 2 uses `revenue`
- the four known region totals
- `Retry check: passed`

You can also run one file:

```powershell
python scripts/try_retry.py data/sample_sales.csv
python scripts/try_retry.py data/sample_sales.sqlite
```

## Step 4 flow

```text
broken or model-written code
  -> sandbox runs it
  -> if it succeeds, stop
  -> if it fails, send the error and the failed code back to Groq
  -> Groq writes a repair
  -> run again
  -> stop after 3 retries
```

## Step 5 — Create a chart and a 3-line summary

After the code succeeds, two more things happen:

1. Our code builds a Plotly bar chart from the result table.
2. Groq writes a 3-line summary from that same result table.

The chart is drawn by our code, not by the model. The summary may use only numbers that appear in the result rows.

The chart is saved as an HTML file under `output/`. Open that file in a browser to see the bars.

## Run Step 5

```powershell
cd "C:\AI Agents\data-analyst-agent"
.\.venv\Scripts\Activate.ps1
pip install -e .
$env:PYTHONPATH = "src"
python scripts/try_chart.py
```

You should see:

- the known region totals
- a chart path, such as `output/sample_sales-csv-chart.html`
- exactly 3 summary lines
- `Chart and summary check: passed`

Then open the HTML chart file in your browser.

You can also run one file:

```powershell
python scripts/try_chart.py data/sample_sales.csv
python scripts/try_chart.py data/sample_sales.sqlite
```

## Step 5 flow

```text
question
  -> Step 4 retry loop runs the analysis code
  -> result table
  -> charts/plot.py builds a Plotly bar chart
  -> writing/summary.py asks Groq for 3 lines from the result rows
  -> try_chart.py prints the chart path and the summary
```

## Step 6 — Block unsafe operations

The model writes code. Our code decides what is allowed to run.

Step 6 blocks:

- imports
- `open()` and other file writes, such as `to_csv`
- file deletes
- network reads, such as `pd.read_csv('https://...')`
- SQL that is not a read-only `SELECT` or `WITH`

The sample CSV and SQLite files stay read-only. A normal analysis query still runs.

## Run Step 6

```powershell
cd "C:\AI Agents\data-analyst-agent"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python scripts/try_safety.py
```

You should see:

- blocked cases for `import`, `open`, `to_csv`, `read_csv`, `DELETE`, `DROP`, and `UPDATE`
- a safe revenue-by-region query that still returns 4 rows
- `Safety check: passed`

## Step 6 flow

```text
Python or SQL snippet
  -> safety.py inspects the code
  -> if it is unsafe, stop with a clear error
  -> if it is safe, the worker runs it
  -> the dataset is only read
```

## Step 7 — Show the code that ran

The user should be able to verify the answer.

The Streamlit page shows:

- the 3-line summary
- the chart
- the result table
- the exact Python or SQL that produced those numbers
- earlier failed attempts, if a retry happened

You can use the sample CSV, the sample SQLite file, or upload your own file.

## Run Step 7

First run the terminal check:

```powershell
cd "C:\AI Agents\data-analyst-agent"
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = "src"
python scripts/try_show_code.py
```

You should see the code that ran, the 3 summary lines, and `Show-code check: passed`.

Then start the page:

```powershell
streamlit run src/data_analyst_agent/ui/app.py
```

Open the local URL Streamlit prints, usually [http://127.0.0.1:8501](http://127.0.0.1:8501).

Keep **Sample CSV**, leave the question as `What is total revenue by region?`, and click **Analyze**.

You should see:

- a summary that names West as the highest region
- a bar chart
- a result table with the four region totals
- the code that ran, on the right

## Step 7 flow

```text
choose CSV or SQLite, then ask a question
  -> analyze_question() runs Steps 4 and 5
  -> the page shows summary, chart, and result table
  -> the page shows ran_code, the snippet that produced those numbers
```

## What each file does

| File | Job |
|---|---|
| `data/sample_sales.csv` | Sample sales orders. |
| `data/sample_sales.sqlite` | Same sales rows, plus a `products` table. Built by `scripts/build_sample_db.py`. |
| `src/data_analyst_agent/data/load.py` | Loads a CSV or one SQLite table into pandas. |
| `src/data_analyst_agent/data/profile.py` | Counts rows, columns, types, missing values, and sample rows. |
| `src/data_analyst_agent/data/schema.py` | Turns the profile into compact schema text for Groq. |
| `src/data_analyst_agent/config.py` | Reads `.env`: Groq key, model, timeout. |
| `src/data_analyst_agent/llm/client.py` | Sends a prompt to Groq and returns the reply text. |
| `src/data_analyst_agent/agent/code_writer.py` | Asks Groq to write Python or SQL from the schema. On a retry, it also sends the failed code and the error. |
| `src/data_analyst_agent/agent/loop.py` | Runs the code, and retries up to 3 times when the sandbox returns an error. |
| `src/data_analyst_agent/agent/analyze.py` | After a successful run, adds the chart and the 3-line summary. |
| `src/data_analyst_agent/sandbox/safety.py` | Blocks imports, file writes, deletes, network reads, and non-SELECT SQL. |
| `src/data_analyst_agent/sandbox/runner.py` | Checks safety, starts the worker, and stops it if the time limit is hit. |
| `src/data_analyst_agent/sandbox/worker.py` | Loads the file and runs the Python or SQL code. |
| `src/data_analyst_agent/charts/plot.py` | Builds a Plotly chart from the result table and saves HTML. |
| `src/data_analyst_agent/writing/summary.py` | Asks Groq for exactly 3 summary lines from the result rows. |
| `src/data_analyst_agent/ui/app.py` | Streamlit page. Shows the summary, chart, table, and the code that ran. |
| `scripts/try_profile.py` | Step 1 check. Prints the profile. No model is called. |
| `scripts/try_schema.py` | Step 2 check. Prints the schema, compares sizes, then asks Groq. |
| `scripts/try_run.py` | Step 3 check. Groq writes code, the sandbox runs it, and the known totals are checked. |
| `scripts/try_retry.py` | Step 4 check. Starts from broken SQL, sends the error back, and checks the repaired totals. |
| `scripts/try_chart.py` | Step 5 check. Runs the question, writes a chart, and checks the 3-line summary. |
| `scripts/try_safety.py` | Step 6 check. Confirms unsafe code is blocked and a read-only query still runs. |
| `scripts/try_show_code.py` | Step 7 check. Confirms the result includes the code that actually ran. |
| `output/` | Saved chart HTML files. Git ignores this folder. |
| `.env` | Local Groq key. Git ignores this file. |

## One file, step by step

### Step 1 example: `data/sample_sales.csv`

1. **`scripts/try_profile.py`**  
   You run the script. It asks `profile_source()` to inspect the file.

2. **`data/load.py`**  
   `source_kind()` sees `.csv`. `load_source()` reads the file with pandas.

3. **`data/profile.py`**  
   `profile_dataframe()` walks each column. It records the type, the missing count, and the first 5 rows.

4. **Back to `scripts/try_profile.py`**  
   `format_profile()` prints the result. You can read it without opening the CSV.

For SQLite, `list_tables()` finds `products` and `sales`. The profiler then repeats the same steps for each table.

### Step 2 example: `data/sample_sales.csv`

1. **`scripts/try_schema.py`**  
   You run the script. It asks `build_schema_text()` for a compact schema.

2. **`data/schema.py`**  
   This reuses the Step 1 profile. It writes column details and 5 sample rows. It does not copy all 40 orders.

3. **Size check in `try_schema.py`**  
   The script compares schema length with the full table length. It also checks that later row `1040` is absent from the schema.

4. **`llm/client.py`**  
   Groq receives the schema and the question `Which columns have missing values?`

5. **Back to `try_schema.py`**  
   The script prints Groq's answer. The full CSV was never sent.

### Step 3 example: `What is total revenue by region?`

1. **`scripts/try_run.py`**  
   You run the script. It sends the file path and the question to `write_analysis_code()`.

2. **`agent/code_writer.py`**  
   Groq sees the schema and the question. It returns JSON with `language` and `code`.

3. **`sandbox/runner.py`**  
   The runner starts `sandbox/worker.py` in a separate process. It waits up to 10 seconds.

4. **`sandbox/worker.py`**  
   For SQL on CSV, DuckDB reads the table as `sales`. For SQLite, the worker opens the database read-only. For Python, pandas loads `df`, or `sales` and `products`.

5. **Back to `try_run.py`**  
   The script prints the code and the result. Then it checks the four known region totals.

### Step 4 example: broken column `sales_amount`

1. **`scripts/try_retry.py`**  
   The script starts with SQL that uses `sales_amount`. It calls `run_with_retries()`.

2. **`sandbox/worker.py`**  
   The first run fails. The error says that `sales_amount` is not a column.

3. **`agent/loop.py`**  
   The loop keeps that error. Because retries remain, it asks Groq to repair the code.

4. **`agent/code_writer.py`**  
   Groq sees the schema, the question, the failed SQL, and the error. It writes new code, usually with `revenue`.

5. **Back to the sandbox**  
   The repaired code runs. `try_retry.py` prints both attempts and checks the known totals.

If every repair still fails, the loop stops after 3 retries and raises a retry-limit error.

### Step 5 example: `What is total revenue by region?`

1. **`scripts/try_chart.py`**  
   The script calls `analyze_question()`.

2. **`agent/loop.py`**  
   The retry loop writes and runs the analysis code, same as Step 4.

3. **`charts/plot.py`**  
   Our code reads the result rows. It uses `region` as the bar labels and `total_revenue` as the bar heights. It saves `output/sample_sales-csv-chart.html`.

4. **`writing/summary.py`**  
   Groq sees the question and the result rows only. It writes 3 lines, such as which region is highest.

5. **Back to `try_chart.py`**  
   The script prints the chart path and the 3 lines. Then it checks that the chart file exists and the summary has 3 lines.

### Step 6 example: `df.to_csv('hacked.csv')`

1. **`scripts/try_safety.py`**  
   The script sends an unsafe snippet to `check_code()` and then to the runner.

2. **`sandbox/safety.py`**  
   The checker reads the Python syntax tree. It sees `to_csv` and blocks the call.

3. **`sandbox/runner.py`**  
   The runner raises the same safety error. The worker never writes a file.

4. **Safe query**  
   `SELECT region, SUM(revenue) ...` still runs, because it only reads the data.

### Step 7 example: verify the answer

1. **`ui/app.py`**  
   You choose Sample CSV and click **Analyze**. The page calls `analyze_question()`.

2. **`agent/analyze.py`**  
   The retry loop runs the code. Then the chart and summary are created. The successful snippet is stored as `ran_code`.

3. **Back to `ui/app.py`**  
   The left side shows the summary, chart, and table. The right side shows `ran_code`.

4. **You check the answer**  
   If the table says West is 14330, the printed code should be the query or pandas line that computed those totals.

## What you should notice

- Step 1 prints a profile for a person. Step 2 rewrites that profile as schema text for the model.
- The schema includes row counts and missing counts. Those facts come from our code, not from Groq guessing.
- Sample rows help the model see value shapes, such as `region=North`.
- Later sales rows, such as order `1040`, stay out of the prompt.
- SQLite schema includes both `products` and `sales`.
- In Step 3, Groq writes the code. Our worker runs it. The printed totals must match the known answers.
- The printed code is the code that actually ran. Later steps will keep showing that code so you can verify the answer.
- In Step 4, a failure is information for the next attempt. The error text is what lets Groq change `sales_amount` to `revenue`.
- The loop is finite. One first try plus at most 3 retries.
- In Step 5, the chart comes from the result table. The summary also comes from that table, not from the full dataset.
- West has the highest revenue, 14330. A correct summary should be able to say that from the result rows.
- In Step 6, a prompt rule is not enough. `safety.py` is the real check before any code runs.
- Safe analysis still works. The known revenue-by-region query still returns the four totals.
- In Step 7, the page shows the code that ran. You can compare that code with the table and chart.

## Next step

The 7 build steps are done. Optional extras: 20 test questions with known answers, detect questions the data cannot answer, and export the analysis.
