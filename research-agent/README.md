# Research Agent with Web Search

## System flow

```mermaid
flowchart LR
    A[1. User asks a question in ui/app.py or scripts/try_report.py] --> B[2. run_research starts the pipeline]
    B --> C[3. plan_search_queries writes 3-5 search queries]
    C --> D[4. collect_search_results reads cache or calls Tavily]
    D --> E[5. collect_pages fetches HTML and keeps clean text]
    E --> F{6. Is the page usable?}
    F -->|No| G[Drop it: duplicate_url, too_short, http_404, not_html]
    F -->|Yes| H[7. rank_pages puts docs and papers first]
    G --> I[8. extract_facts reads the first MAX_FACT_PAGES pages]
    H --> I
    I --> J[9. parse_fact_list keeps the fact and writes the real page URL]
    J --> K[10. write_report uses only those facts, with numbered citations]
    K --> L[11. check_report looks for disagreements and missing support]
    L --> M[12. save_report_markdown writes reports/*.md]
    M --> N[13. UI shows the answer, the check, and the sources]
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
    S7 --> S8[8. Rank sources, cache search, save Markdown]
```

## File flow

```mermaid
flowchart LR
    UI[ui/app.py or scripts/try_report.py] -->|1. question| PIPE[agents/pipeline.py]
    PIPE -->|2. load settings| CFG[config.py]
    CFG --> ENV[.env]
    ENV --> CFG
    CFG --> PIPE

    PIPE -->|3. question| PLAN[agents/planner.py]
    PLAN -->|4. QUERY_SYSTEM_PROMPT| LLM[llm/client.py]
    LLM --> GROQ[Groq]
    GROQ -->|5. JSON queries| LLM
    LLM --> PLAN
    PLAN -->|6. 3-5 queries| PIPE

    PIPE -->|7. queries| SEARCH[retrieval/search.py]
    SEARCH -->|8. cache hit?| CACHE[cache/search]
    CACHE -->|9. saved hits| SEARCH
    SEARCH -->|10. cache miss| TAV[Tavily]
    TAV -->|11. title, url, snippet| SEARCH
    SEARCH -->|12. hits| PIPE

    PIPE -->|13. hits| PAGES[retrieval/pages.py]
    PAGES -->|14. GET each URL| WEB[Web pages]
    WEB -->|15. HTML| PAGES
    PAGES -->|16. kept pages| TRUST[retrieval/trust.py]
    TRUST -->|17. ranked pages| PIPE

    PIPE -->|18. question and pages| FACTS[writing/facts.py]
    FACTS -->|19. FACT_SYSTEM_PROMPT| LLM
    LLM --> GROQ
    GROQ -->|20. JSON facts| LLM
    LLM --> FACTS
    FACTS -->|21. facts with source_url| PIPE

    PIPE -->|22. question and facts| REPORT[writing/report.py]
    REPORT -->|23. REPORT_SYSTEM_PROMPT| LLM
    LLM --> GROQ
    GROQ -->|24. cited report text| LLM
    LLM --> REPORT
    REPORT -->|25. report and sources| PIPE

    PIPE -->|26. report, facts, sources| CHECK[writing/check.py]
    CHECK -->|27. CHECK_SYSTEM_PROMPT| LLM
    LLM --> GROQ
    GROQ -->|28. disagreements and missing support| LLM
    LLM --> CHECK
    CHECK -->|29. check notes| PIPE

    PIPE -->|30. markdown| SAVE[storage/save.py]
    SAVE --> FILE[reports/*.md]
    FILE --> SAVE
    SAVE -->|31. saved path| PIPE
    PIPE -->|32. answer, check, sources| UI
```

## Design patterns

This project uses a small set of patterns. Each one has a job in the code.

```mermaid
flowchart LR
    UI[UI or try_report.py] --> FACADE[Facade: run_research]
    FACADE --> PIPE[Pipeline stages]
    PIPE --> PLAN[Plan queries]
    PLAN --> CACHE[Cache-aside search]
    CACHE --> FILTER[Filter junk pages]
    FILTER --> RANK[Rank by trust]
    RANK --> FACTS[Extract facts per page]
    FACTS --> REPORT[Write cited report]
    REPORT --> CHECK[Check citations and support]
    CHECK --> SAVE[Save Markdown]
```

### 1. Facade

The UI and `scripts/try_report.py` both call one function, `run_research()` in `agents/pipeline.py`.

That function hides planning, search, page cleaning, fact extraction, report writing, checking, and saving.

### 2. Pipeline

`run_research()` runs fixed stages in order:

1. plan queries
2. search
3. fetch and clean pages
4. rank pages
5. extract facts
6. write the report
7. check the report
8. save Markdown

Each stage receives the output of the stage before it. `agents/`, `retrieval/`, `writing/`, and `storage/` each own one part of that path.

### 3. Cache-aside

`search_web()` in `retrieval/search.py` looks in `cache/search` first.

On a cache hit, Tavily is skipped. On a cache miss, Tavily is called and the hits are saved for the next identical query.

### 4. Filter

`collect_pages()` keeps a page only when it is usable. It drops a hit for `missing_url`, `duplicate_url`, `fetch_failed`, `http_404`, `not_html`, or `too_short`.

Later stages read the kept pages. Dropped pages stay in `dropped` with a reason.

### 5. Source of truth

The model may write a fact and a URL. `parse_fact_list()` keeps the fact text and writes the fetched page URL into `source_url`.

`number_sources()` then builds the numbered Sources list from those real URLs.

### 6. Retry

If Groq returns HTTP 429, `ask_text()` waits and tries once more.

If fact JSON cannot be parsed, `extract_facts_from_page()` asks once more. The pipeline stays finite because each retry happens once.

## Simple questions

### 1. Why do we turn one question into 3-5 search queries?

One search of the original question can miss useful pages.

`plan_search_queries()` in `agents/planner.py` asks the model for 3 to 5 queries. `MIN_QUERIES=3` and `MAX_QUERIES=5`. `check_query_count()` keeps the list only when the count is in that range.

### 2. Why do we use Tavily?

Groq can write search queries. Groq does not search the live web.

`search_web()` in `retrieval/search.py` sends each query to Tavily. Tavily returns `title`, `url`, `content`, and `score`. `parse_search_hits()` stores `content` as `snippet`. `TAVILY_MAX_RESULTS=3` keeps 3 hits per query.

If `SEARCH_CACHE_ENABLED=1`, a repeated query is read from `cache/search` and Tavily is not called again.

### 3. Why do we fetch the full page if Tavily already gave a snippet?

A snippet is short. A report needs more page text.

`collect_pages()` in `retrieval/pages.py` downloads each URL with `fetch_html()`. `clean_html()` uses BeautifulSoup to remove tags such as `script`, `style`, `nav`, and `footer`. The clean text is stored in `text`.

### 4. Which pages do we drop?

`collect_pages()` drops a page when:
- the URL is missing: `missing_url`
- the URL was already seen: `duplicate_url`
- the download fails: `fetch_failed` or `http_404`
- the file is not HTML: `not_html`
- the clean text is shorter than `MIN_PAGE_CHARS=400`: `too_short`

`normalize_url()` treats `https://Example.com/rag/#top` and `https://example.com/rag` as the same page.

### 5. Why rank sources before extracting facts?

`MAX_FACT_PAGES=5` reads only the first kept pages. If those first pages are forums, the facts come from weaker sources.

`rank_pages()` in `retrieval/trust.py` sorts pages by `trust_score()`. Docs and papers score high. Forums such as LinkedIn and Reddit score low. `extract_facts()` then reads the stronger pages first.

### 6. Why extract facts before writing the report?

Cleaned page text is still long. It can include menus and extra sentences.

`extract_facts()` in `writing/facts.py` reads the first `MAX_FACT_PAGES=5` ranked pages. The model writes short facts. `parse_fact_list()` keeps the fact text and writes the real page URL into `source_url`.

The report is allowed to use only these facts.

### 7. Why does our code write the source URL, if the model also returns one?

The model can mistype a URL. One live reply changed `www.linkedin.com` into `www LinkedIn.com`.

The page we fetched is the source of truth. `parse_fact_list()` always stores that page URL on the fact.

### 8. How do numbered citations work?

`number_sources()` in `writing/report.py` gives each unique URL a number: `[1]`, `[2]`, `[3]`.

Two facts from the same page share the same number. The model writes claims with those numbers. `format_report_markdown()` then adds:

```text
## Sources
[1] https://...
[2] https://...
```

Our code writes the Sources list. The citation numbers stay tied to real URLs.

### 9. What does the check step do?

`check_report()` in `writing/check.py` looks for two problems:
- sources disagree
- a claim has no support

`find_citation_problems()` is our code. It flags a report with no citations, a citation number with no source, and a long sentence with no `[1]`-style citation.

Then the model reads the report and the facts. It returns `disagreements` and `missing_support`. If both lists are empty, the check says: `No disagreements found. The report claims have support.`

### 10. What does the UI show?

`ui/app.py` asks for a question and calls `run_research()`.

The left side shows the answer and the check. The right side shows the sources next to the answer: citation number, title, trust label, URL, and the facts from that source.

## Architect questions

### 1. Where is the trust boundary between the model and our code?

The model may write queries, facts, report sentences, and check notes.

Our code must:
- check the query count in `check_query_count()`
- keep only hits with a URL in `parse_search_hits()`
- drop junk pages in `collect_pages()`
- rank pages in `rank_pages()`
- write the real `source_url` in `parse_fact_list()`
- build the numbered Sources list in `number_sources()`
- check citation numbers in `find_citation_problems()`

We trust the model to propose language. We do not trust the model to be the only record of the source URL.

### 2. Why is a prompt rule not enough protection?

`FACT_SYSTEM_PROMPT` tells the model to copy `source_url` exactly. The model can still change the URL or return broken JSON.

`parse_fact_list()` ignores the model URL and stores the fetched page URL. `_load_json_object()` tries to read the JSON, and `extract_facts_from_page()` retries once if parsing fails.

### 3. What is the contract of one research run?

`run_research()` receives a question string.

It returns:
- `queries`
- `hits`
- `pages`
- `dropped`
- `facts`
- `report`
- `sources`
- `numbered_facts`
- `check`
- `markdown`
- `saved_path`

`ui/app.py` and `scripts/try_report.py` both call this same function.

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

The UI keeps the last result in `st.session_state["result"]`.

Search cache lives in `cache/search`. Saved reports live in `reports/`. Settings come from `.env` through `get_settings()`.

The agent does not keep a long chat history. Each Research click is one new run.

### 7. What is the failure policy for search, pages, and the model?

If Tavily fails, `search_web()` raises `SearchCallError`.

If one page fails, `collect_pages()` drops that page and continues with the other hits.

If Groq returns HTTP 429, `ask_text()` waits and tries once more.

If `GROQ_API_KEY` or `TAVILY_API_KEY` is missing, the run stops with a clear message.

If the UI run fails, `ui/app.py` shows `The research run failed. Please try again.`

### 8. What must never appear in git?

`GROQ_API_KEY`, `TAVILY_API_KEY`, and `.env` must stay out of git.

`.env.example` shows the setting names with empty keys. `.gitignore` ignores `.env`, `cache/*`, and `reports/*.md`.

### 9. Where can the pipeline keep a weak source even when it succeeds?

`rank_pages()` prefers docs and papers, but a topic may have no high-trust page. Then medium sources still get used.

`trust_score()` is a host rule. It does not read the page quality. A `.edu` page can still be thin, and a company blog can still be useful.

### 10. What can the check step miss?

`find_citation_problems()` can see a missing `[1]`. It cannot know whether the cited fact is true.

The model check can miss a subtle disagreement. If the check reply is not valid JSON, `parse_check_notes()` adds `The check reply was not valid JSON.`

### 11. What changes when two people use the UI at once?

Each Streamlit session keeps its own `st.session_state["result"]`.

`cache/search`, `reports/`, `GROQ_API_KEY`, and `TAVILY_API_KEY` are shared. There is no login.

### 12. If this had to run in production next month, what is the architecture sequence?

Keep the same pipeline: queries, search, clean pages, rank sources, facts with URLs, cited report, check, UI.

Then add tests, login, stronger source ranking, a shared cache, rate-limit queues, and an API in front of `run_research()`.

The model should stay the writer of queries, facts, report sentences, and check notes. Our code should stay the owner of URLs, dropped pages, citation numbers, cache files, and saved reports.

## Run the app

```powershell
cd "C:\AI Agents\research-agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
copy .env.example .env
```

Put your Groq key in `.env` as `GROQ_API_KEY`. Put your Tavily key in `.env` as `TAVILY_API_KEY`. Tavily has a free plan with no credit card. On the Tavily plan screen, choose **Continue on Free**.

Start the UI:

```powershell
streamlit run src/research_agent/ui/app.py
```

Open the local URL Streamlit prints, usually [http://127.0.0.1:8501](http://127.0.0.1:8501).

Type a question such as `What is retrieval-augmented generation?` and click **Research**. The page shows the answer, the check, and the sources.

To run the same pipeline in the terminal:

```powershell
python scripts/try_report.py
```

To check one earlier step:

```powershell
python scripts/try_queries.py
python scripts/try_search.py
python scripts/try_pages.py
python scripts/try_facts.py
```

## The big idea

Think of the model as a writer, and the web as the source of facts.

1. The model turns the question into search queries.
2. Tavily finds pages. A repeated query can come from cache.
3. Our code downloads those pages, keeps clean text, and ranks stronger sources first.
4. The model extracts facts from that text.
5. Our code keeps the real URL on every fact.
6. The model writes a short report from those facts, with citation numbers.
7. Our code adds the Sources list and checks for disagreements or missing support.
8. The UI shows the sources next to the answer. The report is also saved as Markdown.

```text
Question: What is retrieval-augmented generation?
Queries: 3 to 5 search phrases
Search: Tavily hits with URLs
Pages: cleaned text, ranked by trust
Facts: RAG retrieves documents before answering.  source_url=https://...
Report: RAG retrieves documents before answering [1].
Check: No disagreements found. The report claims have support.
Sources: [1] https://...
```

The report should not invent a claim that is missing from the fact list.

## How it was built

We built this one step at a time. All 7 steps are done, plus ranking, cache, and saved reports.

### Step 1 — Turn the question into 3-5 search queries

We asked the model for search queries, then checked the list.

`plan_search_queries()` sends `QUERY_SYSTEM_PROMPT` and the question to `ask_text()`. `parse_query_list()` reads `{"queries": [...]}`. `check_query_count()` keeps 3 to 5 queries.

```powershell
python scripts/try_queries.py
```

Files: `src/research_agent/agents/planner.py`, `src/research_agent/llm/client.py`, `src/research_agent/config.py`

### Step 2 — Call a search API and collect the top results

We sent each query to Tavily and kept the top hits.

`collect_search_results()` calls `search_web()` once per query. Each hit has `query`, `title`, `url`, `snippet`, and `score`.

```powershell
python scripts/try_search.py
```

File: `src/research_agent/retrieval/search.py`

### Step 3 — Fetch and clean the page text, and drop junk

We downloaded each hit, cleaned the HTML, and dropped pages we could not use.

`collect_pages()` uses `normalize_url()`, `fetch_html()`, and `clean_html()`. Dropped pages keep a reason, such as `duplicate_url` or `too_short`.

```powershell
python scripts/try_pages.py
```

File: `src/research_agent/retrieval/pages.py`

### Step 4 — Extract facts, each with its source URL

We asked the model to read one cleaned page at a time and write short facts.

`extract_facts()` reads up to `MAX_FACT_PAGES` pages. `parse_fact_list()` keeps the fact text and writes the real page URL into `source_url`.

```powershell
python scripts/try_facts.py
```

File: `src/research_agent/writing/facts.py`

### Step 5 — Write the final report with numbered citations

We numbered the source URLs, asked the model to write from the facts only, and added a Sources list.

`write_report()` calls `number_sources()`, then `ask_text()` with `REPORT_SYSTEM_PROMPT`. `format_report_markdown()` adds `## Sources`.

File: `src/research_agent/writing/report.py`

### Step 6 — Check disagreements and missing support

We added a check after the draft report.

`check_report()` runs `find_citation_problems()`, then asks the model with `CHECK_SYSTEM_PROMPT`. The markdown gets a `## Check` section.

File: `src/research_agent/writing/check.py`

### Step 7 — Show the sources next to the answer in the UI

The Streamlit page calls `run_research()` and shows the answer, the check, and the sources.

```powershell
streamlit run src/research_agent/ui/app.py
```

File: `src/research_agent/ui/app.py`

### After step 7 — Rank sources, cache search, save Markdown

`rank_pages()` puts docs and papers above forums. `search_web()` stores Tavily hits in `cache/search`. `save_report_markdown()` writes each finished report to `reports/`.

Files: `src/research_agent/retrieval/trust.py`, `src/research_agent/retrieval/search.py`, `src/research_agent/storage/save.py`, `src/research_agent/agents/pipeline.py`

## What each file does

| File | Job |
|---|---|
| `ui/app.py` | Asks for a question, then shows the answer, the check, and the sources. |
| `agents/pipeline.py` | Runs `run_research()`: plan, search, read, rank, extract, write, check, save. |
| `agents/planner.py` | Turns the question into 3-5 search queries. |
| `retrieval/search.py` | Calls Tavily, or reads `cache/search` for a repeated query. |
| `retrieval/pages.py` | Fetches pages, cleans HTML, drops duplicates and junk. |
| `retrieval/trust.py` | Ranks pages so docs and papers come before forums. |
| `writing/facts.py` | Extracts facts and writes the real page URL on each fact. |
| `writing/report.py` | Numbers the sources and writes the cited report. |
| `writing/check.py` | Says so when citations are missing or sources disagree. |
| `storage/save.py` | Writes the finished report to `reports/`. |
| `llm/client.py` | Sends a prompt to Groq and returns model text. |
| `config.py` | Reads `.env` settings. |
| `.env` | Local secrets and settings. Git ignores this file. |
| `scripts/try_queries.py` | Step 1 check. |
| `scripts/try_search.py` | Step 2 check. |
| `scripts/try_pages.py` | Step 3 check. |
| `scripts/try_facts.py` | Step 4 check. |
| `scripts/try_report.py` | Full pipeline check. |

## One question, file by file

Example: `What is retrieval-augmented generation?`

1. **`ui/app.py` or `scripts/try_report.py`**  
   You enter the question. Both call `run_research()`.

2. **`agents/pipeline.py`**  
   The pipeline loads settings from `config.py` and starts the steps in order.

3. **`agents/planner.py`**  
   `plan_search_queries()` asks Groq for 3 to 5 queries.

4. **`retrieval/search.py`**  
   `collect_search_results()` reads `cache/search` when the query was seen before. Otherwise it calls Tavily and saves the hits.

5. **`retrieval/pages.py`**  
   `collect_pages()` downloads each unique URL, cleans the HTML, and drops junk pages.

6. **`retrieval/trust.py`**  
   `rank_pages()` sorts the kept pages. Docs and papers move ahead of forums.

7. **`writing/facts.py`**  
   `extract_facts()` sends the first 5 ranked pages to Groq, one page at a time. Each kept fact gets the real page URL.

8. **`writing/report.py`**  
   `number_sources()` gives each URL a citation number. The model writes the report from the numbered facts.

9. **`writing/check.py`**  
   `check_report()` looks for missing citations and asks the model whether sources disagree.

10. **`storage/save.py`**  
    `save_report_markdown()` writes `reports/<time>-<question>.md`.

11. **Back to `ui/app.py`**  
    The page shows the answer, the check result, and the sources with their facts.

If a page returns `http_404`, `retrieval/pages.py` drops that page and the later steps continue with the kept pages.

If Groq returns HTTP 429, `ask_text()` waits and tries once more.

## Project files

```text
prompts/                    query, fact, report, and check prompts
src/research_agent/
  config.py                 settings from .env
  llm/client.py             talk to Groq
  agents/planner.py         Step 1: search queries
  retrieval/search.py       Step 2: Tavily hits and cache
  retrieval/pages.py        Step 3: fetch and clean pages
  retrieval/trust.py        rank sources
  writing/facts.py          Step 4: facts with source URLs
  writing/report.py         Step 5: cited report
  writing/check.py          Step 6: disagreements and missing support
  guardrails/citations.py   citation checks owned by our code
  ui/app.py                 Step 7: Streamlit screen
  storage/save.py           save Markdown reports
  agents/pipeline.py        run_research()
cache/search/               saved Tavily hits
reports/                    saved Markdown reports
scripts/try_queries.py      Step 1 check
scripts/try_search.py       Step 2 check
scripts/try_pages.py        Step 3 check
scripts/try_facts.py        Step 4 check
scripts/try_report.py       full pipeline check
tests/                      offline unit checks
evals/                      live question checks
```
