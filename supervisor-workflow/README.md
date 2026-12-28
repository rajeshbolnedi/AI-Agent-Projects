# Supervisor Multi-Agent Workflow

Learning rebuild of a support desk. A supervisor reads one customer request and sends it to billing, technical, or sales. The specialist looks up a local record and returns to the supervisor. Stage 1 built that graph. Stage 2 lets Groq make the routing decision. Stage 3 saves a Postgres checkpoint after each node. Stage 4 stops a run and resumes it from that checkpoint. Stage 5 retries a failed call, falls back when routing still fails, and writes each specialist result once. Stage 6 stops a run that takes too many steps or spends too much. Stage 7 pauses before billing until a person approves or rejects that lookup. Stage 8 prints the graph and scores 30 routing requests. Stage 9 serves the workflow over FastAPI and caches short-lived run views in Redis.

This project uses LangGraph, Pydantic, Groq, Postgres, FastAPI, and Redis. Specialists still look up local JSON files.

The package is grouped by job: `models/` for shapes and state, `storage/` for Postgres and Redis, `api/` for HTTP and run handling, `agents/` for the graph, `llm/` for Groq, and `guardrails/` for retries and caps. `config.py` and `prompts.py` stay at the package root because every layer uses them.

## System flow

```mermaid
flowchart LR
    A[1. API or check script sends one customer request] --> B[2. start_run or run_request starts the compiled graph]
    B --> C[3. START enters the supervisor]
    C --> D{4. Step cap or cost cap already hit?}
    D -->|Yes| Z[Stop with the cap reason]
    D -->|No| E{5. Did a specialist already answer?}
    E -->|No| F[6. Supervisor loads route_prompt.txt and asks Groq]
    F --> G[7. Parse the reply into RouteDecision and add token cost]
    G --> H{8. Which specialist?}
    H -->|billing| Q[9. Approval pauses and waits for yes or no]
    Q -->|yes| I[10. Billing looks up data/billing.json]
    Q -->|no| Z
    H -->|technical| J[10. Technical looks up data/technical.json]
    H -->|sales| K[10. Sales looks up data/sales.json]
    I --> L[11. Specialist appends its result and returns to the supervisor]
    J --> L
    K --> L
    L --> C
    E -->|Yes| M[12. Supervisor writes FINISH and copies the specialist summary]
    M --> N[13. route_next maps FINISH to END]
    Z --> N
    N --> O[14. Postgres keeps the last checkpoint for this thread_id]
    O --> R[15. Redis stores the short-lived run view]
    R --> P[16. Caller reads status, path, answer, and source]
```

## Implementation flow

```mermaid
flowchart LR
    S1[1. Define roles, schemas, and shared graph state] --> S2[2. Add billing, technical, and sales lookup nodes]
    S2 --> S3[3. Add a keyword supervisor that writes RouteDecision]
    S3 --> S4[4. Wire START, specialists, and FINISH in LangGraph]
    S4 --> S5[5. Run three sample requests and print the path]
    S5 --> S6[6. Ask Groq for a structured RouteDecision]
    S6 --> S7[7. Save Postgres checkpoints after each node]
    S7 --> S8[8. Stop after a node and resume from the checkpoint]
    S8 --> S9[9. Retry failed calls, fall back, and write each result once]
    S9 --> S10[10. Stop a run at the step cap or cost cap]
    S10 --> S11[11. Pause before billing and wait for approval]
    S11 --> S12[12. Draw the graph and score 30 routing requests]
    S12 --> S13[13. Serve the workflow with FastAPI and cache runs in Redis]
```

## File flow

```mermaid
flowchart LR
    API[api/app.py POST /runs] -->|1. request| RUNS[api/runs.py start_run]
    TRY[scripts/try_api.py] --> API
    RUNS -->|2. thread_id and request| RUN[agents/graph.py run_request]
    RUN -->|3. empty path and results| GRAPH[compiled StateGraph]
    GRAPH -->|4. START| SUP[agents/supervisor.py]
    SUP -->|5. load routing rules| PROMPT[prompts/route_prompt.txt]
    PROMPT --> SUP
    SUP -->|6. load settings| CFG[config.py]
    CFG --> ENV[.env or env]
    ENV --> CFG
    CFG --> SUP
    SUP -->|7. system prompt and request| LLM[llm/client.py]
    LLM --> GROQ[Groq]
    GROQ -->|8. JSON next_agent and reason| LLM
    LLM --> SUP
    SUP -->|9. RouteDecision| ROUTE[agents/graph.py route_next]
    ROUTE -->|10. billing| APPROVE[agents/approval.py]
    APPROVE -->|11. yes| BILL[agents/billing.py]
    ROUTE -->|10. technical| TECH[agents/technical.py]
    ROUTE -->|10. sales| SALES[agents/sales.py]
    BILL --> BDATA[data/billing.json]
    TECH --> TDATA[data/technical.json]
    SALES --> SDATA[data/sales.json]
    BDATA --> BILL
    TDATA --> TECH
    SDATA --> SALES
    BILL -->|12. SpecialistResult| GRAPH
    TECH -->|12. SpecialistResult| GRAPH
    SALES -->|12. SpecialistResult| GRAPH
    GRAPH -->|13. second supervisor visit| SUP
    SUP -->|14. FINISH and answer| ROUTE
    ROUTE -->|15. END| RUN
    GRAPH -->|16. save checkpoint| PG[(Postgres)]
    RUNS -->|17. public run view| CACHE[storage/cache.py]
    CACHE --> REDIS[(Redis)]
    RUNS -->|18. status, path, answer| API
```

## Graph

This is the compiled LangGraph. Stage 8 prints the same nodes and edges.

```mermaid
flowchart TD
    START([START]) --> SUP[supervisor]
    SUP -->|billing| APPROVE[approval]
    SUP -->|technical| TECH[technical]
    SUP -->|sales| SALES[sales]
    SUP -->|FINISH| END([END])
    APPROVE -->|yes| BILL[billing]
    APPROVE -->|no| END
    BILL --> SUP
    TECH --> SUP
    SALES --> SUP
```

The first supervisor visit chooses the next node. Billing goes to approval first. Technical and sales skip that gate. Each specialist returns to the supervisor. The second supervisor visit writes `FINISH`. A rejected billing approval ends the run without a billing lookup.

## Approval and resume

A billing request takes two calls. The first call pauses. The second call sends yes or no for the same `thread_id`.

```mermaid
sequenceDiagram
    participant Caller
    participant API as api/app.py
    participant Runs as api/runs.py
    participant Graph as agents/graph.py
    participant Approve as agents/approval.py
    participant PG as Postgres
    participant Redis

    Caller->>API: POST /runs with a billing request
    API->>Runs: start_run
    Runs->>Graph: run_request
    Graph->>Approve: interrupt and wait
    Approve->>PG: keep the checkpoint
    Graph-->>Runs: paused
    Runs->>Redis: save the public view
    Runs-->>Caller: waiting_for_approval

    Caller->>API: POST /runs/{thread_id}/approval
    API->>Runs: approve_run
    Runs->>Graph: resume_request with yes or no
    alt yes
        Graph->>Graph: billing lookup, then supervisor FINISH
    else no
        Graph->>Graph: stop, billing was not approved
    end
    Graph->>PG: save the checkpoint
    Runs->>Redis: save the public view
    Runs-->>Caller: finished or stopped
```

`interrupt()` is what pauses the first call. `Command(resume=...)` continues that same checkpoint. It does not start a new request.

## Cache-aside

`GET /runs/{thread_id}` reads Redis first. Postgres stays the checkpoint source of truth.

```mermaid
flowchart LR
    GET[GET /runs/thread_id] --> READ[api/runs.py read_run]
    READ --> CACHE{Redis has this thread_id?}
    CACHE -->|hit| HIT[Return cached view, source redis]
    CACHE -->|miss| PG[Load Postgres checkpoint]
    PG -->|missing| NF[404 Run not found]
    PG -->|found| VIEW[Build public view, source postgres]
    VIEW --> WRITE[Write Redis with TTL]
    WRITE --> RET[Return the view]
    HIT --> RET
```

A start or approval call writes Redis after the graph returns. A later read can use that short-lived view. If Redis is empty, the read rebuilds the view from Postgres and writes Redis again.

## Design patterns

This project uses a small set of patterns. Each one has a job in the current code.

```mermaid
flowchart LR
    API[api/app.py] --> RUNS[Facade: api/runs.py]
    RUNS --> FACADE[run_request]
    FACADE --> GRAPH[StateGraph loop]
    GRAPH --> SUP[Supervisor router]
    SUP --> PROMPT[Routing prompt]
    SUP --> LLM[Groq client]
    SUP --> APPROVE[Approval gate]
    APPROVE --> BILL[Billing lookup]
    SUP --> TECH[Technical lookup]
    SUP --> SALES[Sales lookup]
    BILL --> STATE[Shared WorkflowState]
    TECH --> STATE
    SALES --> STATE
    STATE --> GRAPH
    RUNS --> CACHE[Cache-aside: Redis]
    GRAPH --> PG[(Postgres checkpoints)]
```

### 1. Supervisor loop

`build_graph()` in `agents/graph.py` starts at the supervisor. The supervisor chooses a specialist. That specialist returns to the supervisor. The second supervisor visit writes `FINISH`.

### 2. Shared state

Every node reads `WorkflowState` and returns only the fields it changes. LangGraph merges those updates. `path` records the node names in order.

### 3. Structured routing

On the first visit, `choose_specialist()` asks Groq for JSON. `parse_route_decision()` turns that text into `RouteDecision`. `AgentName` allows only `billing`, `technical`, `sales`, or `FINISH`.

### 4. Conditional routing

`route_next()` reads `next_agent`. Billing goes to approval first. Technical and sales go to those nodes. `FINISH` goes to `END`.

### 5. Role cards

`models/roles.py` names each agent's role, goal, tools, and output shape. `scripts/try_graph.py` prints those cards before the three sample runs.

### 6. Caps, approval, and cache

`cap_reason()` stops a long or expensive run. Approval pauses billing until a person says yes or no. `api/runs.py` reads Redis first and falls back to the Postgres checkpoint.

## Simple questions

### 1. What does this project do?

It answers one support request by sending it to the matching specialist.

A billing request pauses for approval, then goes to billing. A login request goes to technical. A plan price request goes to sales. The supervisor then finishes with that specialist's answer. The same run can also start from FastAPI.

### 2. Why does the supervisor run twice?

The first visit chooses the specialist. The specialist writes a result and returns to the supervisor. The second visit sees that result, copies the summary into `answer`, and writes `FINISH`.

### 3. How does Stage 2 choose the specialist?

`choose_specialist()` loads `prompts/route_prompt.txt` and sends the customer request to Groq. The model must return JSON with `next_agent` and `reason`. Pydantic checks that `next_agent` is an allowed name.

### 4. What does each specialist read?

Billing reads `data/billing.json`. Technical reads `data/technical.json`. Sales reads `data/sales.json`. Each lookup uses `customer_id`, which defaults to `C-100`.

### 5. Why does `route_next()` return `FINISH`?

The conditional map uses the key `"FINISH"`. Returning `END` would miss that key. The map turns `"FINISH"` into LangGraph's `END`.

### 6. Why is `llm/client.py` separate from the supervisor?

The client only talks to Groq and returns text plus token counts. The supervisor owns the routing rules, the JSON parse, and the `RouteDecision`. That split keeps the model call reusable for later stages.

### 7. Why does Stage 3 save checkpoints?

`run_request()` opens `PostgresSaver` and compiles the graph with that checkpointer. LangGraph writes the state after each node under `thread_id`. `load_checkpoint()` reads the latest saved state for that id.

### 8. How does Stage 4 resume a stopped run?

`run_request(..., interrupt_after=["billing"], approval="yes")` approves billing, then stops after that node and keeps the checkpoint. `resume_request()` opens the same `thread_id` and calls `invoke(None, config)`. That continues from the saved state. It does not send the original request again, so billing does not run a second time.

### 9. How does Stage 5 handle a failed call?

`call_with_retry()` tries a failed Groq call or specialist lookup up to `MAX_RETRIES`, waiting longer after each failure. If routing still fails, the supervisor falls back to technical. If a specialist node runs again, `record_result()` keeps the first result and does not append a duplicate.

### 10. How does Stage 6 stop a long or expensive run?

Before a node does more work, `cap_reason()` checks `path` length against `MAX_STEPS` and `cost_usd` against `MAX_COST_USD`. Groq token counts are turned into a cost after each successful routing call. If either cap is hit, the run writes `FINISH` and a stop reason.

### 11. How does Stage 7 wait for approval?

Billing is the sensitive step. After the supervisor chooses billing, the graph goes to the approval node. `interrupt()` pauses the run and keeps the checkpoint. `resume_request(..., approval="yes")` continues to billing. `approval="no"` stops the run with `Stopped: billing was not approved.` The approval and resume diagram above shows the two calls.

### 12. How does Stage 8 show the graph and score routing?

`graph_mermaid()` asks LangGraph for a mermaid picture of the nodes and edges. That picture is the graph diagram above. `try_eval.py` sends 30 labeled requests through `choose_specialist()` and prints how many matched the expected specialist. The eval waits between calls so Groq's request limit does not turn misses into the technical fallback.

### 13. How does Stage 9 serve and cache a run?

`api/app.py` exposes the routes. `api/runs.py` starts one request. A billing request returns `waiting_for_approval`. `POST /runs/{thread_id}/approval` sends yes or no. `GET /runs/{thread_id}` reads Redis first. If Redis is empty, it loads the Postgres checkpoint and writes the view back to Redis. The cache-aside diagram above shows that read path.

## Interview questions

These questions follow the technologies in this project. The answers point at the code that already runs here.

### LangGraph

**What is LangGraph, and why use it here?**  
LangGraph runs an agent workflow as a graph of nodes and edges. This project uses it because the supervisor must loop: choose a specialist, let that node run, then come back and finish. A single prompt cannot express that loop, the pause, or the resume.

**What is the difference between a node and an edge?**  
A node is one step of work, such as `supervisor` or `billing`. An edge says which node runs next. A normal edge always goes to the same next node. A conditional edge reads state and picks the next node.

**What does `StateGraph` hold?**  
`StateGraph(WorkflowState)` is the graph builder. This project adds the supervisor, approval, and three specialist nodes, then compiles the graph. `compile()` checks the edges. After that, `invoke()` runs the graph.

**Why does the graph start at `START` and end at `END`?**  
`START` is LangGraph's entry point. This graph sends `START` to `supervisor`. `END` is the stop point. `route_next()` returns the map key `"FINISH"`, and the map turns that key into `END`.

**How does shared state work?**  
Every node receives `WorkflowState` and returns only the fields it changes. LangGraph merges that update into the next snapshot. `path` records the node names in order. `specialist_results` keeps each specialist answer.

**Why use a supervisor loop instead of one model call?**  
The supervisor owns routing. Each specialist owns one lookup. The graph can pause, retry, cap, or resume between those steps. One model call would mix routing, lookup, and the final answer in a single reply.

**Does LangGraph require tool calling?**  
No. LangGraph can run a tool-calling agent, and it can also run fixed nodes. This project uses fixed nodes. The supervisor asks Groq for routing JSON. The specialists read local JSON files in Python.

### Checkpoints

**What is a checkpoint?**  
A checkpoint is the saved graph state after a node. This project saves `WorkflowState` so a later call can read the same run instead of starting over.

**Why save checkpoints in Postgres?**  
Postgres keeps the run after the process stops. `PostgresSaver` writes the checkpoint tables. `setup()` creates those tables the first time. Memory would lose the run when the API restarts.

**What is `thread_id`?**  
`thread_id` is the id of one run. LangGraph stores checkpoints under `configurable.thread_id`. A new request gets a new id. Resume and `GET /runs/{thread_id}` reuse the same id.

**What is the difference between `interrupt_after` and `interrupt()`?**  
`interrupt_after=["billing"]` stops the run after that node finishes. Stage 4 uses that to prove resume. `interrupt()` pauses inside the approval node and waits for a human answer. Stage 7 uses that before billing.

**How does resume work?**  
`resume_request()` opens the same `thread_id` and calls `invoke(None, config)` when the run was only paused after a node. `None` means continue from the checkpoint. It does not send the original request again. For approval, it calls `invoke(Command(resume=approval), config)`.

**What happens if you resume a finished run?**  
`resume_request()` reads the checkpoint. If `snapshot.next` is empty, the run already finished, so it returns the saved state and does not run another node.

### Structured routing and Pydantic

**Why parse the model reply into `RouteDecision`?**  
Free text is hard to route on. `parse_route_decision()` reads the JSON and `RouteDecision` checks the shape. `AgentName` allows only `billing`, `technical`, `sales`, or `FINISH`.

**What happens if Groq returns an invalid route?**  
The supervisor retries the model call. If routing still fails, or the JSON is invalid, it falls back to technical and writes that reason.

**Why keep `llm/client.py` separate from the supervisor?**  
The client only calls Groq and returns text plus token counts. The supervisor owns the prompt, the JSON parse, and the routing decision.

### Human approval

**Why pause only for billing?**  
Billing is the sensitive lookup in this rebuild. After the supervisor chooses billing, `route_next()` sends the run to approval first. Technical and sales go straight to those nodes.

**How does the API show a paused run?**  
`POST /runs` returns `waiting_for_approval` when the next node is approval. `POST /runs/{thread_id}/approval` sends yes or no. Yes continues to billing. No stops with `Stopped: billing was not approved.`

### Retry, fallback, and caps

**How does retry with backoff work?**  
`call_with_retry()` tries a failed Groq call or specialist lookup up to `MAX_RETRIES`. After each failure it waits, then doubles the wait. If every try fails, the error is raised to the caller.

**Why write each specialist result once?**  
A retry or resume can enter the same specialist again. `record_result()` keeps the first result for that agent and does not append a duplicate.

**What do the step cap and cost cap do?**  
Before more work, `cap_reason()` compares `path` length with `MAX_STEPS` and `cost_usd` with `MAX_COST_USD`. If either limit is reached, the run writes `FINISH` and a stop reason. Token counts from Groq are turned into cost after each successful routing call.

### FastAPI and Redis

**What does FastAPI add?**  
It serves the same workflow over HTTP. `/health` checks Redis. `/graph` returns the mermaid text. `POST /runs` starts a run. `GET /runs/{thread_id}` reads a run. `POST /runs/{thread_id}/approval` sends the yes or no.

**What is cache-aside here?**  
The app reads Redis first. On a hit, it returns the cached public view. On a miss, it loads the Postgres checkpoint, builds the view, writes Redis, and returns that view. The app owns the cache fill. Redis does not load Postgres by itself.

**Why is Postgres still the source of truth?**  
Redis holds a short-lived public view with a TTL. Postgres holds the checkpoint that can resume the graph. If Redis is empty or expired, the run is still in Postgres.

**Why cache the public view instead of the full checkpoint?**  
The API caller needs status, path, answer, and source. The graph still resumes from the Postgres checkpoint. Redis is only the fast read of that public view.

## Run the Stage 9 checks

```powershell
cd "c:\AI Agents\supervisor-workflow"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Put `GROQ_API_KEY` and `DATABASE_URL` in `.env`. Git ignores `.env` and the local `env` file. Postgres must be running, with a database named `supervisor_workflow`. Redis must be running on `localhost:6379`.

```powershell
$env:PYTHONPATH = "src"
python scripts/try_route.py
python scripts/try_graph.py
python scripts/try_checkpoint.py
python scripts/try_resume.py
python scripts/try_retry.py
python scripts/try_caps.py
python scripts/try_approval.py
python scripts/try_visualize.py
python scripts/try_eval.py
python scripts/try_api.py
```

`try_route.py` should print:

- invoice request → `billing`
- login request → `technical`
- plan price request → `sales`

`try_graph.py` should print three paths:

- `supervisor -> approval -> billing -> supervisor`
- `supervisor -> technical -> supervisor`
- `supervisor -> sales -> supervisor`

Each graph run ends with `FINISH`. The route reason now comes from Groq.

`try_checkpoint.py` should print a live path and a saved path that match, plus `SAVED NEXT: FINISH`.

`try_resume.py` should stop at `supervisor -> approval -> billing`, then resume to `supervisor -> approval -> billing -> supervisor` with the invoice answer.

`try_retry.py` should show `GROQ CALLS: 2`, one specialist result, and the invoice answer.

`try_caps.py` should show a normal invoice answer, then `Stopped: step cap reached.` and `Stopped: cost cap reached.`

`try_approval.py` should pause after `supervisor`, finish with the invoice answer after `yes`, and stop with `Stopped: billing was not approved.` after `no`.

`try_visualize.py` should print a mermaid graph with supervisor, approval, billing, technical, and sales, then the path `supervisor -> approval -> billing -> supervisor`.

`try_eval.py` should print 30 routing results, then `SCORE` and `ACCURACY`. The paced run scored 29/30 before one sales sentence was clarified.

`try_api.py` should finish a technical request, pause a billing request, approve it, then show a Postgres read followed by a Redis read.

To serve the API:

```powershell
$env:PYTHONPATH = "src"
python -m uvicorn supervisor_workflow.api:app --reload
```

Then `POST /runs`, `GET /runs/{thread_id}`, and `POST /runs/{thread_id}/approval` are available on the local server.

## How it was built

1. Define each agent's role, the Pydantic shapes, and the shared graph state.
2. Add billing, technical, and sales nodes that look up local JSON.
3. Add a keyword supervisor that writes `next_agent` and `route_reason`.
4. Wire the LangGraph loop: START, supervisor, specialist, supervisor, FINISH.
5. Run three sample requests and print the path, route reason, and answer.
6. Replace keyword routing with a Groq `RouteDecision`, and add `prompts/`, `llm/`, and config.
7. Save a Postgres checkpoint after each node, then read that saved state back.
8. Stop after billing, then resume the same `thread_id` from the last checkpoint.
9. Retry failed calls, fall back to technical, and write each specialist result once.
10. Stop a run that hits the step cap or the cost cap.
11. Pause before billing and wait for a yes or no.
12. Draw the graph and score 30 routing requests.
13. Serve the workflow with FastAPI and cache runs in Redis.

The project card stages for this rebuild are done.

## What each file does

| File | Job |
|---|---|
| `scripts/try_route.py` | Asks Groq to route the three sample requests. |
| `scripts/try_graph.py` | Prints the role cards, then runs three sample requests through the graph. |
| `scripts/try_checkpoint.py` | Runs one request and reads the saved Postgres checkpoint. |
| `scripts/try_resume.py` | Stops after billing, then resumes the same `thread_id`. |
| `scripts/try_retry.py` | Forces the first Groq call to fail, then checks the retry. |
| `scripts/try_caps.py` | Checks a normal run, then the step cap and cost cap. |
| `scripts/try_approval.py` | Pauses before billing, then approves one run and rejects another. |
| `scripts/try_visualize.py` | Prints the mermaid graph and one request path. |
| `scripts/try_eval.py` | Routes 30 labeled requests and prints the score. |
| `scripts/try_api.py` | Calls the API, approves billing, and checks the Redis cache. |
| `src/supervisor_workflow/api/app.py` | FastAPI routes for health, graph, runs, and approval. |
| `src/supervisor_workflow/api/runs.py` | Starts, reads, and approves one run. |
| `src/supervisor_workflow/api/visualize.py` | Builds the mermaid graph text and path text. |
| `src/supervisor_workflow/storage/cache.py` | Stores a short-lived run view in Redis. |
| `src/supervisor_workflow/agents/approval.py` | Waits for a yes or no before the billing lookup. |
| `src/supervisor_workflow/guardrails/retry.py` | Retries a failing call with backoff. |
| `src/supervisor_workflow/guardrails/caps.py` | Stops a run at the step cap or cost cap. |
| `src/supervisor_workflow/agents/specialist.py` | Writes a specialist result once. |
| `src/supervisor_workflow/agents/graph.py` | Builds the graph, saves checkpoints, runs one request, resumes a stopped run, and continues after approval. |
| `src/supervisor_workflow/storage/checkpoints.py` | Opens PostgresSaver and creates the checkpoint tables. |
| `src/supervisor_workflow/agents/supervisor.py` | Asks Groq for a `RouteDecision`, records token cost, falls back to technical, or finishes after a specialist result. |
| `src/supervisor_workflow/agents/billing.py` | Looks up the invoice in `data/billing.json`. |
| `src/supervisor_workflow/agents/technical.py` | Looks up the issue in `data/technical.json`. |
| `src/supervisor_workflow/agents/sales.py` | Looks up the plan in `data/sales.json`. |
| `src/supervisor_workflow/llm/client.py` | Sends one prompt to Groq, retries a failed call, and returns the reply text plus token counts. |
| `src/supervisor_workflow/config.py` | Reads Groq, Postgres, retry, cap, and Redis settings from `.env` or `env`. |
| `src/supervisor_workflow/prompts.py` | Loads prompt text from `prompts/`. |
| `prompts/route_prompt.txt` | Tells the supervisor how to choose the next specialist. |
| `src/supervisor_workflow/models/state.py` | Shared `WorkflowState` fields. |
| `src/supervisor_workflow/models/schemas.py` | `CustomerRequest`, `RouteDecision`, and `SpecialistResult`. |
| `src/supervisor_workflow/models/roles.py` | Role cards for the supervisor and three specialists. |
| `data/billing.json` | Invoice `INV-1042`, charged twice. |
| `data/technical.json` | Known login-loop issue. |
| `data/sales.json` | Team plan price and seats. |
| `data/routing_eval.json` | 30 requests with the expected specialist. |
| `.env.example` | Placeholder Groq, Postgres, retry, cap, and Redis settings. Copy this to `.env`. |

## One request, file by file

Example: `I was charged twice on my invoice.`

1. **`scripts/try_graph.py` or `api/app.py`**  
   A check script or `POST /runs` starts the request. The API path goes through `api/runs.py`.

2. **`agents/graph.py`**  
   `run_request()` builds the graph and starts with an empty `path` and empty `specialist_results`.

3. **`agents/supervisor.py`**  
   The first visit appends `supervisor` to `path`. `choose_specialist()` loads the routing prompt and the customer request.

4. **`config.py` and `llm/client.py`**  
   Config reads the Groq key and model. The client sends the prompt to Groq and returns the reply text.

5. **`agents/supervisor.py`**  
   `parse_route_decision()` reads the JSON and writes `next_agent="billing"` plus the model reason.

6. **`agents/graph.py`**  
   `route_next()` reads `billing`. The map sends the run to the approval node.

7. **`agents/approval.py`**  
   Approval pauses and waits for a yes or no. The earlier check scripts pass `approval="yes"`, so billing can continue.

8. **`agents/billing.py`**  
   Billing loads `data/billing.json` for `C-100`, writes the invoice summary, and appends `billing` to `path`.

9. **`agents/supervisor.py`**  
   The second visit sees the billing result. It copies the summary into `answer` and writes `next_agent="FINISH"`.

10. **`agents/graph.py`**  
    `route_next()` returns `FINISH`. The map sends the run to `END`.

11. **Back to `scripts/try_graph.py`**  
    The script prints `supervisor -> approval -> billing -> supervisor`, the route reason, and the invoice answer.

## Project files

```text
.env.example                              placeholder Groq, Postgres, retry, cap, and Redis settings
prompts/route_prompt.txt                  Stage 2 routing rules
data/billing.json                         invoice lookup for C-100
data/technical.json                       login-loop lookup for C-100
data/sales.json                           Team plan lookup for C-100
data/routing_eval.json                    30 labeled routing requests
src/supervisor_workflow/
  config.py                               Groq, Postgres, retry, cap, and Redis settings
  prompts.py                              load prompt files
  models/schemas.py                       request, route, and specialist shapes
  models/state.py                         shared graph state
  models/roles.py                         team role cards
  storage/checkpoints.py                  PostgresSaver setup
  storage/cache.py                        Redis run cache
  api/app.py                              FastAPI routes
  api/runs.py                             start, read, and approve one run
  api/visualize.py                        mermaid graph and path text
  guardrails/retry.py                     retry with backoff
  guardrails/caps.py                      step and cost caps
  llm/client.py                           Groq chat call with retry and token counts
  agents/supervisor.py                    Groq router, cost tracking, fallback, and finish step
  agents/approval.py                      pause before billing and wait for yes or no
  agents/specialist.py                    write each specialist result once
  agents/billing.py                       invoice lookup node
  agents/technical.py                     issue lookup node
  agents/sales.py                         plan lookup node
  agents/graph.py                         LangGraph loop, checkpoints, run, resume, and approval
scripts/try_route.py                      Stage 2 routing check
scripts/try_graph.py                      Stage 2 graph check
scripts/try_checkpoint.py                 Stage 3 checkpoint check
scripts/try_resume.py                     Stage 4 resume check
scripts/try_retry.py                      Stage 5 retry check
scripts/try_caps.py                       Stage 6 cap check
scripts/try_approval.py                   Stage 7 approval check
scripts/try_visualize.py                  Stage 8 graph check
scripts/try_eval.py                       Stage 8 routing eval
scripts/try_api.py                        Stage 9 API check
```
