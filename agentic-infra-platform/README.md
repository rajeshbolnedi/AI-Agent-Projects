# Agentic InfraOps Platform

Portfolio rebuild of a self-service infrastructure platform. A developer sends a natural-language request such as "create a staging API with S3 and Postgres." The platform turns that request into a governed Terraform change: plan, policy check, human approval, apply, and a status result.

This project is built for the AI Cloud Engineer stack: Python, FastAPI, LangGraph, MCP, Terraform, and AWS-shaped services. It reuses patterns already proven in `supervisor-workflow/`: structured routing, Postgres checkpoints, approval gates, step and cost caps, FastAPI, and Redis.

The first working version runs locally. Groq is the default model. Terraform writes to a local AWS mock so a demo does not need a paid cloud account. Amazon Bedrock and a real AWS account are later adapters, using the same graph, tools, and modules.

## Why this project

The job asks for one engineer who can do four jobs together:

1. Build an agentic AI platform with LangGraph, tools, memory, MCP, evaluations, and policy.
2. Serve that platform with production-style FastAPI APIs, Pydantic models, and JWT auth.
3. Automate infrastructure with Terraform modules, pipelines, and governance.
4. Operate AWS-shaped services such as IAM, S3, DynamoDB, Lambda, API Gateway, and ECS.

A support-desk supervisor shows agent routing. This platform shows the job itself: agents that request infrastructure, policy that can refuse the request, and Terraform that creates the resources.

## What a successful demo looks like

A reviewer can do this without reading the code first:

1. Sign in and submit "Create a staging orders API with an S3 bucket and a DynamoDB table in us-east-1."
2. Watch the run move through plan, policy, approval, and apply.
3. See the Terraform plan and the policy decision before anything is created.
4. Approve the apply.
5. Read the created resource names, outputs, and run status from the API.
6. Submit "Make the bucket public" and see policy reject it with a reason.
7. Open the eval report and see routing and policy scores on a fixed request set.

## System flow

```mermaid
flowchart LR
    A[1. Developer sends an infra request] --> B[2. FastAPI checks JWT and request shape]
    B --> C[3. API stores a run and starts LangGraph]
    C --> D[4. Supervisor reads the request]
    D --> E[5. Planner agent selects Terraform modules]
    E --> F[6. Policy agent checks tags, region, size, and public access]
    F --> G{7. Policy allows the plan?}
    G -->|No| H[Reject and save the reason]
    G -->|Yes| I[8. Approval gate waits for a person]
    I -->|Rejected| H
    I -->|Approved| J[9. Terraform agent runs plan then apply]
    J --> K[10. Status agent records outputs]
    H --> L[11. API returns status, decision, and result]
    K --> L
```

The agents never call AWS or Terraform with free-form shell text. They call typed tools. Policy runs before apply. Apply waits for a person. Every run keeps a `thread_id`, a checkpoint, and a status the API can read later.

## Architecture

```mermaid
flowchart TB
    UI[Optional React console] --> API[FastAPI]
    Client[curl or script] --> API
    API --> Auth[JWT auth]
    API --> Runs[Run service]
    Runs --> Graph[LangGraph supervisor]
    Graph --> Planner[Planner agent]
    Graph --> Policy[Policy agent]
    Graph --> Approval[Approval gate]
    Graph --> TfAgent[Terraform agent]
    Graph --> Status[Status agent]
    Planner --> RAG[Module catalog RAG]
    Policy --> Rules[Governance rules]
    TfAgent --> MCP[MCP Terraform server]
    MCP --> TF[Terraform CLI]
    TF --> Cloud[LocalStack or AWS]
    Graph --> PG[(Postgres checkpoints and runs)]
    Runs --> Redis[(Redis run cache)]
    Graph --> LLM[Groq now, Bedrock later]
    Graph --> Obs[Traces, caps, evals]
```

### Layers

| Layer | Job |
|---|---|
| `api/` | HTTP routes, JWT, request validation, run start, approval, status |
| `agents/` | LangGraph supervisor and specialist nodes |
| `tools/` | Typed Python tools the agents may call |
| `mcp_server/` | MCP server that exposes the Terraform and catalog tools |
| `policy/` | Governance checks that return allow or deny with a reason |
| `terraform/` | Reusable modules and environment roots |
| `rag/` | Module-doc retrieval for the planner |
| `llm/` | Groq client now, Bedrock adapter later |
| `storage/` | Postgres runs and checkpoints, Redis status cache |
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
| Terraform | Approved plan | `plan` output, then `apply` output |
| Status | Terraform result | Resource IDs, outputs, and a final summary |

Routing stays structured. The supervisor writes a Pydantic `RouteDecision`, the same pattern as the support-desk project. A failed model reply retries, then falls back to a safe stop.

### Graph rules

- START goes to the supervisor.
- The supervisor may choose planner, policy, approval, terraform, status, or FINISH.
- Policy `deny` goes to status, then FINISH. Terraform does not run.
- Approval `no` goes to status, then FINISH.
- Terraform `apply` runs only after policy `allow` and approval `yes`.
- A step cap or cost cap stops the run and records the reason.
- Postgres saves a checkpoint after each node so a stopped run can resume.

## Request lifecycle

| Status | Meaning |
|---|---|
| `received` | API accepted the request |
| `planning` | Planner is selecting modules |
| `policy_check` | Policy is reviewing the plan |
| `rejected` | Policy or a person refused the change |
| `awaiting_approval` | Plan is allowed and waiting for a person |
| `applying` | Terraform is running |
| `succeeded` | Resources exist and outputs are saved |
| `failed` | A tool, model, or Terraform step failed |
| `stopped` | A cap or cancel stopped the run |

The API is the source of truth for status. Redis may cache a short-lived status view. Postgres keeps the run record and the LangGraph checkpoint.

## API design

All routes except `/health` and `/auth/token` require a JWT.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/auth/token` | Issue a demo JWT for a local user |
| `GET` | `/health` | API, Postgres, Redis, and Terraform readiness |
| `POST` | `/runs` | Start an infrastructure request |
| `GET` | `/runs/{run_id}` | Read status, plan, policy, and outputs |
| `POST` | `/runs/{run_id}/approval` | Send `yes` or `no` |
| `GET` | `/runs/{run_id}/events` | Read the step history |
| `GET` | `/modules` | List approved Terraform modules |
| `GET` | `/graph` | Return the Mermaid graph |

### Start request

```json
{
  "request": "Create a staging orders API with an S3 bucket and a DynamoDB table in us-east-1.",
  "environment": "staging",
  "owner": "platform-team"
}
```

### Run response

```json
{
  "run_id": "r-1001",
  "thread_id": "t-1001",
  "status": "awaiting_approval",
  "plan_summary": "Use modules/s3 and modules/dynamodb for staging orders.",
  "policy": {
    "decision": "allow",
    "reasons": []
  },
  "outputs": {}
}
```

Pydantic models own every request and response shape. The API rejects unknown environments, empty requests, and apply attempts that skipped approval.

## MCP server

The MCP server is the tool boundary. The Terraform agent and any later external agent use the same tools.

| Tool | Purpose |
|---|---|
| `list_modules` | Return approved modules and required variables |
| `validate_request` | Check environment, region, and owner before planning |
| `terraform_plan` | Write a workspace and run `terraform plan` |
| `terraform_apply` | Run `terraform apply` only for an approved run |
| `terraform_status` | Read the last plan or apply result |
| `get_run` | Read the saved run record |

`terraform_apply` checks the run record. If policy is not `allow`, or approval is not `yes`, the tool refuses and returns the reason. That keeps a second client from skipping the gate.

## Terraform design

Modules stay small and reusable. The first demo needs three:

| Module | Creates | Guardrails in variables |
|---|---|---|
| `modules/s3` | One bucket | Name prefix, environment tag, public access blocked |
| `modules/dynamodb` | One table | Billing mode, environment tag, point-in-time recovery flag |
| `modules/api` | Lambda plus API Gateway stub, or a local placeholder service | Runtime, memory limit, environment tag |

Environment roots:

| Root | Purpose |
|---|---|
| `envs/local` | LocalStack or filesystem-backed demo |
| `envs/staging` | Same modules, staging names and tags |

Each workspace lives under `workspaces/{run_id}/`. The Terraform agent copies the selected modules, writes `terraform.tfvars.json`, then runs plan or apply in that folder. One run cannot overwrite another run's state.

Required tags on every resource:

- `environment`
- `owner`
- `managed_by=agentic-infra-platform`
- `run_id`

## Governance policy

Policy is code, not a prompt. The policy agent may explain a decision. The rules decide it.

| Rule | Deny when |
|---|---|
| `allowed_environments` | Environment is not `local` or `staging` |
| `allowed_regions` | Region is not `us-east-1` |
| `required_tags` | Owner or environment is missing |
| `no_public_s3` | Request asks for a public bucket or public ACL |
| `approved_modules` | Plan names a module outside the catalog |
| `size_limits` | Lambda memory or table capacity is above the cap |
| `prod_blocked` | Request asks for production in the first version |

A deny result stores the rule names and a plain-language reason. The planner does not get a second chance to weaken a deny in the same run. A person can submit a new request.

## RAG for module choice

The planner does not invent module names. It searches a small catalog of module docs:

- module purpose
- required variables
- example requests
- forbidden uses

The first version can use a local embedding store or even keyword search over Markdown docs. Pinecone, OpenSearch, Weaviate, or Chroma can replace that store later. The planner still has to return module names that exist in `GET /modules`.

## Security

- JWT protects run routes.
- Demo users are local only. The token carries `sub` and `role`.
- `developer` can start a run and read their runs.
- `approver` can approve or reject.
- Tool calls use an allow-list. Unknown tools are refused.
- Terraform credentials stay in environment variables, never in prompts or run logs.
- Public S3, production deploys, and unapproved modules are denied by policy.
- Model prompts receive the request and catalog hits. They do not receive cloud keys.

## Observability and evals

Each run records:

- `run_id`, `thread_id`, user, and timestamps
- agent path
- token counts and estimated cost
- policy decision
- Terraform plan summary
- final status and error

The eval set is a fixed list of requests, similar to the 30 routing cases in the supervisor project. It scores three things:

1. Did the supervisor choose the right next agent?
2. Did policy allow or deny the request correctly?
3. Did the planner name only approved modules?

A run that applies infrastructure is not required for the eval score. Plan and policy are enough for the offline check.

## Local-first cloud plan

| Stage | Cloud target | Why |
|---|---|---|
| First demo | LocalStack plus local Terraform state | No AWS bill, same module code |
| Optional later | Real AWS account, `envs/staging` | Shows IAM, S3, DynamoDB, Lambda, API Gateway |
| Model now | Groq | Already used in this workspace |
| Model later | Amazon Bedrock adapter | Matches the job's cloud AI wording |

Bedrock AgentCore, Amazon Bedrock Agents, and Vertex AI stay out of the first version. The platform already shows the same ideas: tools, memory, gateways, policy, and evaluations. A Bedrock adapter can sit behind `llm/client.py` after the local path works.

## Folder plan

```text
agentic-infra-platform/
  README.md
  pyproject.toml
  .env.example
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
    models/
    api/
    agents/
    tools/
    mcp_server/
    policy/
    rag/
    llm/
    storage/
    guardrails/
    evals/
  scripts/
  web/                  # added after the API demo works
```

Package jobs stay separate, the same way `supervisor-workflow` groups `models/`, `storage/`, `api/`, `agents/`, `llm/`, and `guardrails/`.

## Build stages

Build one stage at a time. Each stage should run before the next stage starts.

| Stage | Result |
|---|---|
| 1 | FastAPI health route, Pydantic run models, in-memory run store |
| 2 | JWT demo login and protected `/runs` routes |
| 3 | Terraform `modules/s3` and a local `plan` command |
| 4 | Policy rules and a deny path for public buckets |
| 5 | LangGraph planner, policy, and status nodes |
| 6 | Approval gate and Terraform apply after `yes` |
| 7 | Postgres checkpoints, resume, step cap, and cost cap |
| 8 | MCP server for catalog, plan, apply, and status tools |
| 9 | Module-catalog retrieval for the planner |
| 10 | Eval set and score report |
| 11 | Redis status cache |
| 12 | Optional React console for request, approval, and status |
| 13 | Optional Bedrock adapter and real AWS staging apply |

Stage 1 through 7 make a complete local story. Stage 8 through 10 make the job-specific platform story. Stage 12 and 13 are extras.

## Out of scope for the first version

- Multi-account AWS Organizations
- Production applies
- A full internal developer portal
- Training or fine-tuning a model
- Vertex AI
- A custom agent runtime to replace LangGraph

Those items can be discussed as later work. The first version should be small enough to demo and explain.

## Design patterns

- Supervisor loop: one router, specialists return when done
- Shared state: every node reads and writes one run state
- Structured output: Pydantic decisions, plans, and policy results
- Approval gate: apply waits for a person
- Policy as code: rules decide, the model explains
- Tool allow-list: agents call named tools only
- Workspace isolation: one Terraform folder per run
- Checkpoint resume: a stopped run continues from Postgres
- Cache-aside: Redis stores a short-lived status view
- Adapter: Groq now, Bedrock later, same graph

## Skills this project shows

- Python services with FastAPI and Pydantic
- Async run start and status polling
- LangGraph orchestration, memory, and human approval
- MCP tool serving
- RAG over an internal module catalog
- Terraform modules, plan/apply, and state isolation
- Governance before infrastructure change
- JWT-protected APIs
- AWS resource shapes and a path to a real account
- Agent evaluation and run observability

## Decisions already made

- Project name: `agentic-infra-platform`
- Local first, AWS later
- Groq first, Bedrock adapter later
- Policy is code
- Apply requires policy allow and human approval
- React comes after the API demo
- The existing supervisor project stays as it is. This is a new project.

## Open choices

These can stay at the defaults unless you want a change before stage 1:

1. Cloud mock: LocalStack, or Terraform with local-only resources first
2. First modules: S3 and DynamoDB, with the API module in a later stage
3. Auth: local demo JWT, with one developer user and one approver user
4. UI: API and scripts first, React after stage 11
