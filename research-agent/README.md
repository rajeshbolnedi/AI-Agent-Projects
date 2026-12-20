# Research Agent with Web Search

## System flow

```mermaid
flowchart LR
    A[1. User runs try_report.py with a question] --> B[2. plan_search_queries writes 3-5 search queries]
    B --> C[3. collect_search_results calls Tavily for each query]
    C --> D[4. collect_pages fetches HTML and keeps clean text]
    D --> E{5. Is the page usable?}
    E -->|No| F[Drop it: duplicate_url, too_short, http_404, not_html]
    E -->|Yes| G[6. Keep the page text and URL]
    F --> H[7. extract_facts reads the first MAX_FACT_PAGES pages]
    G --> H
    H --> I[8. Model writes facts from one page]
    I --> J[9. parse_fact_list keeps the fact and writes the real page URL]
    J --> K[10. number_sources gives each URL a citation number]
    K --> L[11. write_report asks the model to use only those facts]
    L --> M[12. format_report_markdown adds the Sources list]
    M --> N[13. Terminal prints the cited report]
```

## Implementation flow

```mermaid
flowchart LR
    S1[1. Turn the question into 3-5 search queries] --> S2[2. Call Tavily and collect top results]
    S2 --> S3[3. Fetch and clean page text, drop junk]
    S3 --> S4[4. Extract facts, each with its source URL]
    S4 --> S5[5. Write the report with numbered citations]
    S5 --> S6[6. Check disagreements and missing support]
    S6 --> S7[7. Show sources next to the answer in the UI]
```

Steps 1 to 5 are done. Steps 6 and 7 are not built yet.

## File flow

```mermaid
flowchart LR
    TRY[try_report.py] -->|1. question| PLAN[planner.py]
    PLAN -->|2. load settings| CFG[config.py]
    CFG --> ENV[.env]
    ENV --> CFG
    CFG --> PLAN

    PLAN -->|3. QUERY_SYSTEM_PROMPT and question| LLM[llm/client.py]
    LLM --> GROQ[Groq]
    GROQ -->|4. JSON queries| LLM
    LLM --> PLAN
    PLAN -->|5. 3-5 queries| TRY

    TRY -->|6. queries| SEARCH[search.py]
    SEARCH -->|7. search request| TAV[Tavily]
    TAV -->|8. title, url, snippet| SEARCH
    SEARCH -->|9. hits| TRY

    TRY -->|10. hits| PAGES[pages.py]
    PAGES -->|11. GET each URL| WEB[Web pages]
    WEB -->|12. HTML| PAGES
    PAGES -->|13. kept pages and dropped pages| TRY

    TRY -->|14. question and pages| FACTS[facts.py]
    FACTS -->|15. FACT_SYSTEM_PROMPT and one page| LLM
    LLM --> GROQ
    GROQ -->|16. JSON facts| LLM
    LLM --> FACTS
    FACTS -->|17. facts with source_url| TRY

    TRY -->|18. question and facts| REPORT[report.py]
    REPORT -->|19. number_sources| REPORT
    REPORT -->|20. REPORT_SYSTEM_PROMPT and numbered facts| LLM
    LLM --> GROQ
    GROQ -->|21. report text with citations| LLM
    LLM --> REPORT
    REPORT -->|22. markdown report and Sources| TRY
```

## Simple questions

### 1. Why do we turn one question into 3-5 search queries?

One search of the original question can miss useful pages.

`plan_search_queries()` in `planner.py` asks the model for 3 to 5 queries. `MIN_QUERIES=3` and `MAX_QUERIES=5`. `check_query_count()` keeps the list only when the count is in that range.

Example question: `What is retrieval-augmented generation?`

The model may return queries such as:
- `what is retrieval-augmented generation RAG`
- `RAG vs fine-tuning LLMs`
- `retrieval-augmented generation architecture`

### 2. Why do we use Tavily?

Groq can write search queries. Groq does not search the live web.

`search_web()` in `search.py` sends each query to Tavily. Tavily returns `title`, `url`, `content`, and `score`. `parse_search_hits()` stores `content` as `snippet`. `TAVILY_MAX_RESULTS=3` keeps 3 hits per query.

### 3. Why do we fetch the full page if Tavily already gave a snippet?

A snippet is short. A report needs more page text.

`collect_pages()` in `pages.py` downloads each URL with `fetch_html()`. `clean_html()` uses BeautifulSoup to remove tags such as `script`, `style`, `nav`, and `footer`. The clean text is stored in `text`.

### 4. Which pages do we drop?

`collect_pages()` drops a page when:
- the URL is missing: `missing_url`
- the URL was already seen: `duplicate_url`
- the download fails: `fetch_failed` or `http_404`
- the file is not HTML: `not_html`
- the clean text is shorter than `MIN_PAGE_CHARS=400`: `too_short`

`normalize_url()` treats `https://Example.com/rag/#top` and `https://example.com/rag` as the same page.

### 5. Why extract facts before writing the report?

Cleaned page text is still long. It can include menus and extra sentences.

`extract_facts()` in `facts.py` reads the first `MAX_FACT_PAGES=5` kept pages. The model writes short facts. `parse_fact_list()` keeps the fact text and writes the real page URL into `source_url`.

The report is allowed to use only these facts.

### 6. Why does our code write the source URL, if the model also returns one?

The model can mistype a URL. One live reply changed `www.linkedin.com` into `www LinkedIn.com`.

The page we fetched is the source of truth. `parse_fact_list()` always stores that page URL on the fact.

### 7. How do numbered citations work?

`number_sources()` in `report.py` gives each unique URL a number: `[1]`, `[2]`, `[3]`.

Two facts from the same page share the same number. The model writes claims with those numbers. `format_report_markdown()` then adds:

```text
## Sources
[1] https://...
[2] https://...
```

Our code writes the Sources list. The citation numbers stay tied to real URLs.

### 8. Why can `try_report.py` take a while?

One question runs many network calls:
- 1 Groq call for queries
- 1 Tavily call per query
- 1 download per unique URL
- 1 Groq call per fact page, up to `MAX_FACT_PAGES=5`
- 1 Groq call to write the report

`extract_facts()` also waits 2 seconds between pages, so Groq is less likely to return HTTP 429.

## Architect questions

### 1. Where is the trust boundary between the model and our code?

The model may write queries, facts, and report sentences.

Our code must:
- check the query count in `check_query_count()`
- keep only hits with a URL in `parse_search_hits()`
- drop junk pages in `collect_pages()`
- write the real `source_url` in `parse_fact_list()`
- build the numbered Sources list in `number_sources()`

We trust the model to propose language. We do not trust the model to be the only record of the source URL.

### 2. Why is a prompt rule not enough protection?

`FACT_SYSTEM_PROMPT` tells the model to copy `source_url` exactly. The model can still change the URL or return broken JSON.

`parse_fact_list()` ignores the model URL and stores the fetched page URL. `_load_json_object()` tries to read the JSON, and `extract_facts_from_page()` retries once if parsing fails.

### 3. What is the contract of one research run today?

`try_report.py` receives a question string.

It returns printed output:
- `FACTS`
- `SOURCES`
- markdown from `write_report()`, with the report text and `## Sources`

`write_report()` itself returns `question`, `report`, `sources`, `numbered_facts`, and `markdown`.

### 4. Why write the report from facts, instead of sending the full pages to the model?

Full pages are long, noisy, and expensive. `FACT_PAGE_CHARS=2500` already cuts each page before fact extraction.

Facts are short, tied to a URL, and easier to cite. Step 5 tells the model: use ONLY the facts in the fact list.

### 5. How does the pipeline stay finite?

- `MAX_QUERIES=5`
- `TAVILY_MAX_RESULTS=3`
- `MAX_PAGE_CHARS=8000`
- `MAX_FACT_PAGES=5`
- `MAX_FACTS_PER_PAGE=3`
- page download timeout: `PAGE_TIMEOUT_SECONDS=15`
- Groq timeout: `GROQ_TIMEOUT_SECONDS=30`

These limits keep one question from searching, downloading, or calling the model forever.

### 6. What state does the agent keep?

Today the pipeline is a command-line run. It does not keep a chat history.

Each `try_*.py` script starts from the question, runs the steps it needs, and prints the result. Settings come from `.env` through `get_settings()`.

### 7. What is the failure policy for search, pages, and the model?

If Tavily fails, `search_web()` raises `SearchCallError`.

If one page fails, `collect_pages()` drops that page and continues with the other hits.

If Groq returns HTTP 429, `extract_facts()` and `write_report()` wait 12 seconds and try again.

If `GROQ_API_KEY` or `TAVILY_API_KEY` is missing, the run stops with a clear message.

### 8. What must never appear in git?

`GROQ_API_KEY`, `TAVILY_API_KEY`, and `.env` must stay out of git.

`.env.example` shows the setting names with empty keys. `.gitignore` ignores `.env`.

### 9. Where can the pipeline keep a weak source even when it succeeds?

Step 3 drops short pages and failed downloads. It can still keep a LinkedIn page that has enough characters, including sign-in text.

`MAX_FACT_PAGES=5` uses the first kept pages. It does not yet rank docs and papers above forums. That ranking is one of the later extras.

### 10. What would Step 6 need to check?

Step 6 is not built yet. It should read the extracted facts and the report, then say so when:
- two sources disagree
- a claim has no supporting fact

Until that step exists, `try_report.py` prints the cited report and does not add a disagreement check.

### 11. What changes when we add the Streamlit UI in Step 7?

The same functions should stay in place: `plan_search_queries()`, `collect_search_results()`, `collect_pages()`, `extract_facts()`, and `write_report()`.

The UI would collect the question, run those functions, and show the report with sources next to the answer. There is no `ui.py` in this project yet.

### 12. If this had to run in production next month, what is the architecture sequence?

Keep the same pipeline: queries, search, clean pages, facts with URLs, cited report.

Then add Step 6, Step 7, tests, source ranking, search cache, saved Markdown reports, rate-limit handling, and an API in front of the pipeline.

The model should stay the writer of queries, facts, and report sentences. Our code should stay the owner of URLs, dropped pages, and citation numbers.

## Run the report

```powershell
cd "C:\AI Agents\research-agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
```

Put your Groq key in `.env` as `GROQ_API_KEY`. Put your Tavily key in `.env` as `TAVILY_API_KEY`. Tavily has a free plan with no credit card. On the Tavily plan screen, choose **Continue on Free**.

Then run the full Step 5 check:

```powershell
python try_report.py
```

You can also pass your own question:

```powershell
python try_report.py "How do heat pumps work in cold climates?"
```

The terminal prints the fact count, the source count, the report, and the numbered Sources list.

To check one earlier step:

```powershell
python try_queries.py
python try_search.py
python try_pages.py
python try_facts.py
```

## The big idea

Think of the model as a writer, and the web as the source of facts.

1. The model turns the question into search queries.
2. Tavily finds pages.
3. Our code downloads those pages and keeps clean text.
4. The model extracts facts from that text.
5. Our code keeps the real URL on every fact.
6. The model writes a short report from those facts, with citation numbers.
7. Our code adds the Sources list.

```text
Question: What is retrieval-augmented generation?
Queries: 3 to 5 search phrases
Search: Tavily hits with URLs
Pages: cleaned text
Facts: RAG retrieves documents before answering.  source_url=https://...
Report: RAG retrieves documents before answering [1].
Sources: [1] https://...
```

The report should not invent a claim that is missing from the fact list.

## How it was built

We built this one step at a time. Steps 1 to 5 are done.

### Step 1 — Turn the question into 3-5 search queries

We asked the model for search queries, then checked the list.

`plan_search_queries()` sends `QUERY_SYSTEM_PROMPT` and the question to `ask_text()`. `parse_query_list()` reads `{"queries": [...]}`. `check_query_count()` keeps 3 to 5 queries.

```powershell
python try_queries.py
```

Files: `src/research_agent/planner.py`, `src/research_agent/llm/client.py`, `src/research_agent/config.py`

### Step 2 — Call a search API and collect the top results

We sent each query to Tavily and kept the top hits.

`collect_search_results()` calls `search_web()` once per query. Each hit has `query`, `title`, `url`, `snippet`, and `score`.

```powershell
python try_search.py
```

File: `src/research_agent/search.py`

### Step 3 — Fetch and clean the page text, and drop junk

We downloaded each hit, cleaned the HTML, and dropped pages we could not use.

`collect_pages()` uses `normalize_url()`, `fetch_html()`, and `clean_html()`. Dropped pages keep a reason, such as `duplicate_url` or `too_short`.

```powershell
python try_pages.py
```

File: `src/research_agent/pages.py`

### Step 4 — Extract facts, each with its source URL

We asked the model to read one cleaned page at a time and write short facts.

`extract_facts()` reads up to `MAX_FACT_PAGES` pages. `parse_fact_list()` keeps the fact text and writes the real page URL into `source_url`.

```powershell
python try_facts.py
```

File: `src/research_agent/facts.py`

### Step 5 — Write the final report with numbered citations

We numbered the source URLs, asked the model to write from the facts only, and added a Sources list.

`write_report()` calls `number_sources()`, then `ask_text()` with `REPORT_SYSTEM_PROMPT`. `format_report_markdown()` adds `## Sources`.

```powershell
python try_report.py
```

File: `src/research_agent/report.py`

### Step 6 — Check disagreements and missing support

Not built yet. If sources disagree, or a claim has no support, the agent should say so.

### Step 7 — Show the sources next to the answer in the UI

Not built yet. The project card uses Streamlit for this screen.

## What each file does

| File | Job |
|---|---|
| `try_report.py` | Runs Steps 1 to 5 and prints the cited report. |
| `planner.py` | Turns the question into 3-5 search queries. |
| `search.py` | Calls Tavily and keeps title, URL, snippet, and score. |
| `pages.py` | Fetches pages, cleans HTML, drops duplicates and junk. |
| `facts.py` | Extracts facts and writes the real page URL on each fact. |
| `report.py` | Numbers the sources and writes the cited report. |
| `llm/client.py` | Sends a prompt to Groq and returns model text. |
| `config.py` | Reads `.env` settings. |
| `.env` | Local secrets and settings. Git ignores this file. |
| `try_queries.py` | Step 1 check. |
| `try_search.py` | Step 2 check. |
| `try_pages.py` | Step 3 check. |
| `try_facts.py` | Step 4 check. |

## One question, file by file

Example: `What is retrieval-augmented generation?`

1. **`try_report.py`**  
   You run the script. It calls `plan_search_queries("What is retrieval-augmented generation?")`.

2. **`planner.py`**  
   The planner loads settings from `config.py` and asks the model for queries.

3. **`llm/client.py`**  
   `ask_text()` sends `QUERY_SYSTEM_PROMPT` and the question to Groq. The model returns JSON queries. The planner keeps 3 to 5 of them.

4. **`search.py`**  
   `collect_search_results()` sends each query to Tavily. Each query keeps up to `TAVILY_MAX_RESULTS=3` hits.

5. **`pages.py`**  
   `collect_pages()` downloads each unique URL, cleans the HTML, and drops junk pages.

6. **`facts.py`**  
   `extract_facts()` sends the first 5 kept pages to Groq, one page at a time. Each kept fact gets the real page URL.

7. **`report.py`**  
   `number_sources()` gives each URL a citation number. The model writes the report from the numbered facts. `format_report_markdown()` adds the Sources list.

8. **Back to `try_report.py`**  
   The script prints the fact count, the source count, and the markdown report.

If a page returns `http_404`, `pages.py` drops that page and the later steps continue with the kept pages.

If Groq returns HTTP 429 during fact extraction or report writing, the code waits 12 seconds and tries again.

## Project files

```text
src/research_agent/
  config.py          settings from .env
  llm/client.py      talk to Groq
  planner.py         Step 1: search queries
  search.py          Step 2: Tavily hits
  pages.py           Step 3: fetch and clean pages
  facts.py           Step 4: facts with source URLs
  report.py          Step 5: cited report
try_queries.py       Step 1 check
try_search.py        Step 2 check
try_pages.py         Step 3 check
try_facts.py         Step 4 check
try_report.py        Step 5 check
```
