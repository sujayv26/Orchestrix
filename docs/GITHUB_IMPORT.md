# GitHub import, synchronization and evidence

**Milestone 4.2** adds manual synchronization and permission-aware evidence to 4.1 import. An authorized manager can import new issues or sync changes into an isolated project view. A workspace administrator connects or disconnects the one repository approved for that project. The application makes only GitHub GET requests. Live repository access remains unverified. All examples and images below use synthetic data.

## Review captures

[Desktop sync](github-sync/sync-desktop-paper.png) · [Tablet graphite](github-sync/sync-tablet-graphite.png) · [Mobile sync](github-sync/sync-mobile-paper.png) · [Snapshot history](github-sync/history-mobile-graphite.png) · [Evidence](github-sync/evidence-desktop-paper.png) · [Blocker analysis](github-sync/planning-desktop-paper.png) · [Proposal inspection](github-sync/proposal-desktop-paper.png)

![Synthetic issue synchronization and current saved states](github-sync/sync-desktop-paper.png)

Earlier 4.1 import views · [Desktop list](github-import/issues-paper.png) · [Desktop detail](github-import/detail-paper.png) · [Mobile list](github-import/issues-graphite-mobile.png) · [Mobile detail](github-import/detail-graphite-mobile.png)

## What happens on import

1. React sends the project ID, active connection UUID, a request UUID and a starting page to FastAPI through the existing authenticated client. Writes use the CSRF token and trusted browser origin.
2. The service resolves the workspace from the project, checks live membership, role and the operator grant, then releases the database transaction. No external request runs while holding a plan lock.
3. The HTTPX provider checks the numeric repository ID, owner/name and issues capability. It reads up to two pages of 25 entries, sorted by creation time, and skips pull requests. It rejects wrong source URLs, unexpected IDs, malformed content and oversized payloads before persistence.
4. After I/O, the server rechecks the session, membership, grant and connection generation. It locks the workspace and project in the existing order. New issue snapshots, the actor-scoped receipt and a project audit event commit together. The official project version stays unchanged.
5. The UI displays the confirmed receipt and reloads permitted issues. Reads check repository and Issues access before exposing snapshots. Detail links are rebuilt from the authorized slug and validated issue number and checked again by the client. Text is rendered literally. A new issue becomes a versioned evidence document. Import and sync never create official tasks or run the planner.

Repeat the same request ID, connection and page after a lost response to get the same receipt. A new manual request skips existing issues, including changed ones. Disconnecting hides all snapshots and invalidates the active connection UUID. Reconnecting the same binding restores saved history under a new connection ID. Revoke local grants or disconnect if the project's audience changes.

## How synchronization works

1. **Sync issues** reads all states in ascending source update order, including closed and reopened issues. The first run for a connection starts at the beginning. Each request scans up to two pages of 25 entries. Continue manually when the receipt indicates more pages.
2. The service matches numeric repository and issue IDs and checks the issue number. New IDs create documents. Strictly newer source timestamps append versions and update the latest saved state. Older and equal timestamps leave existing versions intact. The state filter uses the latest saved state.
3. The next request overlaps the last observed update second to cover ties. A full batch that cannot advance the timestamp uses a page offset. A successful batch commits the cursor, receipt, snapshots and count-only `github.synchronized` audit event together. A concurrent winner invalidates a stale cursor. Refresh the status before continuing.
4. A failed page aborts the batch. The previous successful receipt stays visible. Retry the same operation after recovery. A timeout after commit can replay the receipt without duplicating history. A completed batch can still have more pages. Repeated observations can count as unchanged.

This captures observed states only. It cannot reconstruct intermediate edits, distinguish changes with the same update timestamp, detect deletion by absence or track transfers. Page order can change during a scan. Source links open the current issue. Use the pinned version in Orchestrix for historical review.

## How evidence stays scoped

A project role alone does not grant access to GitHub evidence. Each request must also satisfy the server grant and active connection checks. Search applies authorization before ranking. Disconnected or inaccessible issues disappear from mixed results. Manual notes remain available. Each citation keeps its exact version, original-text offsets and source metadata. Inspecting a proposal does not substitute newer content. Changed required evidence needs linked refresh and fresh review. Missing required access blocks application.

## Local demo with no GitHub account

Use a separate test database, Python 3.11, uv, Docker Compose and the [frontend prerequisites](DEVELOPMENT.md#react-intelligence-workspace). Start from the repository root in PowerShell. Pick an unused loopback port for the test database and a fresh Compose project name if this one is already running. Do not point this at an existing development or production database. The test service uses temporary storage and loses its contents when stopped.

```powershell
$env:ORCHESTRIX_ENVIRONMENT = 'testing'
$env:ORCHESTRIX_TEST_DATABASE_PORT = '15439'
$env:ORCHESTRIX_DATABASE_PORT = $env:ORCHESTRIX_TEST_DATABASE_PORT
$env:ORCHESTRIX_DATABASE_HOST = '127.0.0.1'
$env:ORCHESTRIX_DATABASE_NAME = 'orchestrix_test'
$env:ORCHESTRIX_DATABASE_USER = 'orchestrix_test'
$env:ORCHESTRIX_TEST_DATABASE_USER = $env:ORCHESTRIX_DATABASE_USER
$env:ORCHESTRIX_TEST_DATABASE_PASSWORD = [Guid]::NewGuid().ToString('N')
$env:ORCHESTRIX_DATABASE_PASSWORD = $env:ORCHESTRIX_TEST_DATABASE_PASSWORD
$env:ORCHESTRIX_AUTH_ALLOW_INSECURE_LOCAL_COOKIES = 'true'
$env:ORCHESTRIX_AUTH_TRUSTED_ORIGINS = '["http://127.0.0.1:5173","http://127.0.0.1:5178"]'
$env:ORCHESTRIX_LLM_PROVIDER = 'mock'
$env:ORCHESTRIX_LLM_LIVE_ENABLED = 'false'
docker compose -p orchestrix41demo --profile test up --wait postgres-test
Set-Location backend
uv sync --locked --python 3.11
uv run --no-sync python -m alembic upgrade head
uv run --no-sync python -m app.seed --with-logins
uv run --no-sync python -m uvicorn tests.github_demo:create_demo --factory --host 127.0.0.1 --port 8000 --no-access-log
```

The seed command shows the new synthetic passwords once. Keep them private. Use a clean shell without GitHub credentials or grants. The test-only factory refuses production, the wrong database name and live integration settings. Windows installations that block native Python drivers can use the [Linux container setup](DEVELOPMENT.md#linux-container-on-windows) with the equivalent testing profile, test database host `postgres-test`, container port 5432 and the test factory above. The reviewed run used Linux containers.

In another PowerShell terminal from the repository root, run the frontend.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

1. Open [Orchestrix](http://127.0.0.1:5173), sign in as the seeded manager and choose **Workspace Alpha → Sample E-commerce → GitHub**.
2. Check the **Synthetic repository** label. Verify access, connect and import. Four test issues should appear. Filter by state and open issue #42. Inspect its description, timestamps, labels and source link. The demo URL is illustrative.
3. Import again. Expect zero new issues and four skipped entries. Check **Audit** for the import and confirm the official task graph and project version are unchanged.
4. Select **Sync issues**. On a fresh fixture, expect one new issue (#51), one updated issue (#42) and three unchanged. Open #42 → **Snapshot history** and compare v1 with the OAuth blocker in v2. Repeat sync and confirm there is still one #42 and no v3.
5. In **Evidence**, select GitHub issues and search for `OAuth`. Inspect the highlighted v2 text. In **Planning → Blocker report**, enter “Authentication is blocked because OAuth configuration failed.” Select **Analyze blocker**. The offline mock should cite #42 and show the Authentication → Checkout → Quality Assurance path.
6. Select **Open in proposal review → Inspect source** on the GitHub citation. Compare the highlighted v2 text. Leave the proposal in draft and check the official plan is unchanged.
7. Sign in as the seeded viewer to check read-only access. As the manager, disconnect and confirm the list disappears. Stop both terminals with Ctrl+C. When done with the disposable data, run `docker compose -p orchestrix41demo --profile test stop postgres-test` from the repository root, then close the test shell.

## Deferred live verification (BLK-002)

The 4.1 attempt returned HTTP 404. Live repository access, real issue import and live synchronization remain unverified. The following setup is reference material for a separately authorized check. Do not retry credentials for 4.2.

The normal application starts with no GitHub connection. Do not reuse the Git credential manager, the CI token or a general account token. A local operator must independently confirm which repository and Orchestrix accounts may see the issue data. Connecting a repository never grants any GitHub user access to Orchestrix.

For an approved experiment, use a short-lived [fine-grained personal access token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) restricted to the selected repository. Use read-only [Metadata](https://docs.github.com/en/rest/repos/repos?apiVersion=2026-03-10#get-a-repository) and [Issues](https://docs.github.com/en/rest/issues/issues?apiVersion=2026-03-10#list-repository-issues). No write, Contents, Actions or account permissions are needed. Prefix validation cannot establish actual token permissions. Verify the permission screen and repository owner before use. Organization approval may be required.

Use the [standard local setup](DEVELOPMENT.md#getting-started) and the normal `app.main:create_app` factory. Migrate with `uv run --locked python -m alembic upgrade head`. Supply these **backend process settings** only after approval.

| Setting | Value |
| --- | --- |
| `ORCHESTRIX_ENVIRONMENT` | `local`. The personal credential is rejected in testing and production. |
| `ORCHESTRIX_GITHUB_GRANTS` | JSON array. One entry per repository and project. Replace every example ID and use the persistent numeric repository ID from GitHub. Include the administrator and each reader's Orchestrix UUID explicitly. |
| `ORCHESTRIX_GITHUB_TOKEN` | Inject from a private process environment or secret manager. Never add this value to a project file, frontend, command history or screenshot. |
| `ORCHESTRIX_GITHUB_TIMEOUT_SECONDS` | Default 5, range 1–15 seconds per request. |

```json
[{
  "workspace_id": "40c4a1eb-5b4a-4cc7-9331-8297e53683ab",
  "project_id": "776c510d-f353-4090-8bd4-ae6caf3c356b",
  "repository_id": 77,
  "repository": "example/orbit",
  "user_ids": ["66c1650b-e084-47c2-b8f4-a9a26efc7b12"]
}]
```

Restart the backend after changing the grant. Verify access from the authorized project, compare the numeric issue IDs and links with the approved repository and repeat the import. Revoke the token and confirm issue reads fail closed. Remove the credential and grant and restart. The credential is shared by the explicitly permitted local bindings. Per-user GitHub OAuth and continuous upstream permission reconciliation are outside this milestone. The operator is responsible for authorizing the local audience.

For a hosted product, prefer a [GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation) per authorized installation, selected repositories and narrowly scoped installation tokens. They expire after one hour. This avoids binding a hosted service to one developer's personal token but requires installation ownership checks, private-key management and rotation. No GitHub App, credential or hosted infrastructure was created.

## Limits and recovery

- The provider pins [REST version 2026-03-10](https://docs.github.com/en/rest/about-the-rest-api/api-versions), restricts requests to GitHub's API host and rejects redirects. Each page is limited to 2,000,000 bytes. Titles, bodies, labels and assignees are capped at 512 characters, 65,536 characters, 100 labels and 20 logins respectively. Invalid pages fail the batch.
- Only connection establishment failures get one retry. Throttling starts a process-local cooldown using [GitHub guidance](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api#handle-rate-limit-errors-appropriately). Wait before retrying. Per-process limits are 30 provider operations per user and 300 total per minute. Multiple workers do not share counters.
- The page cap is 1,000. Changes to the remote issue order between clicks may shift page boundaries. Identity checks prevent double insertion. A renamed or replaced repository fails verification. Repository migration, purging and retention automation are outside scope.
- The integration requires provider access even to read stored snapshots. A provider outage blocks those reads. Preserve the receipt when diagnosing a lost response. Never copy token values, private issue bodies or raw response payloads into support logs.
- [API contract](API_CONTRACT.md#16-github-issue-import) · [Database constraints](DATABASE_SCHEMA.md#github-issue-snapshots-41) · [Security policy](SECURITY.md#16-external-integration-security)

## Verification and review

Run backend quality checks in a clean testing shell with the disposable PostgreSQL settings from [Testing](TESTING_STRATEGY.md). Use `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, `uv run --locked mypy`, `uv run --locked python -m alembic check` and `uv run --locked python -m pytest --require-postgres`. Run the frontend lint, format, Vitest and build scripts from `frontend`. The [browser workflow](../.github/workflows/frontend-ci.yml) runs Playwright against a production build.

The integration suite uses HTTPX MockTransport and disposable PostgreSQL to test grants, role checks, rollback, replay, revocation and unchanged plans. Standard browser CI uses actual Orchestrix sessions with intercepted GitHub integration responses to exercise failure and recovery. The separate local Chromium walkthrough used real Orchestrix endpoints and mocked only the external transport. Neither validates live GitHub permissions. The local walkthrough exercises the offline mock planner separately after synchronization. There are no scheduled jobs, webhooks, automatic task conversion or GitHub writes. The separate [Intelligence workspace](PROJECT_INTELLIGENCE.md) can use authorized saved issues for reports and questions. See the [progress tracker](PROGRESS_TRACKER.md) for verification and review status.

## Installation-scoped operator path

BLK-002 remains open. The hosted adapter accepts operator-provisioned short-lived installation credentials via a secure runtime secret named `ORCHESTRIX_GITHUB_INSTALLATIONS`. It is disabled by default. Each entry binds installation_id, repository_id, workspace_id, project_id, expires_at and a redacted token to a matching grant. Requests resolve an exact tenant and repository tuple and fail closed before expiry. They reuse the existing read-only transport, identity checks, bounded pages and reauthorization. A token prefix alone cannot prove GitHub permissions.

Owner approval is required to register and install a GitHub App. Select only the intended repositories with read-only metadata and issues. Mint a separate [installation token](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app) per repository using repository_ids and reduced permissions. The operator must verify the installation owner, repository list, permission response and expiry. Never place the app private key in the browser. Rotation currently requires a fresh secret and process restart within the one-hour lifetime. Automated minting, webhook revocation, installation UI and live denial tests remain open. On revocation remove grants, revoke tokens at GitHub and verify evidence, review and citation denial. Do not retry the old PAT.
