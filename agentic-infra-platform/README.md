# Agentic InfraOps Platform

Self-service infrastructure platform. A developer sends a natural-language request such as "create a staging API with S3 and Postgres." The platform turns that request into a governed Terraform change: plan, policy check, human approval, apply, and a status result.

This project targets the AI Cloud Engineer stack: Python, FastAPI, LangGraph, MCP, Terraform, and AWS-shaped services. It reuses proven control patterns from `supervisor-workflow/`: structured routing, Postgres checkpoints, approval gates, step and cost caps, FastAPI, and Redis.

Development follows production-ready practice from the first commit. Local services stand in for paid cloud accounts. The code path, contracts, auth, storage, and failure handling stay the same ones a staging deploy would use.

## Engineering standard

Every stage ships code that could run in staging after config changes.

| Area | Required practice |
|---|---|
| Layout | `src/` package, typed modules, one job per folder |
| Config | Environment variables only. `.env.example` documents every key. Secrets never enter prompts, logs, or git |
| API | Versioned `/api/v1` routes, Pydantic request and response models, consistent error bodies |
| Auth | Password login, hashed credentials, signed JWT with expiry, issuer, and audience. Role checks on every protected route |
| Persistence | Postgres is the source of truth from the first stored run. Schema changes go through migrations |
| Cache | Redis is a cache. A cache miss reads Postgres. Redis never owns run state |
| Work | `POST /runs` returns `202` and a `run_id`. A worker executes the graph. The API stays responsive |
| Agents | Structured Pydantic outputs, typed tools, retries with backoff, step caps, and cost caps |
| Infra | Pinned Terraform and provider versions, `fmt`/`validate`/`plan`, saved plan files, one state per run |
| Policy | Code decides allow or deny. The model may explain the decision |
| Safety | Apply requires policy `allow`, approval `yes`, and a matching saved plan |
| Observability | JSON logs, `request_id`, `run_id`, status history, token and cost fields |
| Quality | `pytest`, Ruff, and type checks. A stage is unfinished without tests for its new behavior |
| Local runtime | Docker Compose for API, worker, Postgres, Redis, and LocalStack |
| CI | Lint, type check, unit tests, and Terraform validate on every change |

Local-first means no paid AWS account for day-to-day work. It does not mean demo shortcuts.

## Why this project

The job asks for one engineer who can do four jobs together:

1. Build an agentic AI platform with LangGraph, tools, memory, MCP, evaluations, and policy.
2. Serve that platform with production-style FastAPI APIs, Pydantic models, and JWT auth.
3. Automate infrastructure with Terraform modules, pipelines, and governance.
4. Operate AWS-shaped services such as IAM, S3, DynamoDB, Lambda, API Gateway, and ECS.

A support-desk supervisor shows agent routing. This platform shows the job itself: agents that request infrastructure, policy that can refuse the request, and Terraform that creates the resources.

## What a successful demo looks like

A reviewer can do this without reading the code first:

1. Start the stack with Docker Compose.
2. Sign in as a developer and submit "Create a staging orders API with an S3 bucket and a DynamoDB table in us-east-1."
3. Receive `202` and a `run_id`, then poll status while the worker plans.
4. See the Terraform plan and the policy decision before anything is created.
5. Sign in as an approver and approve the apply.
6. Read the created resource names, outputs, and run status from the API.
7. Submit "Make the bucket public" and see policy reject it with a reason.
8. Open the eval report and see routing and policy scores on a fixed request set.

## System flow

```mermaid
flowchart LR
    A[1. Developer sends an infra request] --> B[2. FastAPI checks JWT, role, and request shape]
    B --> C[3. API stores the run in Postgres and enqueues work]
    C --> D[4. Worker starts LangGraph]
    D --> E[5. Planner agent selects Terraform modules]
    E --> F[6. Policy engine checks tags, region, size, and public access]
    F --> G{7. Policy allows the plan?}
    G -->|No| H[Reject and save the reason]
    G -->|Yes| I[8. Approval gate waits for an approver]
    I -->|Rejected| H
    I -->|Approved| J[9. Terraform agent runs plan then apply from the saved plan]
    J --> K[10. Status agent records outputs]
    H --> L[11. API returns status, decision, and result]
    K --> L
```

The agents never call AWS or Terraform with free-form shell text. They call typed tools. Policy runs before apply. Apply waits for a person. Every run keeps a `run_id`, a `thread_id`, a checkpoint, and a status the API can read later.

## Architecture

```mermaid
flowchart TB
    UI[Optional React console] --> API[FastAPI]
    Client[curl or script] --> API
    API --> Auth[JWT auth]
    API --> Runs[Run service]
    Runs --> Queue[Worker queue]
    Queue --> Graph[LangGraph supervisor]
    Graph --> Planner[Planner agent]
    Graph --> Policy[Policy engine]
    Graph --> Approval[Approval gate]
    Graph --> TfAgent[Terraform agent]
    Graph --> Status[Status agent]
    Planner --> RAG[Module catalog retrieval]
    Policy --> Rules[Governance rules]
    TfAgent --> MCP[MCP Terraform server]
    MCP --> TF[Terraform CLI]
    TF --> Cloud[LocalStack or AWS]
    Graph --> PG[(Postgres runs, audit, checkpoints)]
    Runs --> Redis[(Redis status cache)]
    Graph --> LLM[Groq now, Bedrock later]
    Graph --> Obs[JSON logs, traces, caps, evals]
```

### Layers

| Layer | Job |
|---|---|
| `api/` | Versioned HTTP routes, JWT, request validation, run start, approval, status |
| `workers/` | Background execution of graph runs |
| `agents/` | LangGraph supervisor and specialist nodes |
| `tools/` | Typed Python tools the agents may call |
| `mcp_server/` | MCP server that exposes the Terraform and catalog tools |
| `policy/` | Governance checks that return allow or deny with a reason |
| `terraform/` | Reusable modules and environment roots |
| `rag/` | Module-doc retrieval for the planner |
| `llm/` | Groq client now, Bedrock adapter later |
| `storage/` | Postgres runs, audit events, checkpoints, Redis status cache |
| `guardrails/` | Step cap, cost cap, retry, tool allow-list |
| `evals/` | Fixed requests for routing, policy, and plan quality |
| `web/` | Optional React status console after the API works |

## Agents

The graph uses one supervisor and four specialists. Each specialist does one job and returns to the supervisor.

| Agent | Input | Output |
|---|---|---|
| Supervisor | Current run state | Next agent, or FINISH |
| Planner | User request plus module catalog hits | Module list, variables, and a short plan summary |
| Policy | Plan plus governance rules | `allow` or `deny`, with failed rule names |
| Approval | Allowed plan | Wait for `yes` or `no` |
| Terraform | Approved plan | Saved plan output, then apply output |
| Status | Terraform result | Resource IDs, outputs, and a final summary |

Routing stays structured. The supervisor writes a Pydantic `RouteDecision`. A failed model reply retries with backoff, then falls back to a safe stop. Policy allow or deny comes from code. The policy node records the rule result and may add a short explanation.

### Graph rules

- START goes to the supervisor.
- The supervisor may choose planner, policy, approval, terraform, status, or FINISH.
- Policy `deny` goes to status, then FINISH. Terraform does not run.
- Approval `no` goes to status, then FINISH.
- Terraform `plan` may run after policy `allow` so the approver can read the real plan.
- Terraform `apply` runs only after policy `allow`, approval `yes`, and a saved plan for that `run_id`.
- A step cap or cost cap stops the run and records the reason.
- Postgres saves a checkpoint after each node so a stopped run can resume.
- The same `run_id` cannot apply twice.

## Request lifecycle

| Status | Meaning |
|---|---|
| `received` | API accepted the request and stored the run |
| `queued` | Worker has not started the graph yet |
| `planning` | Planner is selecting modules |
| `policy_check` | Policy is reviewing the plan |
| `rejected` | Policy or a person refused the change |
| `awaiting_approval` | Plan is allowed and waiting for an approver |
| `applying` | Terraform is running |
| `succeeded` | Resources exist and outputs are saved |
| `failed` | A tool, model, or Terraform step failed |
| `stopped` | A cap or cancel stopped the run |

Postgres is the source of truth for status. Redis may cache a short-lived status view. A worker crash leaves the run resumable from the last checkpoint.

## API design

Routes live under `/api/v1`. `/health/live` and `/health/ready` stay unversioned. All other routes except `/api/v1/auth/token` require a JWT.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/token` | Exchange username and password for a JWT |
| `GET` | `/health/live` | Process is up |
| `GET` | `/health/ready` | Postgres, Redis, and Terraform are reachable |
| `POST` | `/api/v1/runs` | Accept an infrastructure request and return `202` |
| `GET` | `/api/v1/runs/{run_id}` | Read status, plan, policy, and outputs |
| `POST` | `/api/v1/runs/{run_id}/approval` | Approver sends `yes` or `no` |
| `GET` | `/api/v1/runs/{run_id}/events` | Read the audit history |
| `GET` | `/api/v1/modules` | List approved Terraform modules |
| `GET` | `/api/v1/graph` | Return the Mermaid graph |

`POST /api/v1/runs` accepts an optional `Idempotency-Key` header. The same key from the same user returns the original run.

### Start request

```json
{
  "request": "Create a staging orders API with an S3 bucket and a DynamoDB table in us-east-1.",
  "environment": "staging",
  "owner": "platform-team"
}
```

### Accepted response

```json
{
  "run_id": "r-1001",
  "thread_id": "t-1001",
  "status": "queued"
}
```

### Error response

```json
{
  "error": {
    "code": "policy_denied",
    "message": "Public S3 buckets are not allowed.",
    "request_id": "req-22"
  }
}
```

Pydantic models own every request and response shape. The API rejects unknown environments, empty requests, expired tokens, and apply attempts that skipped approval.

## MCP server

The MCP server is the tool boundary. The Terraform agent and any later external agent use the same tools.

| Tool | Purpose |
|---|---|
| `list_modules` | Return approved modules and required variables |
| `validate_request` | Check environment, region, and owner before planning |
| `terraform_plan` | Write a workspace and run `terraform plan` |
| `terraform_apply` | Apply the saved plan only for an approved run |
| `terraform_status` | Read the last plan or apply result |
| `get_run` | Read the saved run record |

`terraform_apply` checks the run record. If policy is not `allow`, approval is not `yes`, or the saved plan does not match the run, the tool refuses and returns the reason. A second client cannot skip the gate.

## Terraform design

Modules stay small and reusable. The first release needs three:

| Module | Creates | Guardrails in variables |
|---|---|---|
| `modules/s3` | One bucket | Name prefix, environment tag, public access blocked, encryption on |
| `modules/dynamodb` | One table | Billing mode, environment tag, point-in-time recovery flag |
| `modules/api` | Lambda plus API Gateway | Runtime, memory limit, environment tag |

Environment roots:

| Root | Purpose |
|---|---|
| `envs/local` | LocalStack, same modules as staging |
| `envs/staging` | Same modules, staging names, tags, and remote state |

Each run gets `workspaces/{run_id}/`. The worker writes `terraform.tfvars.json`, runs `terraform plan -out=tfplan`, stores the plan summary, and applies that saved plan after approval. One run cannot overwrite another run's state.

Required tags on every resource:

- `environment`
- `owner`
- `managed_by=agentic-infra-platform`
- `run_id`

Terraform and provider versions are pinned. CI runs `terraform fmt -check` and `terraform validate`. Staging uses remote state and locking. Local runs may use LocalStack with local state, through the same modules.

## Governance policy

Policy is code. The policy node may explain a decision. The rules decide it.

| Rule | Deny when |
|---|---|
| `allowed_environments` | Environment is not `local` or `staging` |
| `allowed_regions` | Region is not `us-east-1` |
| `required_tags` | Owner or environment is missing |
| `no_public_s3` | Request asks for a public bucket or public ACL |
| `approved_modules` | Plan names a module outside the catalog |
| `size_limits` | Lambda memory or table capacity is above the cap |
| `prod_blocked` | Request asks for production in the first release |

A deny result stores the rule names and a plain-language reason. The planner does not get a second chance to weaken a deny in the same run. A person can submit a new request.

## RAG for module choice

The planner does not invent module names. It searches a catalog of module docs:

- module purpose
- required variables
- example requests
- forbidden uses

The first release uses a local retrieval index over those docs, with a stable interface. Pinecone, OpenSearch, Weaviate, or Chroma can replace the store later. The planner still has to return module names that exist in `GET /api/v1/modules`. Keyword fallback is allowed only as a degraded path when the index is unavailable, and the run records that fallback.

## Security

- Passwords are hashed. Login issues a JWT with `sub`, `role`, `exp`, `iss`, and `aud`.
- `developer` can start a run and read their own runs.
- `approver` can approve or reject, and can read runs waiting for approval.
- Tokens expire. The signing secret comes from the environment.
- Tool calls use an allow-list. Unknown tools are refused.
- Terraform credentials stay in environment variables, never in prompts or run logs.
- Public S3, production deploys, and unapproved modules are denied by policy.
- Model prompts receive the request and catalog hits. They do not receive cloud keys.
- Logs redact tokens, passwords, and cloud secrets.
- Every approval, deny, plan, and apply writes an audit event.

## Observability and evals

Each run records:

- `run_id`, `thread_id`, `request_id`, user, and timestamps
- agent path
- token counts and estimated cost
- policy decision
- Terraform plan summary
- final status and error

Logs are JSON. Readiness fails when Postgres is down. The eval set is a fixed list of requests. It scores three things:

1. Did the supervisor choose the right next agent?
2. Did policy allow or deny the request correctly?
3. Did the planner name only approved modules?

A run that applies infrastructure is not required for the eval score. Plan and policy are enough for the offline check.

## Local and cloud targets

| Target | Used for | Notes |
|---|---|---|
| Docker Compose + LocalStack | Daily development and demo | Same modules and API contracts as staging |
| Groq | Default model | Adapter interface stays provider-neutral |
| Amazon Bedrock | Later model adapter | Same graph and tools |
| Real AWS `envs/staging` | Later cloud apply | Remote state, IAM roles, same policy gates |

Bedrock AgentCore, Amazon Bedrock Agents, and Vertex AI stay out of the first release. The platform already shows the same ideas: tools, memory, gateways, policy, and evaluations. A Bedrock adapter can sit behind `llm/client.py` after the local path works.

## Folder plan

```text
agentic-infra-platform/
  README.md
  pyproject.toml
  .env.example
  Dockerfile
  docker-compose.yml
  alembic.ini
  migrations/
  prompts/
  data/
    module_catalog/
    eval_requests.json
  terraform/
    modules/s3/
    modules/dynamodb/
    modules/api/
    envs/local/
    envs/staging/
  src/agentic_infra/
    config.py
    logging.py
    models/
    api/
    workers/
    agents/
    tools/
    mcp_server/
    policy/
    rag/
    llm/
    storage/
    guardrails/
    evals/
  tests/
  scripts/
  .github/workflows/
  web/                  # added after the API works
```

Package jobs stay separate: `models/`, `storage/`, `api/`, `agents/`, `llm/`, and `guardrails/`, plus worker, policy, and Terraform boundaries.

## Build stages

Build one stage at a time. Each stage includes tests and stays runnable. Later stages add capability. They do not replace a toy core.

| Stage | Result |
|---|---|
| 1 | Package skeleton, settings, JSON logging, Docker Compose, `/health/live`, `/health/ready`, Ruff, pytest |
| 2 | Postgres migrations, run records, `/api/v1` error model |
| 3 | Password login, hashed users, JWT, role checks |
| 4 | `POST /api/v1/runs` with `202`, idempotency key, worker queue, status reads |
| 5 | Terraform `modules/s3`, pinned providers, `plan` in an isolated workspace |
| 6 | Policy engine and deny path for public buckets |
| 7 | LangGraph planner, policy, and status nodes, with checkpoints |
| 8 | Approval gate, saved-plan apply, step cap, and cost cap |
| 9 | MCP server for catalog, plan, apply, and status tools |
| 10 | Module-catalog retrieval for the planner |
| 11 | Eval set, score report, Redis status cache |
| 12 | CI workflow for lint, tests, and Terraform validate |
| 13 | Optional React console for request, approval, and status |
| 14 | Optional Bedrock adapter and real AWS staging apply |

Stages 1 through 8 make a complete local platform. Stages 9 through 12 make the job-specific production story. Stages 13 and 14 are extras.

## Out of scope for the first release

- Multi-account AWS Organizations
- Production applies
- A full internal developer portal
- Training or fine-tuning a model
- Vertex AI
- A custom agent runtime to replace LangGraph

Those items can be discussed as later work. The first release stays small enough to demo, and complete enough to operate locally.

## Design patterns

- Supervisor loop: one router, specialists return when done
- Shared state: every node reads and writes one run state
- Structured output: Pydantic decisions, plans, and policy results
- Approval gate: apply waits for a person
- Policy as code: rules decide, the model explains
- Tool allow-list: agents call named tools only
- Workspace isolation: one Terraform folder and state per run
- Saved plan apply: apply uses the reviewed plan file
- Checkpoint resume: a stopped run continues from Postgres
- Cache-aside: Redis stores a short-lived status view
- Adapter: Groq now, Bedrock later, same graph
- Async request: API accepts work, worker executes it

## Skills this project shows

- Production-style Python services with FastAPI and Pydantic
- JWT auth, role checks, and versioned APIs
- Background workers and durable run status
- LangGraph orchestration, memory, and human approval
- MCP tool serving
- Retrieval over an internal module catalog
- Terraform modules, saved plans, and state isolation
- Governance before infrastructure change
- Docker Compose local runtime and CI checks
- AWS resource shapes and a path to a real account
- Agent evaluation and run observability

## Decisions already made

- Project name: `agentic-infra-platform`
- Production-ready development style from stage 1
- Local runtime with Docker Compose and LocalStack
- Postgres from the first stored run
- Groq first, Bedrock adapter later
- Policy is code
- Apply requires policy allow, human approval, and a saved plan
- React comes after the API and CI work
- The existing supervisor project stays as it is. This is a new project.

## Open choices

These can stay at the defaults unless you want a change before stage 1:

1. Worker queue: Postgres-backed jobs first, Redis queue later if needed
2. First modules: S3 in stage 5, DynamoDB next, API module after the apply path works
3. Auth bootstrap: seed one developer and one approver from environment variables
4. UI: API, Compose, and scripts first; React after stage 12
