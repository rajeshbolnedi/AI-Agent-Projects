# Supervisor Multi-Agent Workflow

Learning rebuild of a support desk. A supervisor reads one customer request and sends it to billing, technical, or sales. The specialist looks up a local record and returns to the supervisor. Stage 1 builds that graph. Later stages add Groq routing, checkpoints, retries, and the rest of the project card.

This project uses LangGraph and Pydantic. Stage 1 routes with keywords and local JSON files. Groq starts in Stage 2.

## System flow

```mermaid
flowchart LR
    A[1. scripts/try_graph.py sends one customer request] --> B[2. run_request starts the compiled graph]
    B --> C[3. START enters the supervisor]
    C --> D{4. Did a specialist already answer?}
    D -->|No| E[5. Supervisor matches keywords and writes next_agent]
    E --> F{6. Which specialist?}
    F -->|billing| G[7. Billing looks up data/billing.json]
    F -->|technical| H[7. Technical looks up data/technical.json]
    F -->|sales| I[7. Sales looks up data/sales.json]
    G --> J[8. Specialist appends its result and returns to the supervisor]
    H --> J
    I --> J
    J --> C
    D -->|Yes| K[9. Supervisor writes FINISH and copies the specialist summary]
    K --> L[10. route_next maps FINISH to END]
    L --> M[11. Script prints path, route reason, and answer]
```

## Implementation flow

```mermaid
flowchart LR
    S1[1. Define roles, schemas, and shared graph state] --> S2[2. Add billing, technical, and sales lookup nodes]
    S2 --> S3[3. Add a keyword supervisor that writes RouteDecision]
    S3 --> S4[4. Wire START, specialists, and FINISH in LangGraph]
    S4 --> S5[5. Run three sample requests and print the path]
    S5 --> S6[6. Later: Groq structured routing]
    S6 --> S7[7. Later: checkpoints, retries, caps, API, and evals]
```

## File flow

```mermaid
flowchart LR
    TRY[scripts/try_graph.py] -->|1. request and customer_id| RUN[agents/graph.py run_request]
    RUN -->|2. empty path and results| GRAPH[compiled StateGraph]
    GRAPH -->|3. START| SUP[agents/supervisor.py]
    SUP -->|4. next_agent and route_reason| ROUTE[agents/graph.py route_next]
    ROUTE -->|5. billing| BILL[agents/billing.py]
    ROUTE -->|5. technical| TECH[agents/technical.py]
    ROUTE -->|5. sales| SALES[agents/sales.py]
    BILL --> BDATA[data/billing.json]
    TECH --> TDATA[data/technical.json]
    SALES --> SDATA[data/sales.json]
    BDATA --> BILL
    TDATA --> TECH
    SDATA --> SALES
    BILL -->|6. SpecialistResult| GRAPH
    TECH -->|6. SpecialistResult| GRAPH
    SALES -->|6. SpecialistResult| GRAPH
    GRAPH -->|7. second supervisor visit| SUP
    SUP -->|8. FINISH and answer| ROUTE
    ROUTE -->|9. END| RUN
    RUN -->|10. path, reason, answer| TRY
```

## Design patterns

This project uses a small set of patterns. Each one has a job in the Stage 1 code.

```mermaid
flowchart LR
    TRY[try_graph.py] --> FACADE[Facade: run_request]
    FACADE --> GRAPH[StateGraph loop]
    GRAPH --> SUP[Supervisor router]
    SUP --> BILL[Billing lookup]
    SUP --> TECH[Technical lookup]
    SUP --> SALES[Sales lookup]
    BILL --> STATE[Shared WorkflowState]
    TECH --> STATE
    SALES --> STATE
    STATE --> GRAPH
```

### 1. Supervisor loop

`build_graph()` in `agents/graph.py` starts at the supervisor. The supervisor chooses a specialist. That specialist returns to the supervisor. The second supervisor visit writes `FINISH`.

### 2. Shared state

Every node reads `WorkflowState` and returns only the fields it changes. LangGraph merges those updates. `path` records the node names in order.

### 3. Conditional routing

`route_next()` reads `next_agent`. The map sends `billing`, `technical`, and `sales` to those nodes. It sends `FINISH` to `END`.

### 4. Role cards

`roles.py` names each agent's role, goal, tools, and output shape. Stage 1 prints those cards in `scripts/try_graph.py`.

## Simple questions

### 1. What does this project do?

It answers one support request by sending it to the matching specialist.

A billing request goes to billing. A login request goes to technical. A plan price request goes to sales. The supervisor then finishes with that specialist's answer.

### 2. Why does the supervisor run twice?

The first visit chooses the specialist. The specialist writes a result and returns to the supervisor. The second visit sees that result, copies the summary into `answer`, and writes `FINISH`.

### 3. Why does Stage 1 use keywords?

Stage 1 proves the graph loop. `choose_specialist()` looks for words such as `invoice`, `login`, and `plan`. Stage 2 will replace those keywords with a structured Groq decision.

### 4. What does each specialist read?

Billing reads `data/billing.json`. Technical reads `data/technical.json`. Sales reads `data/sales.json`. Each lookup uses `customer_id`, which defaults to `C-100`.

### 5. Why does `route_next()` return `FINISH`?

The conditional map uses the key `"FINISH"`. Returning `END` would miss that key. The map turns `"FINISH"` into LangGraph's `END`.

## Run the Stage 1 check

```powershell
cd "c:\AI Agents\supervisor-workflow"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = "src"
python scripts/try_graph.py
```

Stage 1 needs no API key. Keep Groq settings in the local `env` file for Stage 2, and leave that file out of git.

You should see three paths:

- `supervisor -> billing -> supervisor`
- `supervisor -> technical -> supervisor`
- `supervisor -> sales -> supervisor`

Each run ends with `FINISH`.

## How it was built

1. Define each agent's role, the Pydantic shapes, and the shared graph state.
2. Add billing, technical, and sales nodes that look up local JSON.
3. Add a keyword supervisor that writes `next_agent` and `route_reason`.
4. Wire the LangGraph loop: START, supervisor, specialist, supervisor, FINISH.
5. Run three sample requests and print the path, route reason, and answer.

Later stages, still open:

1. Let the supervisor pick the next agent with a structured Groq routing decision.
2. Save graph checkpoints in Postgres.
3. Add retries, backoff, fallback, and idempotency.
4. Resume after a crash, and cap steps and cost.
5. Add human approval, graph visualization, a 30-request routing eval, FastAPI, and Redis.

## What each file does

| File | Job |
|---|---|
| `scripts/try_graph.py` | Prints the role cards, then runs three sample requests. |
| `src/supervisor_workflow/agents/graph.py` | Builds the graph, routes from `next_agent`, and runs one request. |
| `src/supervisor_workflow/agents/supervisor.py` | Chooses a specialist with keywords, or finishes after a result. |
| `src/supervisor_workflow/agents/billing.py` | Looks up the invoice in `data/billing.json`. |
| `src/supervisor_workflow/agents/technical.py` | Looks up the issue in `data/technical.json`. |
| `src/supervisor_workflow/agents/sales.py` | Looks up the plan in `data/sales.json`. |
| `src/supervisor_workflow/state.py` | Shared `WorkflowState` fields. |
| `src/supervisor_workflow/schemas.py` | `CustomerRequest`, `RouteDecision`, and `SpecialistResult`. |
| `src/supervisor_workflow/roles.py` | Role cards for the supervisor and three specialists. |
| `data/billing.json` | Invoice `INV-1042`, charged twice. |
| `data/technical.json` | Known login-loop issue. |
| `data/sales.json` | Team plan price and seats. |

## One request, file by file

Example: `I was charged twice on my invoice.`

1. **`scripts/try_graph.py`**  
   The script calls `run_request()` with the request text.

2. **`agents/graph.py`**  
   `run_request()` builds the graph and starts with an empty `path` and empty `specialist_results`.

3. **`agents/supervisor.py`**  
   The first visit appends `supervisor` to `path`. `choose_specialist()` sees `charged` and `invoice`, then writes `next_agent="billing"`.

4. **`agents/graph.py`**  
   `route_next()` reads `billing`. The map sends the run to the billing node.

5. **`agents/billing.py`**  
   Billing loads `data/billing.json` for `C-100`, writes the invoice summary, and appends `billing` to `path`.

6. **`agents/supervisor.py`**  
   The second visit sees the billing result. It copies the summary into `answer` and writes `next_agent="FINISH"`.

7. **`agents/graph.py`**  
   `route_next()` returns `FINISH`. The map sends the run to `END`.

8. **Back to `scripts/try_graph.py`**  
   The script prints `supervisor -> billing -> supervisor`, the route reason, and the invoice answer.

## Project files

```text
data/billing.json                         invoice lookup for C-100
data/technical.json                       login-loop lookup for C-100
data/sales.json                           Team plan lookup for C-100
src/supervisor_workflow/
  roles.py                                Stage 1 role cards
  schemas.py                              request, route, and specialist shapes
  state.py                                shared graph state
  agents/supervisor.py                    keyword router and finish step
  agents/billing.py                       invoice lookup node
  agents/technical.py                     issue lookup node
  agents/sales.py                         plan lookup node
  agents/graph.py                         LangGraph loop and run_request()
scripts/try_graph.py                      Stage 1 check
```
