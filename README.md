# Orchestrix

### Intelligent Project Orchestration and Decision Support

Orchestrix is an AI-assisted project orchestration platform designed to transform unstructured project information into actionable plans, identify downstream dependency risks and recommend evidence-backed changes through human approval workflows.

AI interprets. Algorithms calculate. Humans decide. The backend enforces. The database records.

## Project status

**Phase 4.4 is closed for the implemented, offline-verified scope.** The [LangGraph workflow](docs/AGENT_ORCHESTRATION.md) coordinates project briefs, blockers, read-only questions and reports. Planning and Intelligence show the executed tools, measured durations and clarification outcomes. [Try the offline demonstration](docs/AGENT_ORCHESTRATION.md#three-minute-offline-demonstration) · [Resumed planning](docs/agents/resume.png) · [Question and execution details](docs/agents/desktop-paper.png)

Earlier milestones delivered the [Phase 3.7 frontend](docs/PHASE_3_7_ACCEPTANCE.md), [GitHub import, synchronization and evidence](docs/GITHUB_IMPORT.md) and [read-only reports and project Q&A](docs/PROJECT_INTELLIGENCE.md). The GitHub integration is disabled by default. Try the [synthetic walkthrough](docs/GITHUB_IMPORT.md#local-demo-with-no-github-account) without credentials.

The [Phase 4.4 closure record](docs/PROGRESS_TRACKER.md#phase-44-closure) documents unresolved task references and evidence relevance gaps. Live GitHub verification (BLK-002), live LLM quality and cost evaluation, manual accessibility verification, production load and recovery testing and deployment readiness remain open. Phase 5 has not started.

The backend implements application liveness, PostgreSQL readiness, local OpenAPI, local authentication, workspace administration, versioned task and dependency management, deterministic impact analysis, and structured proposal review. Managers can approve and apply changes, reject a proposal, or request a linked revision.

The [browser review interface](#browser-review-demo) reads authorized project data and supports the deterministic workflow from a synthetic blocker note through manager review and project audit history. It uses server-rendered Jinja2 pages and same-origin REST actions. The production-style React frontend belongs to Phase 3.

The [LLM provider foundation](#model-provider-check) includes a deterministic offline mock and an optional OpenAI Responses adapter. The synthetic provider check exercises versioned prompts, structured output validation, and bounded usage independently of the manual review workflow.

The [offline planning demo](#offline-planning-demo) accepts a project brief or blocker report, saves the exact input and creates a validated draft for the existing review workflow. A blocker analysis shows deterministic downstream risks and the reported delay when the input supplies a clear value and unit.

The [keyword evidence demo](#keyword-evidence-demo) uses versioned project notes as sources. Project members can search the current notes and open the exact note version cited by a proposal while the source is available.

All features described below represent planned capabilities unless explicitly marked as implemented.

## Problem statement

Modern engineering teams manage projects across task boards, documents, meetings and communication platforms.

When a task is delayed or blocked, identifying its downstream impact often requires manual investigation.

Orchestrix aims to simplify this process by combining natural language interpretation, deterministic dependency analysis, evidence retrieval and controlled project updates.

## Planned core features

- AI-assisted project plan generation.
- Natural language blocker reporting.
- Interactive task dependency visualization.
- Downstream dependency impact analysis.
- Evidence-backed project recommendations.
- Human-in-the-loop approval workflows.
- Workspace isolation and role-based access control.
- Version-controlled project changes.
- Transactional audit history.
- Project dashboard and management interface.

## Example scenario

An engineering team is developing an e-commerce application.

Authentication is delayed by three days.

The dependency graph contains:

Authentication → Checkout → Quality Assurance.

Marketing remains independent.

Orchestrix is designed to identify Checkout and Quality Assurance as potentially affected, retrieve the original supporting evidence, evaluate scheduling information and generate a structured proposal for manager review.

AI-proposed project changes require authorized manager approval. Managers and contributors may make permitted manual edits under the same backend authorization, version checks and audit rules.

```mermaid
flowchart LR
    Auth["Authentication<br/>Reported delay of three days"] --> Checkout["Checkout<br/>Potentially affected"]
    Checkout --> QA["Quality Assurance<br/>Potentially affected"]
    Marketing["Marketing<br/>Independent and unaffected"]
```

## How Orchestrix works

1. A user submits a project brief or reports a blocker.
2. The backend checks permissions and preserves the original input.
3. The planner interprets the input using the authorized project graph and relevant excerpts from current project notes.
4. Deterministic algorithms calculate dependency impact.
5. The backend validates the proposal and its exact source references and saves a draft.
6. An authorized manager or contributor submits the validated draft.
7. A manager approves, rejects or requests changes.
8. Approved changes are applied transactionally.
9. An audit event records the decision.

```mermaid
flowchart TD
    Input["Submit a project brief or blocker report"] --> Access["Authenticate and check permissions"]
    Access --> Context["Preserve input and retrieve permitted evidence"]
    Context --> Interpret["Interpret input with the AI planner"]
    Interpret --> Graph["Calculate dependency impact deterministically"]
    Graph --> Validate["Validate proposal and supporting evidence"]
    Validate --> Submit["Save draft and submit after validation"]
    Submit --> Review{"Authorized manager reviews proposal"}
    Review -->|Approve| Apply["Recheck authorization and project version"]
    Apply -->|Valid| Commit["Commit approved changes and audit event together"]
    Apply -->|Stale| Refresh["Require fresh review"]
    Review -->|Reject| Reject["Record rejection and preserve project plan"]
    Review -->|Request changes| Revise["Record reason and require a linked successor"]
```

## Proposed system architecture

Orchestrix will initially use a modular monolithic architecture.

Main components:

- React frontend.
- FastAPI backend.
- PostgreSQL database.
- Deterministic dependency graph engine.
- LLM-based planning service.
- Evidence retrieval service.
- Proposal validation service.
- Human approval service.
- Audit logging.

```mermaid
flowchart LR
    User["Project user"] --> Frontend["React frontend"]
    Frontend -->|REST requests| API
    subgraph Backend["FastAPI modular monolith"]
        API["API and authorization"]
        API --> Planner["AI planner"]
        API -->|Manager review and decision| Approval["Approval service"]
        Planner --> Retrieval["Permission-filtered evidence retrieval"]
        Planner --> Validator["Proposal validator"]
        Validator --> Graph["Deterministic dependency engine"]
        Validator --> Proposal["Proposal service"]
        Approval -->|Revalidate for application| ApplyChecks["Authorization, evidence and version checks"]
        Approval --> Audit["Audit logging"]
    end
    Planner <-->|Permitted context and model response| Model["External LLM provider"]
    Retrieval -->|Scoped evidence queries| DB[("PostgreSQL")]
    Proposal -->|Persist proposal| DB
    Approval -->|Apply authorized changes| DB
    Audit -->|Record decision in the same transaction| DB
```

## Technology stack

| Category | Planned technologies |
|---|---|
| Programming language | Python, TypeScript |
| Backend | FastAPI, Pydantic |
| Frontend | React, Vite, Tailwind CSS |
| Graph visualization | React Flow |
| Database | PostgreSQL |
| ORM and migrations | SQLAlchemy, Alembic |
| AI | Configurable LLM provider |
| RAG | Keyword retrieval in the MVP; embeddings and pgvector in an approved extension |
| Agent orchestration | LangGraph 1.3.6 in the Python backend, offline interpretation and PostgreSQL planning receipts |
| Background processing | Redis and Celery when required |
| Testing | pytest, Vitest, Playwright |
| Containers | Docker, Docker Compose |
| CI/CD | GitHub Actions |
| Version control | Git, Conventional Commits |

The planned authentication uses local email and passwords, Argon2id and server-managed browser sessions. The LLM provider and hosting platform remain open.

## Development roadmap

| Phase | Focus |
|---|---|
| Phase 0 | Product and technical documentation |
| Phase 1 | Backend and database foundation |
| Phase 2 | Dependency analysis and human approval |
| Phase 3 | AI planning, keyword evidence retrieval and frontend workflows |
| Phase 4 | Owner accepted the offline scope through 4.4, including integrations, reporting and LangGraph orchestration |
| Phase 5 | Deployment, evaluation and release from the validated core MVP |

Development progress will be tracked in docs/PROGRESS_TRACKER.md.

## Documentation

### Product planning

- [Product Vision](docs/PRODUCT_VISION.md)
- [Product Requirements Document](docs/PRD.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)

### Technical design

- [Technology Stack](docs/TECH_STACK.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Contract](docs/API_CONTRACT.md)
- [UI/UX Design](docs/UI_UX_DESIGN.md)
- [Frontend Design System](docs/FRONTEND_DESIGN_SYSTEM.md)
- [Frontend UI/UX Specification](docs/UI_UX_SPECIFICATION.md)
- [Motion Design Guidelines](docs/MOTION_DESIGN_GUIDELINES.md)
- [Frontend Component Map](docs/FRONTEND_COMPONENT_MAP.md)
- [Frontend Implementation Plan](docs/FRONTEND_IMPLEMENTATION_PLAN.md)
- [Visual QA Checklist](docs/VISUAL_QA_CHECKLIST.md)

### Artificial intelligence

- [AI Workflow](docs/AI_WORKFLOW.md)
- [RAG Design](docs/RAG_DESIGN.md)

### Engineering practices

- [Security](docs/SECURITY.md)
- [Testing Strategy](docs/TESTING_STRATEGY.md)
- [Coding Standards](docs/CODING_STANDARDS.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Git Workflow](docs/GIT_WORKFLOW.md)

### Project management

- [Development Progress](docs/PROGRESS_TRACKER.md)
- [Agent Instructions](AGENTS.md)
- [Contribution Guidelines](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

## Current repository structure

```
Orchestrix.build/
├── AGENTS.md
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── backend/
│   ├── app/
│   ├── tests/
│   ├── .env.example
│   ├── pyproject.toml
│   └── uv.lock
└── docs/
    ├── PRODUCT_VISION.md
    ├── PRD.md
    ├── DEVELOPMENT_ROADMAP.md
    ├── TECH_STACK.md
    ├── ARCHITECTURE.md
    ├── DATABASE_SCHEMA.md
    ├── API_CONTRACT.md
    ├── AI_WORKFLOW.md
    ├── RAG_DESIGN.md
    ├── UI_UX_DESIGN.md
    ├── SECURITY.md
    ├── TESTING_STRATEGY.md
    ├── DEPLOYMENT.md
    ├── CODING_STANDARDS.md
    ├── GIT_WORKFLOW.md
    └── PROGRESS_TRACKER.md
```

Additional application source directories will be introduced during their approved development phases.

## Getting started

### Windows PowerShell

Use CPython 3.11, uv and a running Docker engine with Compose. The verified setup used CPython 3.11.16 and uv 0.12.5. From the repository root, copy the environment template once and fill in both database password fields with distinct random values:

```powershell
Copy-Item backend/.env.example backend/.env
notepad backend/.env
docker compose --env-file backend/.env up --wait postgres
```

The ignored `backend/.env` file is read by Compose and the backend. The development service stores data in the `postgres_data` volume. With the default settings it listens on `127.0.0.1:15432`. Change the port in `backend/.env` if Windows has reserved it.

From the repository root, install dependencies and start the API:

```powershell
Set-Location backend
uv sync --locked --python 3.11
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed   # Optional synthetic demo data
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

If you need a workspace-local Python installation, run the following from the repository root before entering `backend`:

```powershell
$env:UV_PYTHON_INSTALL_DIR = Join-Path $PWD '.python-runtime'
uv python install 3.11.16 --install-dir $env:UV_PYTHON_INSTALL_DIR --no-bin --no-registry
```

If Windows Application Control blocks the uv-generated launcher or compiled mypy wheel, create the environment with CPython's launcher and build the same locked mypy release from its source distribution. From the repository root:

```powershell
$python = uv python find --no-python-downloads 3.11
& $python -m venv --without-pip backend/.venv
Set-Location backend
uv sync --locked --no-binary-package mypy --reinstall-package mypy
```

On Linux or macOS, run `uv run --locked python -m alembic upgrade head`, optionally run `uv run --locked python -m app.seed`, then start Uvicorn with the same module and flags from `backend`.

### Linux container on Windows

Use this PowerShell setup from the repository root if Windows Application Control blocks Psycopg's bundled DLL. It runs the same uv lockfile in Linux with access to both PostgreSQL services over the Compose network.

```powershell
docker compose --env-file backend/.env --profile test up --wait postgres postgres-test
$backendPath = (Resolve-Path backend).Path
docker run --detach --name orchestrix-backend-local --network orchestrix_default --publish 127.0.0.1:8000:8000 --mount "type=bind,source=$backendPath,target=/src,readonly" --workdir /src --env UV_PROJECT_ENVIRONMENT=/opt/venv --env PYTHONDONTWRITEBYTECODE=1 --env ORCHESTRIX_DATABASE_HOST=postgres --env ORCHESTRIX_DATABASE_PORT=5432 --env ORCHESTRIX_TEST_DATABASE_HOST=postgres-test --env ORCHESTRIX_TEST_DATABASE_PORT=5432 python:3.11-slim-bookworm sleep infinity
docker exec orchestrix-backend-local python -m pip install uv==0.12.5
docker exec orchestrix-backend-local uv sync --locked
docker exec orchestrix-backend-local uv run --no-sync python -m alembic upgrade head
docker exec orchestrix-backend-local uv run --no-sync python -m app.seed
docker exec orchestrix-backend-local uv run --no-sync python -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --no-access-log
```

| Local endpoint | Behavior |
|---|---|
| [`GET /health`](http://127.0.0.1:8000/health) | Process liveness |
| [`GET /ready`](http://127.0.0.1:8000/ready) | Application startup and PostgreSQL connectivity. Returns HTTP 503 when the database is unavailable. |
| [Swagger UI](http://127.0.0.1:8000/docs) | API documentation in the local environment |
| [`GET /openapi.json`](http://127.0.0.1:8000/openapi.json) | Local OpenAPI schema |

The versioned business API uses `/api/v1`. Settings use the `ORCHESTRIX_` prefix and can be set through the environment or `backend/.env`.

### React Intelligence Workspace

Start the existing backend and migrate the local PostgreSQL database using the preceding setup steps. For the same-origin Vite proxy, include `http://127.0.0.1:5173` in the backend's local `ORCHESTRIX_AUTH_TRUSTED_ORIGINS` while retaining the origin used for direct backend access. Follow the existing local cookie policy for loopback HTTP development.

```dotenv
ORCHESTRIX_AUTH_TRUSTED_ORIGINS=["http://127.0.0.1:8000","http://localhost:8000","http://127.0.0.1:5173"]
```

From the repository root, use Node.js 24.15+ within the 24.x line, or Node.js 26+:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open `http://127.0.0.1:5173` and sign in with an existing Orchestrix account. Select a workspace and project. Workspace administrators can manage settings, roles and administrator grants. Adding a member requires the existing user's account UUID. The existing review app is available at `/app`. `ORCHESTRIX_API_TARGET` in `frontend/.env.local` overrides the default proxy target `http://127.0.0.1:8000`; `/api/v1` and `/app` share the browser origin.

Open **Tasks** to search, filter and inspect committed work. Managers and contributors can create, assign, edit and archive tasks. When another person changes the plan during an edit, choose **Refresh latest version**, review the changed committed fields, then save again. The editor keeps your changes and incorporates newer values for the fields you left untouched.

For a local engineering intelligence demonstration, seed the isolated database with the [browser review demo](#browser-review-demo). Sign in as the contributor and select **Workspace Alpha** and **Sample E-commerce**. Open **Dependencies** and inspect Authentication's downstream path. In **Evidence**, add or search a note about the integration fixture and inspect its original version. In **Planning**, choose **Blocker report** and enter `Authentication is blocked because the integration fixture expired.` Choose a relevant evidence version and select **Analyze blocker**. Use **Open in proposal review** to inspect the comparison and pinned evidence, validate the draft and submit it. The planner uses the offline mock provider and keyword retrieval.

Sign in as the demo manager, open **Proposals**, and inspect the submitted changes and pinned evidence. Select **Approve and apply**, verify the displayed base version, check the confirmation box and confirm. Open **Audit** to see the applied event and recorded version transition. **Reject proposal** and **Request changes** record the manager's reason. A requested change can be corrected through **Create linked revision**.

Run `npm.cmd run lint`, `npm.cmd run format:check`, `npm.cmd run typecheck`, `npm.cmd test`, and `npm.cmd run build` from `frontend` to verify the application. See the [visual QA checklist](docs/VISUAL_QA_CHECKLIST.md) for the browser acceptance checks.

Install Chromium, Firefox and WebKit with `npx.cmd playwright install chromium firefox webkit`. Playwright runs all three by default. Use `npm.cmd run test:e2e -- --project=chromium` for a single installed engine.

For the full acceptance suite, start a disposable FastAPI and PostgreSQL stack at `127.0.0.1:8000` with registration, loopback HTTP cookies and `http://127.0.0.1:5178` as a trusted origin. The CI workflow contains the exact disposable test settings. Set `ORCHESTRIX_API_TARGET` if the API runs on a different loopback port. From `frontend`, run:

```powershell
npm.cmd run build
$env:ORCHESTRIX_E2E_LIVE = '1'
$env:ORCHESTRIX_E2E_PRODUCTION = '1'
npm.cmd run test:e2e
```

The tests create synthetic accounts and resources. The HTML report and Chromium screenshot gallery are under `frontend/test-results/` and included in the **frontend-browser-verification** Actions artifact. [Frontend CI](.github/workflows/frontend-ci.yml) · [Visual QA checklist and gallery index](docs/VISUAL_QA_CHECKLIST.md)

### Browser review demo

Start the local PostgreSQL service and upgrade the database using the setup above. From `backend`, provision the synthetic workspace, project, tasks and sign-in accounts in an isolated development database.

```powershell
uv run --locked python -m app.seed --with-logins
uv run --locked python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

The seed command prints newly generated passwords for the demo manager, contributor and viewer. Keep them private. Repeating the seed preserves existing passwords and plan edits. The regular `app.seed` command leaves new identities credentialless. Use the same loopback origin as the environment template when opening the [sign-in page](http://127.0.0.1:8000/app/login). The template's loopback cookie setting is for local HTTP. Hosted environments use HTTPS and secure cookies. With the Linux container setup, run `app.seed --with-logins` through `docker exec orchestrix-backend-local uv run --no-sync python -m app.seed --with-logins`.

| Interface route | Screen |
|---|---|
| `/app`, `/app/login` | Entry point and sign-in |
| `/app/workspaces`, `/app/workspaces/{workspace_id}` | Workspace and project selection |
| `/app/projects/{project_id}` | Official tasks, counts and plan version |
| `/app/projects/{project_id}/dependencies` | Directed relationships and selected task impact |
| `/app/projects/{project_id}/proposals`, `/app/proposals/{proposal_id}` | Proposal queue, review and linked drafts |
| `/app/projects/{project_id}/audit` | Manager-only project audit history |

1. Sign in as the demo contributor. Open **Workspace Alpha → Sample E-commerce** and select **Authentication** to inspect downstream paths to Checkout and Quality Assurance.
2. From **Overview**, create the synthetic blocker proposal. Validate and submit it. Confirm that Authentication still shows `todo` in the official plan.
3. Sign in as the demo manager, open **Proposals**, and review the frozen comparison and pinned evidence. Confirm and apply the proposal. Check that Authentication becomes blocked, Checkout and Quality Assurance retain their execution statuses, Marketing stays unaffected, and the plan version increases once.
4. Open **Audit history** and filter by `proposal.applied`. Try a second demo proposal to exercise rejection or request changes, then create and submit a linked revision. To demonstrate staleness, submit another draft and make an official task edit with the REST API before approval. The stale review offers a linked refresh.
5. Sign in as the viewer to inspect the official plan. Proposal review and audit access stay restricted. Workspace Beta is available only to its seeded member.

The dependency screen uses text paths, and linked revisions use a structured JSON form. Evidence display is limited to authorized references and their cited excerpts. Actor and assignee identifiers are displayed where the available resource data has no authorized display name. The interface requires JavaScript for sign-in and review actions.

Screenshots from the live synthetic walkthrough show the reviewed status change, pinned evidence, downstream paths and manager controls. [Desktop review](docs/assets/review-desktop.png) · [Mobile review](docs/assets/review-mobile.png)

### Offline planning demo

Use an isolated local database. From `backend`, apply the current migrations and seed the demo users.

```powershell
uv run --locked python -m alembic upgrade head
uv run --locked python -m app.seed --with-logins
uv run --locked python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

The Docker-backed Windows setup above runs the same Python commands with `docker exec orchestrix-backend-local uv run --no-sync`.

1. Sign in as the demo contributor at `http://127.0.0.1:8000/app/login`. Open **Workspace Alpha → Sample E-commerce → Overview**.
2. In **AI planning**, choose **Blocker report** and enter `Authentication is delayed by three calendar days because OAuth testing is incomplete.` Generate a draft. Open the saved input and inspect the paths to Checkout and Quality Assurance. Marketing remains independent.
3. Open the draft. Edit its operations if needed, validate it and submit it. The official task statuses and project version are unchanged at submission.
4. Sign in as the demo manager and approve the submitted proposal. Authentication becomes blocked, downstream task statuses stay as they were, the project version increases once, and the applied mutation appears in **Audit history**.
5. For the brief path, choose **Project brief** and enter `Create tasks: Catalogue, Checkout and QA.` Use a fresh demo project if these tasks already exist.
6. To try clarification, report `Checkout and Marketing are blocked.` Select the affected task and choose **Retry saved input** to reuse the saved report.

The browser planner uses a deterministic offline fixture for explicit task lists and recognizable blocker phrases. Fixtures used by automated tests exercise all five operation types and provider failures. An unknown task or ambiguous report can require clarification. The planner records reported delays and leaves dates and schedule impact unassessed when scheduling inputs are insufficient.

If a generation attempt fails, reopen **Open saved input** and retry where offered. Manual task and dependency edits and manual drafts remain available through the authenticated project API. The public API contract documents retry keys, source references, analysis-only requests and validation errors. [AI planning API](docs/API_CONTRACT.md#10-ai-planning-endpoints)

Live OpenAI verification remains pending approval of the provider, exact model and budget. Per-session call and token budgets bound one execution. A global application spending limit requires separate controls.

### Keyword evidence demo

Use the isolated sample project and mock planner from the [offline planning demo](#offline-planning-demo). Run `uv run --locked python -m alembic upgrade head` from `backend` to apply the keyword indexes before starting the server.

1. Sign in as the demo contributor and open **Workspace Alpha → Sample E-commerce → Evidence**. Add a note titled `Synthetic authentication meeting` containing `Authentication is blocked while OAuth testing is incomplete.`
2. Search for `Authentication OAuth`. Open the result to see the highlighted excerpt, document ID, immutable version ID and original character range.
3. From **Overview → AI planning**, generate a **Blocker report** draft for `Authentication is blocked because OAuth testing is incomplete.` Open the pinned note version from the draft, then validate and submit it for review. Inspect **Overview** to confirm Authentication is still `Todo` and the plan version is unchanged.
4. Return to the note and save version 2 with the text `Authentication still needs a callback test fixture.` The version history still opens the original text. Sign in as the demo manager and open the submitted proposal. Approval now marks the review stale. **Create refreshed draft** links to the prior proposal and pins the current note version for fresh validation and review.
5. To test a missing source, submit a new review while a note is available, then use **Archive note** as the demo manager. The prior review hides the archived source and blocks approval when it was required.

The evidence browser accepts pasted Unicode notes of up to 16,000 code points. PostgreSQL matches keywords in active notes using whole-word matching without stemming. It searches the latest version and keeps historical versions available through their source links until archival. The mock uses lexical relevance as a signal and reports when it has no supporting evidence. Arbitrary file uploads, external sources, and semantic retrieval are outside this milestone. [Evidence API](docs/API_CONTRACT.md#9-document-and-evidence-endpoints)

### Optional semantic and hybrid evidence demo

Use an isolated database and the pinned BGE ONNX export. The app verifies the local model and tokenizer digests before loading them. Save `onnx/model.onnx` as `model.onnx` and `tokenizer.json` together under the ignored `backend/test-results/semantic-models/bge-small-en-v1.5` directory. [Pinned model files](https://huggingface.co/BAAI/bge-small-en-v1.5/tree/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a)

From the repository root in PowerShell, start the disposable vector database and provision its extension and schema:

```powershell
$env:ORCHESTRIX_SEMANTIC_DATABASE_PASSWORD = [guid]::NewGuid().ToString('N')
docker compose -f compose.semantic.yaml --profile semantic up --wait postgres-semantic
docker compose -f compose.semantic.yaml --profile semantic exec -T postgres-semantic psql -v ON_ERROR_STOP=1 -U orchestrix_semantic -d orchestrix_semantic_dev -c "CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public" -c "CREATE SCHEMA IF NOT EXISTS orchestrix_vectors"
```

Use a separate Linux app container for the local browser demo. The database stays on the internal `orchestrix-semantic_default` network. For an egress-isolated app deployment, attach the app only to that internal network and expose it to the browser through a loopback relay.

```powershell
$backendPath = (Resolve-Path backend).Path
$env:ORCHESTRIX_DATABASE_PASSWORD = $env:ORCHESTRIX_SEMANTIC_DATABASE_PASSWORD
$env:ORCHESTRIX_AUTH_TRUSTED_ORIGINS = '["http://127.0.0.1:18034"]'
docker run --detach --name orchestrix-vector-demo --publish 127.0.0.1:18034:8000 `
  --mount "type=bind,source=$backendPath,target=/src,readonly" --workdir /src `
  --env UV_PROJECT_ENVIRONMENT=/opt/venv --env PYTHONDONTWRITEBYTECODE=1 `
  --env ORCHESTRIX_ENVIRONMENT=local --env ORCHESTRIX_DATABASE_HOST=postgres-semantic `
  --env ORCHESTRIX_DATABASE_PORT=5432 --env ORCHESTRIX_DATABASE_NAME=orchestrix_semantic_dev `
  --env ORCHESTRIX_DATABASE_USER=orchestrix_semantic --env ORCHESTRIX_DATABASE_PASSWORD `
  --env ORCHESTRIX_AUTH_ALLOW_INSECURE_LOCAL_COOKIES=true --env ORCHESTRIX_AUTH_TRUSTED_ORIGINS `
  --env ORCHESTRIX_SEMANTIC_MODEL_DIR=/src/test-results/semantic-models/bge-small-en-v1.5 `
  --env ORCHESTRIX_PLANNING_EVIDENCE_MODE=hybrid python:3.11-slim-bookworm sleep infinity
docker exec orchestrix-vector-demo python -m pip install uv==0.12.5
docker exec orchestrix-vector-demo uv sync --locked --extra semantic
docker network connect orchestrix-semantic_default orchestrix-vector-demo
docker exec orchestrix-vector-demo uv run --no-sync python -m alembic upgrade head
docker exec orchestrix-vector-demo uv run --no-sync python -m alembic -c alembic-semantic.ini upgrade head
docker exec orchestrix-vector-demo uv run --no-sync python -m app.seed --with-logins
docker exec orchestrix-vector-demo uv run --no-sync python -m uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000 --no-access-log
```

Sign in as the demo contributor at `http://127.0.0.1:18034/app/login`. Open **Sample E-commerce → Evidence** and paste `Checkout rollout is on hold. The payment gateway sandbox returns an invalid redirect URL, so cardholder confirmation never completes.` Open the saved note and choose **Index current version**. Search for `Why are shoppers unable to finish paying?` in **Semantic** mode, then repeat in **Hybrid** mode. Open the cited version and inspect its text range. From **Overview → AI planning**, create a blocker draft for `Checkout is blocked because payment confirmation is stuck.` The mock draft should cite the note and leave the official task status unchanged.

Index new or edited versions explicitly. Keyword search continues to serve current notes immediately and remains the default for the API, browser, and planner unless opted in. The local model targets English. The measured comparison covers a small synthetic corpus, and vector search starts with an exact scan within the authorized project. [Evaluation and limitations](docs/RAG_DESIGN.md#reproducible-comparison)

### Model provider check

From `backend`, run the synthetic check with the default mock. It needs no database or API credentials.

```powershell
uv sync --locked
uv run --locked python -m app.llm.smoke
```

The result reports `status`, provider, model, correlation ID and synthetic usage. The smoke command uses a fixed versioned prompt and synthetic input. The web application continues to serve manual review using its existing routes and services.

| Setting suffix after `ORCHESTRIX_LLM_` | Behavior |
|---|---|
| `PROVIDER` | `mock` by default. `openai` selects the optional adapter. |
| `LIVE_ENABLED` | `false` by default. The live command also requires `--live`. |
| `MODEL`, `API_KEY` | Empty by default. Live access requires the approved model ID and a private OpenAI API key. |
| `TIMEOUT_SECONDS`, `RETRY_ATTEMPTS` | Defaults are 20 seconds per provider call and zero retries. |
| `MAX_INPUT_TOKENS`, `MAX_OUTPUT_TOKENS` | Defaults are 2,048 input and 256 output tokens per generation. |
| `MAX_CALLS`, `TOKEN_BUDGET` | Required for live access. A mock session defaults to eight calls and 8,192 synthetic token units. |

Live verification is pending approval of the provider, model and usage budget. After that approval, set `ORCHESTRIX_LLM_PROVIDER=openai`, `ORCHESTRIX_LLM_LIVE_ENABLED=true`, and the approved `ORCHESTRIX_LLM_MODEL`, `ORCHESTRIX_LLM_MAX_CALLS`, and `ORCHESTRIX_LLM_TOKEN_BUDGET`. Supply `ORCHESTRIX_LLM_API_KEY` through the local environment or secret manager. Use a model that supports strict structured outputs and Responses input token counting. Set a call budget of at least two because one check performs a preflight count and one generation. Then run the explicit synthetic smoke command.

```powershell
uv run --locked python -m app.llm.smoke --live
```

Both the count and generation are OpenAI network requests and count against the run's call limit. Each generation attempt reserves the counted input and configured maximum output. An attempt with no reliable reported usage retains its full reservation. These controls bound one service session. Monetary and account-wide limits require separate provider-side controls. [OpenAI input token counting](https://developers.openai.com/api/docs/guides/token-counting)

The application writes JSON operational logs with a server-generated correlation ID, route template, HTTP status and duration. The same ID is returned in `X-Correlation-ID`. API errors use the documented error envelope and omit credentials, rejected input and internal exception details. The local server command disables Uvicorn access logging to avoid recording full request URLs alongside those structured logs.

### Provision a local demonstration account

Run the migrations first. For a loopback-only Uvicorn session, set `ORCHESTRIX_AUTH_ALLOW_INSECURE_LOCAL_COOKIES=true` and temporarily set `ORCHESTRIX_AUTH_REGISTRATION_ENABLED=true` in the ignored `backend/.env`. Restart the API, then provision the desired user through the browser API. The following PowerShell example prompts for credentials without storing them in the repository:

```powershell
$origin = 'http://127.0.0.1:8000'
$email = Read-Host 'Demo email'
$name = Read-Host 'Demo display name'
$credential = [PSCredential]::new($email, (Read-Host 'New password (at least 15 characters)' -AsSecureString))
$csrf = Invoke-RestMethod "$origin/api/v1/auth/csrf" -SessionVariable demo
$headers = @{ Origin = $origin; 'X-CSRF-Token' = $csrf.csrf_token }
$body = @{ full_name = $name; email = $email; password = $credential.GetNetworkCredential().Password } | ConvertTo-Json
Invoke-RestMethod "$origin/api/v1/auth/register" -WebSession $demo -Headers $headers -Method Post -ContentType 'application/json' -Body $body
Remove-Variable body, credential
```

Disable registration again and restart the API after provisioning. Use a new `GET /api/v1/auth/csrf` token before login and after each successful login. Keep browser cookies and send the token in `X-CSRF-Token` on writes. The authenticated user can see their UUID through `GET /api/v1/auth/me` and share it with their workspace administrator. Synthetic seed users have no sign-in credentials. Session, CORS, cookie and throttle settings are documented in [Security](docs/SECURITY.md).

### Create a project and task

With the local API running and a provisioned demo account, run this PowerShell example. The workspace creator is its first manager and administrator.

```powershell
$origin = 'http://127.0.0.1:8000'
$api = "$origin/api/v1"
$email = Read-Host 'Demo email'
$credential = [PSCredential]::new($email, (Read-Host 'Password' -AsSecureString))
$csrf = Invoke-RestMethod "$api/auth/csrf" -SessionVariable demo
$headers = @{ Origin = $origin; 'X-CSRF-Token' = $csrf.csrf_token }
$login = @{ email = $email; password = $credential.GetNetworkCredential().Password } | ConvertTo-Json
Invoke-RestMethod "$api/auth/login" -WebSession $demo -Headers $headers -Method Post -ContentType 'application/json' -Body $login
Remove-Variable login, credential
$csrf = Invoke-RestMethod "$api/auth/csrf" -WebSession $demo
$headers['X-CSRF-Token'] = $csrf.csrf_token
$workspace = Invoke-RestMethod "$api/workspaces" -WebSession $demo -Headers $headers -Method Post -ContentType 'application/json' -Body '{"name":"Demo planning"}'
$project = Invoke-RestMethod "$api/workspaces/$($workspace.id)/projects" -WebSession $demo -Headers $headers -Method Post -ContentType 'application/json' -Body '{"name":"Checkout project"}'
$headers['X-Expected-Project-Version'] = [string]$project.meta.project_version
$task = Invoke-RestMethod "$api/projects/$($project.data.id)/tasks" -WebSession $demo -Headers $headers -Method Post -ContentType 'application/json' -Body '{"title":"Validate checkout","priority":"high"}'
$task.meta.project_version
```

Project creation starts at version 1. The task write returns version 2 for the next mutation. If another request commits first, the API returns `409 VERSION_CONFLICT` and the current version. Fetch the current plan before deciding whether to retry. Lists accept bounded cursors and hide archived records by default. [API contract](docs/API_CONTRACT.md)

### Add a task dependency

Continue with the authenticated session and the project and task from the previous example. First create a prerequisite task, then send the version it returns with the new relationship.

```powershell
$plan = "$api/projects/$($project.data.id)"
$headers['X-Expected-Project-Version'] = [string]$task.meta.project_version
$prerequisite = Invoke-RestMethod "$plan/tasks" -WebSession $demo -Headers $headers -Method Post -ContentType 'application/json' -Body '{"title":"Implement authentication"}'
$headers['X-Expected-Project-Version'] = [string]$prerequisite.meta.project_version
$edge = @{
    prerequisite_task_id = $prerequisite.data.id
    dependent_task_id = $task.data.id
} | ConvertTo-Json
Invoke-RestMethod "$plan/dependencies" -WebSession $demo -Headers $headers -Method Post -ContentType 'application/json' -Body $edge
Invoke-RestMethod "$plan/graph" -WebSession $demo
```

An edge points from prerequisite to dependent. Managers and contributors can add and remove edges. Viewers can read the graph. Archiving a task keeps its stored dependencies for history and excludes that task and its edges from the active graph. [Dependency API](docs/API_CONTRACT.md#8-dependency-endpoints)

### Analyze downstream tasks

Continue with the same authenticated PowerShell session and project.

```powershell
$start = $prerequisite.data.id
$impact = Invoke-RestMethod "$plan/tasks/$start/impact" -WebSession $demo
$impact.data | ConvertTo-Json -Depth 8
```

The result lists each downstream task, its current status, and a shortest path explaining the dependency. Tasks with `todo` or `in_progress` status are marked as potentially at risk. Scheduling is reported as `not_assessed`. [Task impact API](docs/API_CONTRACT.md#task-impact-analysis)

### Submit a synthetic blocker proposal

Use an authenticated manager or contributor session in an editable demo project with Authentication → Checkout → Quality Assurance and an independent Marketing task. Set `$plan` to the project URL and `$authenticationId` to the UUID for the task named Authentication.

```powershell
$csrf = Invoke-RestMethod "$api/auth/csrf" -WebSession $demo
$draftHeaders = @{ Origin = $origin; 'X-CSRF-Token' = $csrf.csrf_token; 'Idempotency-Key' = [guid]::NewGuid().ToString() }
$body = @{ fixture = 'authentication_blocker'; task_id = $authenticationId } | ConvertTo-Json
$draft = Invoke-RestMethod "$plan/proposals" -WebSession $demo -Headers $draftHeaders -Method Post -ContentType 'application/json' -Body $body
$proposal = "$api/plans/$($draft.data.id)"
$validated = Invoke-RestMethod "$proposal/validate" -WebSession $demo -Headers $draftHeaders -Method Post
if ($validated.data.state -ne 'validated') { throw 'Review the proposal validation issues before submitting' }
Invoke-RestMethod "$proposal/diff" -WebSession $demo | ConvertTo-Json -Depth 12
$draftHeaders['Idempotency-Key'] = [guid]::NewGuid().ToString()
$reviewed = Invoke-RestMethod "$proposal/submit" -WebSession $demo -Headers $draftHeaders -Method Post
```

The submitted draft retains its synthetic report, base project version and comparison. Checkout and Quality Assurance appear as downstream risks. Authentication keeps its official status. [Proposal API](docs/API_CONTRACT.md#12-proposal-management-endpoints)

### Approve the reviewed blocker

Use an authenticated manager session for the same workspace. Use `$demo` as `$managerSession` when the original session belongs to a manager.

```powershell
$managerCsrf = Invoke-RestMethod "$api/auth/csrf" -WebSession $managerSession
$reviewHeaders = @{
    Origin = $origin
    'X-CSRF-Token' = $managerCsrf.csrf_token
    'X-Expected-Project-Version' = [string]$reviewed.data.base_version
}
$approved = Invoke-RestMethod "$proposal/approve" -WebSession $managerSession -Headers $reviewHeaders -Method Post
$retry = Invoke-RestMethod "$proposal/approve" -WebSession $managerSession -Headers $reviewHeaders -Method Post
$approved.data
$retry.data.audit_event_id -eq $approved.data.audit_event_id
Invoke-RestMethod "$plan/tasks/$authenticationId" -WebSession $managerSession
```

In the synthetic walkthrough, Authentication became `blocked`, Checkout and Quality Assurance stayed `todo` and were flagged as potentially at risk, and Marketing stayed unaffected. Approval advanced the version from 7 to 8 and created one decision and one applied audit event. The retry returned the same outcome. For a current pending proposal, send `{"reason":"..."}` to `/reject` or `/request-changes` to close review without changing the official plan. [Approval and rejection contracts](docs/API_CONTRACT.md#13-approval-contract)

### Backend checks

From the repository root, start the separate, disposable PostgreSQL test service, then run the backend checks:

```powershell
docker compose --env-file backend/.env --profile test up --wait postgres-test
Set-Location backend
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest --require-postgres --cov=app --cov-report=term-missing
```

For the Linux container setup, run these checks from the repository root:

```powershell
docker exec orchestrix-backend-local uv run --no-sync ruff check . --no-cache
docker exec orchestrix-backend-local uv run --no-sync ruff format --check . --no-cache
docker exec orchestrix-backend-local uv run --no-sync python -m mypy --cache-dir /tmp/orchestrix-mypy
docker exec --env COVERAGE_FILE=/tmp/orchestrix-coverage orchestrix-backend-local uv run --no-sync python -m pytest -o cache_dir=/tmp/orchestrix-pytest --require-postgres --cov=app --cov-report=term-missing
```

On Linux or macOS with a native Python install, use `uv run --locked ruff` for Ruff and `uv run --locked python -m` for mypy and pytest. To run unit tests only, pass `--ignore=tests/integration`. The full suite creates and drops randomly named scratch databases inside the dedicated test service.

The PostgreSQL foundation uses PostgreSQL 17.12, SQLAlchemy 2.0.59, Alembic 1.20.1 and Psycopg 3.3.10. `backend/uv.lock` pins the complete Python dependency graph.

[Backend CI](.github/workflows/backend-ci.yml) installs from the lockfile and runs dependency compatibility checks, Ruff and mypy on Python 3.11. The workflow starts disposable PostgreSQL, applies and checks migrations, and requires the PostgreSQL suite when running pytest and reporting coverage.

## Engineering principles

- Modular and maintainable architecture.
- Deterministic dependency analysis.
- Validated AI outputs.
- Evidence-backed recommendations.
- Human-controlled project decisions.
- Secure multi-tenant access.
- Automated testing.
- Meaningful Conventional Commits.
- Incremental GitHub development.
- Reproducible deployment.

## Security and privacy

Orchestrix is designed to enforce workspace isolation, role-based authorization, permission-filtered evidence retrieval and controlled project modifications.

Security requirements and planned validation procedures are documented in docs/SECURITY.md.

These are design requirements, not claims of completed security certification or production readiness.

## Testing and evaluation

### Run the offline AI evaluation

Use the locked backend environment and the dedicated PostgreSQL test service. From `backend`, run the core evaluation against the existing `ORCHESTRIX_TEST_DATABASE_*` settings. The tests create temporary databases inside that test instance. If Windows Application Control blocks the PostgreSQL driver, run the same command inside the Linux test runner with the repository mounted. [PostgreSQL test setup](docs/TESTING_STRATEGY.md)

```powershell
uv sync --locked
uv run --no-sync python -m tests.evaluation.runner --profile core
```

For the optional three-mode comparison, follow the [isolated pgvector setup](#optional-semantic-and-hybrid-evidence-demo) and [test database configuration](docs/RAG_DESIGN.md#reproducible-comparison). In the Linux runner, install the locked `semantic` extra and set `ORCHESTRIX_REAL_EMBEDDING_DIR` to the pinned local model directory.

```sh
uv sync --locked --extra semantic
uv run --no-sync python -m tests.evaluation.runner --profile semantic
```

The commands write `backend/test-results/ai-evaluation-core.json` or `backend/test-results/ai-evaluation-semantic.json` by default. Pass `--output` to choose a location. Both use the mock planner and test manager review. The optional profile adds real local embeddings and requires the provisioned pgvector extension. The report records quality observations separately from failed guarantees and includes timings and reproducibility metadata. [Methodology and sample sizes](docs/TESTING_STRATEGY.md#milestone-35-offline-evaluation)

The planned testing strategy covers:

- Unit tests.
- Integration tests.
- API tests.
- Frontend tests.
- End-to-end tests.
- Security tests.
- Concurrency tests.
- AI and RAG evaluations.
- Performance benchmarks.

Actual test results and measured benchmarks will be documented after implementation.

## Future enhancements

- Specialized multi-agent workflows.
- Meeting transcription.
- Calendar integration.
- Advanced scheduling recommendations.
- Resource allocation recommendations.
- Project risk forecasting.

Future enhancements will be introduced only after core requirements have been validated.

## Contributing

Review CONTRIBUTING.md and docs/GIT_WORKFLOW.md before making changes.

All contributions should follow documented requirements, coding standards, security controls and meaningful Conventional Commit practices.

## Author

Sujay V.

B.Tech — Computer Science and Engineering (AI-Driven DevOps).

Jain University, Bengaluru.

Orchestrix is a software engineering portfolio project focused on backend systems, Agentic AI, retrieval-augmented generation, system design and DevOps.

## License

License selection is pending.

Do not assume the project is open source or grant redistribution rights until a license has been explicitly selected.

## Project philosophy

Intelligent project management should support human decisions, not remove human accountability.

---
