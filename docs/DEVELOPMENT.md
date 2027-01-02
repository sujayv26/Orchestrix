# Development and API walkthroughs

Use the [portfolio runbook](../ops/README.md) for the isolated one-origin demo. The following examples are for separate local development and test services. Live provider execution requires explicit authorization.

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

Open `http://127.0.0.1:5173` and sign in with an existing Orchestrix account. Select a workspace and project. Workspace administrators can manage settings, roles and administrator grants. Adding a member requires the existing user's account UUID. `ORCHESTRIX_API_TARGET` in `frontend/.env.local` overrides the default proxy target `http://127.0.0.1:8000`. Vite proxies `/api/v1` and the [redirects for old bookmarks](API_CONTRACT.md#browser-bookmarks) on the same origin.

Open **Tasks** to search, filter and inspect committed work. Managers and contributors can create, assign, edit and archive tasks. When another person changes the plan during an edit, choose **Refresh latest version**, review the changed committed fields, then save again. The editor keeps your changes and incorporates newer values for the fields you left untouched.

For a local engineering intelligence demonstration, seed the isolated database with the [browser review demo](#browser-review-demo). Sign in as the contributor and select **Workspace Alpha** and **Sample E-commerce**. Open **Dependencies** and inspect Authentication's downstream path. In **Evidence**, add or search a note about the integration fixture and inspect its original version. In **Planning**, choose **Blocker report** and enter `Authentication is blocked because the integration fixture expired.` Choose a relevant evidence version and select **Analyze blocker**. Use **Open in proposal review** to inspect the comparison and pinned evidence, validate the draft and submit it. The planner uses the offline mock provider and keyword retrieval.

Sign in as the demo manager, open **Proposals**, and inspect the submitted changes and pinned evidence. Select **Approve and apply**, verify the displayed base version, check the confirmation box and confirm. Open **Audit** to see the applied event and recorded version transition. **Reject proposal** and **Request changes** record the manager's reason. A requested change can be corrected through **Create linked revision**.

Run `npm.cmd run lint`, `npm.cmd run format:check`, `npm.cmd run typecheck`, `npm.cmd test`, and `npm.cmd run build` from `frontend` to verify the application. See the [visual QA checklist](VISUAL_QA_CHECKLIST.md) for the browser acceptance checks.

Install Chromium, Firefox and WebKit with `npx.cmd playwright install chromium firefox webkit`. Playwright runs all three by default. Use `npm.cmd run test:e2e -- --project=chromium` for a single installed engine.

For the full acceptance suite, start a disposable FastAPI and PostgreSQL stack at `127.0.0.1:8000` with registration, loopback HTTP cookies and `http://127.0.0.1:5178` as a trusted origin. Use the [CI settings](../.github/workflows/frontend-ci.yml) and start `tests.browser_app:create_app` instead of the normal factory with a migrated `orchestrix_test` database, environment `testing`, recovery enabled and an empty private temporary directory in `ORCHESTRIX_E2E_INBOX`. Share that path with Playwright. This test-only factory delivers codes locally to synthetic UUID addresses. The tests consume and remove them. No public mailbox route exists. Do not include the inbox in artifacts. The regular API and Docker runtime have no test inbox. Set `ORCHESTRIX_API_TARGET` if the API runs on a different loopback port. From `frontend`, run:

```powershell
npm.cmd run build
$env:ORCHESTRIX_E2E_LIVE = '1'
$env:ORCHESTRIX_E2E_PRODUCTION = '1'
npm.cmd run test:e2e
```

The tests create synthetic accounts and resources. The HTML report and Chromium screenshot gallery are under `frontend/test-results/` and included in the **frontend-browser-verification** Actions artifact. [Frontend CI](../.github/workflows/frontend-ci.yml) · [Visual QA checklist and gallery index](VISUAL_QA_CHECKLIST.md)

### Browser review demo

Start the local PostgreSQL service and upgrade the database using the setup above. From `backend`, provision the synthetic workspace, project, tasks and sign-in accounts in an isolated development database.

```powershell
uv run --locked python -m app.seed --with-logins
uv run --locked python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

The seed command prints newly generated passwords for the demo manager, contributor and viewer. Keep them private. Repeating the seed preserves existing passwords and plan edits. The regular `app.seed` command leaves new identities credentialless. Start the [React workspace](#react-intelligence-workspace) in another terminal and open [sign-in](http://127.0.0.1:5173/). The template's loopback cookie setting is for local HTTP. Hosted environments use HTTPS and secure cookies. With the Linux container setup, run `app.seed --with-logins` through `docker exec orchestrix-backend-local uv run --no-sync python -m app.seed --with-logins`.

1. Sign in as the contributor and open **Workspace Alpha → Sample E-commerce → Dependencies**. Select **Authentication** to see its downstream paths to Checkout and Quality Assurance.
2. In **Planning → Blocker report**, enter `Authentication is blocked because the signing fixture expired.` Choose **Analyze blocker** and inspect the execution timeline. Open the draft in proposal review, validate and submit it. The official plan stays unchanged.
3. As the manager, open **Proposals** and inspect the comparison and pinned source. Choose **Approve and apply** and confirm. Only Authentication changes status. The project version increases once.
4. In **Audit**, filter for the applied proposal. Try a second draft to explore rejection, requested changes or a linked revision. An official edit after submission makes the review stale and requires a fresh decision.
5. As the viewer, inspect the plan and evidence. Proposal review and project audit stay restricted.

The single-click synthetic blocker shortcut belonged to the retired prototype. The example above uses the offline planner. [Current browser walkthrough and captures](AGENT_ORCHESTRATION.md#three-minute-offline-demonstration)

### Offline planning demo

Use an isolated local database. From `backend`, apply the current migrations and seed the demo users.

```powershell
uv run --locked python -m alembic upgrade head
uv run --locked python -m app.seed --with-logins
uv run --locked python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

The Docker-backed Windows setup above runs the same Python commands with `docker exec orchestrix-backend-local uv run --no-sync`.

1. Start the [React workspace](#react-intelligence-workspace) in another terminal. Sign in as the demo contributor at `http://127.0.0.1:5173/`. Open **Workspace Alpha → Sample E-commerce → Planning**.
2. Choose **Blocker report** and enter `Authentication is delayed by three calendar days because OAuth testing is incomplete.` Select **Analyze blocker**. Open the saved input and inspect the paths to Checkout and Quality Assurance. Marketing remains independent.
3. Open the draft. Edit its operations if needed, validate it and submit it. The official task statuses and project version are unchanged at submission.
4. Sign in as the demo manager and approve the submitted proposal. Authentication becomes blocked, downstream task statuses stay as they were, the project version increases once, and the applied mutation appears in **Audit**.
5. For the brief path, choose **Project brief** and enter `Create tasks: Catalogue, Checkout and QA.` Use a fresh demo project if these tasks already exist.
6. To try clarification, report `Checkout and Marketing are blocked.` Select the affected task and choose **Retry saved input** to reuse the saved report.

The browser planner uses a deterministic offline fixture for explicit task lists and recognizable blocker phrases. Fixtures used by automated tests exercise all five operation types and provider failures. An unknown task or ambiguous report can require clarification. The planner records reported delays and leaves dates and schedule impact unassessed when scheduling inputs are insufficient.

If a generation attempt fails, reopen **Open saved input** and retry where offered. Manual task and dependency edits and manual drafts remain available through the authenticated project API. The public API contract documents retry keys, source references, analysis-only requests and validation errors. [AI planning API](API_CONTRACT.md#10-ai-planning-endpoints)

Live OpenAI verification remains pending approval of the provider, exact model and budget. Per-session call and token budgets bound one execution. A global application spending limit requires separate controls.

### Keyword evidence demo

Use the isolated sample project and mock planner from the [offline planning demo](#offline-planning-demo). Run `uv run --locked python -m alembic upgrade head` from `backend` to apply the keyword indexes before starting the server.

1. Sign in as the demo contributor and open **Workspace Alpha → Sample E-commerce → Evidence**. Add a note titled `Synthetic authentication meeting` containing `Authentication is blocked while OAuth testing is incomplete.`
2. Search for `Authentication OAuth`. Open the result to see the highlighted excerpt, document ID, immutable version ID and original character range.
3. From **Planning**, generate a **Blocker report** draft for `Authentication is blocked because OAuth testing is incomplete.` Open the pinned note version from the draft, then validate and submit it for review. Inspect **Overview** to confirm Authentication is still `Todo` and the plan version is unchanged.
4. Return to the note and save version 2 with the text `Authentication still needs a callback test fixture.` The version history still opens the original text. Sign in as the demo manager and open the submitted proposal. Approval now marks the review stale. **Create refreshed draft** links to the prior proposal and pins the current note version for fresh validation and review.
5. To test a missing source, submit a new review while a note is available, then use **Archive note** as the demo manager. The prior review hides the archived source and blocks approval when it was required.

The evidence browser accepts pasted Unicode notes of up to 16,000 code points. PostgreSQL matches keywords in active notes using whole-word matching without stemming. It searches the latest version and keeps historical versions available through their source links until archival. The mock uses lexical relevance as a signal and reports when it has no supporting evidence. Arbitrary file uploads, external sources, and semantic retrieval are outside this milestone. [Evidence API](API_CONTRACT.md#9-document-and-evidence-endpoints)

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
$env:ORCHESTRIX_AUTH_TRUSTED_ORIGINS = '["http://127.0.0.1:18034","http://127.0.0.1:5173"]'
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

In another terminal, set `$env:ORCHESTRIX_API_TARGET = 'http://127.0.0.1:18034'` before starting the [React workspace](#react-intelligence-workspace). Sign in as the demo contributor at `http://127.0.0.1:5173/`. Open **Sample E-commerce → Evidence** and paste `Checkout rollout is on hold. The payment gateway sandbox returns an invalid redirect URL, so cardholder confirmation never completes.` Open the saved note and choose **Index current version**. Search for `Why are shoppers unable to finish paying?` in **Semantic** mode, then repeat in **Hybrid** mode. Open the cited version and inspect its text range. From **Planning**, create a blocker draft for `Checkout is blocked because payment confirmation is stuck.` The mock draft should cite the note and leave the official task status unchanged.

Index new or edited versions explicitly. Keyword search continues to serve current notes immediately and remains the default for the API, browser, and planner unless opted in. The local model targets English. The measured comparison covers a small synthetic corpus, and vector search starts with an exact scan within the authorized project. [Evaluation and limitations](RAG_DESIGN.md#reproducible-comparison)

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

For a local synthetic walkthrough use the [browser review demo](#browser-review-demo). Keep the hosted demo separate. At the signed-out home select **Explore demo** for a guided preview without credentials, or **Sign in** with an existing account. The workspace directory offers **New workspace**. A manager can open **New project** and choose a blank plan or a labeled synthetic sample. A saved workspace survives an interrupted setup. Return to its project list to continue.

For an authorized email test on a separate local installation, migrate to head, configure the exact browser origin and supply `ORCHESTRIX_AUTH_MAIL_FROM` and `ORCHESTRIX_AUTH_MAIL_KEY` through private configuration. Use a verified sender and a domain-restricted [sending key](https://resend.com/docs/dashboard/api-keys/introduction). Check that the account has a zero-cost allowance and cannot incur charges. No external delivery was enabled for this checkpoint. Enable only the requested local flows with `ORCHESTRIX_AUTH_REGISTRATION_ENABLED` and `ORCHESTRIX_AUTH_RECOVERY_ENABLED`. Restart after changing settings.

Choose **Create account**, request an email code and enter the code, name and password. After interruption, use **I have a code** with the same address. Sign in explicitly. Use **Forgot password?** to request a separate recovery code. Disable both local switches after testing and keep the mail key out of the repository. For API clients see the [auth contract](API_CONTRACT.md#4-authentication-endpoints) and [security policy](SECURITY.md#email-proof-and-recovery).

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

Project creation starts at version 1. The task write returns version 2 for the next mutation. If another request commits first, the API returns `409 VERSION_CONFLICT` and the current version. Fetch the current plan before deciding whether to retry. Lists accept bounded cursors and hide archived records by default. [API contract](API_CONTRACT.md)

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

An edge points from prerequisite to dependent. Managers and contributors can add and remove edges. Viewers can read the graph. Archiving a task keeps its stored dependencies for history and excludes that task and its edges from the active graph. [Dependency API](API_CONTRACT.md#8-dependency-endpoints)

### Analyze downstream tasks

Continue with the same authenticated PowerShell session and project.

```powershell
$start = $prerequisite.data.id
$impact = Invoke-RestMethod "$plan/tasks/$start/impact" -WebSession $demo
$impact.data | ConvertTo-Json -Depth 8
```

The result lists each downstream task, its current status, and a shortest path explaining the dependency. Tasks with `todo` or `in_progress` status are marked as potentially at risk. Scheduling is reported as `not_assessed`. [Task impact API](API_CONTRACT.md#task-impact-analysis)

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

The submitted draft retains its synthetic report, base project version and comparison. Checkout and Quality Assurance appear as downstream risks. Authentication keeps its official status. [Proposal API](API_CONTRACT.md#12-proposal-management-endpoints)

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

In the synthetic walkthrough, Authentication became `blocked`, Checkout and Quality Assurance stayed `todo` and were flagged as potentially at risk, and Marketing stayed unaffected. Approval advanced the version from 7 to 8 and created one decision and one applied audit event. The retry returned the same outcome. For a current pending proposal, send `{"reason":"..."}` to `/reject` or `/request-changes` to close review without changing the official plan. [Approval and rejection contracts](API_CONTRACT.md#13-approval-contract)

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

[Backend CI](../.github/workflows/backend-ci.yml) installs from the lockfile and runs dependency compatibility checks, Ruff and mypy on Python 3.11. The workflow starts disposable PostgreSQL, applies and checks migrations, and requires the PostgreSQL suite when running pytest and reporting coverage.

## Testing and evaluation

### Run the offline AI evaluation

Use the locked backend environment and the dedicated PostgreSQL test service. From `backend`, run the core evaluation against the existing `ORCHESTRIX_TEST_DATABASE_*` settings. The tests create temporary databases inside that test instance. If Windows Application Control blocks the PostgreSQL driver, run the same command inside the Linux test runner with the repository mounted. [PostgreSQL test setup](TESTING_STRATEGY.md)

```powershell
uv sync --locked
uv run --no-sync python -m tests.evaluation.runner --profile core
```

For the optional three-mode comparison, follow the [isolated pgvector setup](#optional-semantic-and-hybrid-evidence-demo) and [test database configuration](RAG_DESIGN.md#reproducible-comparison). In the Linux runner, install the locked `semantic` extra and set `ORCHESTRIX_REAL_EMBEDDING_DIR` to the pinned local model directory.

```sh
uv sync --locked --extra semantic
uv run --no-sync python -m tests.evaluation.runner --profile semantic
```

The commands write `backend/test-results/ai-evaluation-core.json` or `backend/test-results/ai-evaluation-semantic.json` by default. Pass `--output` to choose a location. Both use the mock planner and test manager review. The optional profile adds real local embeddings and requires the provisioned pgvector extension. The report records quality observations separately from failed guarantees and includes timings and reproducibility metadata. [Methodology and sample sizes](TESTING_STRATEGY.md#milestone-35-offline-evaluation)

## Local Google sign-in

Use a dedicated local PostgreSQL database and a single API worker with `--no-access-log`. Keep the portfolio off. Register the exact web callback `http://127.0.0.1:5173/api/v1/auth/google/callback` and include `http://127.0.0.1:5173` in the trusted origins for the Vite proxy. Use loopback cookies only for local HTTP.

Set the backend-only `ORCHESTRIX_GOOGLE_OAUTH_*` fields from [.env.example](../backend/.env.example) through private environment configuration. Set `ALLOWED_EMAILS` to a JSON array containing only the approved lowercase address before enabling local registration for the first login. An empty array does not restrict admission. Leave mail unconfigured for a Google-only trial. Native registration then remains unavailable. Restore registration to false after provisioning. Never add a secret to the frontend or a tracked file.

For offline browser checks use the disposable migrated `orchestrix_test` database, testing environment, no credentials for Google or mail, and `uv run --locked uvicorn tests.browser_app:google_app --factory --host 127.0.0.1 --port 8000 --no-access-log` from backend. From frontend set `$env:ORCHESTRIX_E2E_GOOGLE='1'` and run `npm run test:e2e -- google.pw.ts`. The test uses an ephemeral signing key and synthetic accounts. Never expose the test factory publicly.
