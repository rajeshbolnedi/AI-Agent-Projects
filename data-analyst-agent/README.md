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
| `src/data_analyst_agent/agent/code_writer.py` | Asks Groq to write Python or SQL from the schema. |
| `src/data_analyst_agent/sandbox/runner.py` | Starts the worker and stops it if the time limit is hit. |
| `src/data_analyst_agent/sandbox/worker.py` | Loads the file and runs the Python or SQL code. |
| `scripts/try_profile.py` | Step 1 check. Prints the profile. No model is called. |
| `scripts/try_schema.py` | Step 2 check. Prints the schema, compares sizes, then asks Groq. |
| `scripts/try_run.py` | Step 3 check. Groq writes code, the sandbox runs it, and the known totals are checked. |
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

## What you should notice

- Step 1 prints a profile for a person. Step 2 rewrites that profile as schema text for the model.
- The schema includes row counts and missing counts. Those facts come from our code, not from Groq guessing.
- Sample rows help the model see value shapes, such as `region=North`.
- Later sales rows, such as order `1040`, stay out of the prompt.
- SQLite schema includes both `products` and `sales`.
- In Step 3, Groq writes the code. Our worker runs it. The printed totals must match the known answers.
- The printed code is the code that actually ran. Later steps will keep showing that code so you can verify the answer.

## Next step

Step 4 will send a code error back to Groq so it can fix the code, with a maximum of 3 retries.
