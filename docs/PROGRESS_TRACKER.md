# Orchestrix — Development Progress Tracker

## 1. Project information

- Project name: Orchestrix.
- Project owner: Sujay V.
- Project root: Orchestrix.build.
- The owner accepted [Phase 5](#phase-5-closure) for the verified synthetic portfolio demonstration.
- Latest engineering acceptance covers the [Phase 6 implementation](#phase-6-recovery-ledger). Phase 5 remains the only hosted scope. Email delivery and public registration are on hold.
- The owner accepted [frontend consolidation](#frontend-consolidation) in [PR #26](https://github.com/sujayv26/Orchestrix/pull/26).
- Phases 1 and 2 and the approved offline scope of Phases 3 and 4 are complete. See [Phase 4.4 closure](#phase-44-closure) for verification and remaining release gates.
- Git initialization: Initialized locally on main.
- GitHub repository: sujayv26/Orchestrix. GitHub reported public visibility during Phase 6 owner review. Earlier private status entries are historical.
- Application-level GitHub integration: [Read-only issue import, manual synchronization and permission-aware evidence](GITHUB_IMPORT.md) merged. Live verification is deferred and remains a release gate (BLK-002).
- [Restricted synthetic portfolio demo](https://orchestrix-portfolio-6g4s.onrender.com) verified on Render Free. The public source repository does not grant application access.

## Phase 6 recovery ledger

Work began on `feat/saas-productization` from `b598b8f`. The following entries are chronological. [Engineering acceptance](#phase-6-engineering-acceptance) supersedes earlier branch and merge holds. Preserve manual deployment, restricted reviewer access and the [activation gates](RELEASE_REVIEW.md#before-activating-a-beta).

### 6-A | Public entry and walkthrough

- Pushed `3c9f42720bacf8f8d2d0c7851a90774b59479723`. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52914404269) passed.
- Implemented signed-out home, interactive release example, accessible theme controls and a three-step tour using verified hosted screenshots. The tour needs no session or workspace read. Existing members retain the directory. Protected deep links and expired sessions retain sign-in.
- The previous entry required credentials to see the product. New members also had no guided first project. Directory copy now explains the next step. The account action stays closed when email access is unavailable.
- Production build and type check passed. ESLint on src and e2e and Prettier on changed files passed. Four current app Vitest cases and four Chromium cases passed, including a scoped axe check and widths 320 to 1440. One live-stack case skipped. Use Vitest `--dir src` and ESLint `src e2e` locally because an ignored Phase 4 snapshot under test-results contains old tests and configuration.
- Reproduce with `npm run dev` from frontend and a local API, or run Playwright `landing.pw.ts` with its stubbed signed-out session. Captures stay under frontend/test-results/phase6.

### 6-B | Email verification and first project

- Branch delivery under `feat(auth): verify email ownership and guide first project setup`. Resolve the commit with `git log --oneline --grep="verify email ownership"`. The reviewed portfolio remains on main with no database, credential or configuration changes.
- Added Alembic `20261231_0011`, purpose-bound email codes, verified-only recovery and session revocation. Reused sign-in, logout, CSRF, throttling, manager permissions and project transactions. Setup resumes from persisted memberships and projects. The optional sample adds five synthetic tasks, four dependencies and ten audit events. See [account security](SECURITY.md#email-proof-and-recovery) and [local verification](DEVELOPMENT.md#provision-a-local-demonstration-account).
- Disposable PostgreSQL passed 40 authentication, migration and portfolio checks plus 19 project, configuration and mail checks. Ruff and mypy passed. The frontend build, ESLint and 11 focused Vitest cases passed. Chromium completed the tour, real workspace administration and registration through reset. The interrupted verification case passed in Chromium and Firefox. Local WebKit exited at launch on Windows before executing the case. Check the final branch workflow for Linux WebKit.
- Next review the branch checks, then obtain approval for a controlled email test using a verified sender and a restricted sending key with zero billable overage. No live mail was sent. Keep registration closed pending security acceptance. Google sign-in is deferred. This initial handoff preceded the later authorization for 6-C through 6-F. Deployment, visibility changes and merge remain outside scope.

### 6-B acceptance and 6-C admission
- Verified remote `0962f8dc1e0b70b6d55e2b775041bc3ac82b69bf`. [Backend](https://github.com/sujayv26/Orchestrix/actions/runs/52916057504) and [Ubuntu frontend including WebKit](https://github.com/sujayv26/Orchestrix/actions/runs/52916057542) succeeded. Resend delivery still requires a verified identity, restricted key and zero-overage confirmation.
- New SaaS mode defaults off, forbids the portfolio database, requires verified identities and enforces admission, account and storage caps. Focused Linux authentication, configuration and capacity tests passed 23 cases against disposable PostgreSQL. No change to the hosted service.

### 6-C collaboration
- Admission pushed at `774e84d0099c58741d659fa20dcb618e84ec4efc`. Added email-bound in-app invitations, role and sender rechecks, authenticated closure and the directory and settings controls. Migration 0012 is additive. Logical workspace deletion revokes access and retains project records.
- Linux beta, migration and workspace tests passed 38 cases. Linux mypy passed 174 files. Frontend Vitest passed 47 cases. ESLint and types passed after splitting the inbox hook. Browser integration remains to be checked.

### 6-D controlled integrations
- Collaboration pushed at `531c214c234c20afd428fb584f4515c2467be759`. Migration 0013 reserves daily workflow usage. HTTP remains offline. Operator-only evaluation requires an explicit grant inside the graph and reserves the worst-case priced token budget before generation. Added sign-in aliases and warnings for weak blocker matches. Scoped installation credentials reject expired and mismatched grants. BLK-002, external token issuance and live model verification remain open.
- Linux planning, evaluation and workflow tests passed 35 cases. A separate installation, quota and migration run passed 35 cases. Linux mypy passed 177 files. No live credentials used.

### 6-E analytics and paired pilot
- Workflow budgets pushed at `c61e69d256f466604e78b9cc14da2e3a0dca7802`. Migration 0014 adds sample exclusions, optional measurements and an audit time index. Analytics requires an explicit platform grant or active workspace administration. Only admitted production accounts count toward adoption.
- Linux passed 35 beta and migration tests including synthetic exclusion, private access, deduplication and legacy upgrades. Linux mypy passed 179 files. Vitest passed 47 cases. Frontend build, type check and lint passed. Chromium passed local landing and SaaS onboarding through password reset with the synthetic mailbox. Earlier branch CI caught transient low wordmark contrast during its fade. The landing page now keeps text visible while the orbit animates. Additional CI exercises SaaS onboarding on Linux.

### 6-F local verification
- Analytics pushed at `26596f75928ef551a3f2afd964fc02b9015ae717`. Revoking administrator access now invalidates outstanding invitations. The invitation and analytics queries share the authenticated cache eviction policy. The browser test selects the exact rehearsal label after adding that label to the pilot results.
- Linux passed ten beta and workspace checks. Vitest passed 47 cases, production build passed, and local Chromium passed the landing and SaaS onboarding tests. Windows Firefox exited before executing. Verify all three on the final Linux PR. Render reports main, manual deployment and Free. The portfolio remains untouched.
- The isolated database restored revision 0014 and matching counts. Two and four concurrent synthetic readers completed 24 and 48 reads on a constrained container. Local bytecode preparation targets startup overhead. See the release review for limitations.

### 6-F browser and concurrency follow-up
- Verified push of `218cf7c9f4c60a565ee9c70d2be639b13cf8311d` with [backend](https://github.com/sujayv26/Orchestrix/actions/runs/53117535843) and [frontend](https://github.com/sujayv26/Orchestrix/actions/runs/53117535920) green. The preceding pilot label failure is resolved.
- Added an independent verified viewer journey through an invitation, graph read, denied write and denied analytics read. The manager workflow opens a real project, keyboard-selects a dependency and inspects the answer and execution record. Chrome-based local Playwright passed both SaaS cases in 18.8 seconds with disposable PostgreSQL. Windows Firefox and WebKit launch limitations remain local.
- Concurrent dashboard requests could exhaust four slots. A two-second semaphore wait now absorbs bursts. Six Linux beta tests passed including a one-slot queue and rate-limit regression. Linux mypy passed 179 files and Ruff passed. The SaaS CI fixture permits 1,000 requests per minute because all three engines share one peer. The default remains 180.

### 6-F access checks
- Verified `ee36596b65a87d3bf513e70d0cef2daca172b910` on the feature branch. [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/53156887780) passed. The revised local container reached the startup log in 52.02 seconds and returned 200 on 72 constrained reads.
- Two additional Linux PostgreSQL regressions passed. A configured platform reader can open aggregate analytics without reading another workspace or counting staff. Two activities from one returning participant count once on the seventh subsequent day. Restoring workspace administrator access does not revive an older invitation.

### 6-F handoff for owner review
- Verified push of `1b68ebce99d20a378aa0f5f812258cdbdd85cbf6`. Linux mypy passed 179 files and the two new PostgreSQL cases passed. No live provider calls or hosted writes. The [review guide](SAAS_BETA.md) links eleven original local captures. The [release checklist](RELEASE_REVIEW.md#phase-6-owner-review) covers constrained startup, warm reads, restore evidence and outstanding acceptance requirements.
- Trivy reported 54 high package matches across 17 advisories and zero critical matches. Gitleaks through the test commit reviewed 112 commits and reported one known tokenizer checksum. See the final [feature PR and checks](https://github.com/sujayv26/Orchestrix/pulls?q=is%3Apr+head%3Afeat%2Fsaas-productization) for the review head SHA and Ubuntu results.
- Owner gates include verified cost-safe email, retention, residual vulnerability review, manual accessibility, hosted workload and recovery evidence. Optional live AI and GitHub App approval remain separate. Public admission, deployment, merge and publication stay closed.

### Review visibility and final security checks
- Verified the documentation push at `1980952998f1fff0ce3caf51e72429dfcd93d243`. The GitHub API and an unauthenticated read both confirmed public visibility. The owner approved opening the PR on the existing public repository with visibility unchanged. Keep the hosted demo restricted.
- Gitleaks reported no match in the documentation increment. Trivy found no high or critical vulnerabilities in either lockfile. The container findings remain open.

### Phase 6 engineering acceptance

- On 1 January 2027 [PR #31](https://github.com/sujayv26/Orchestrix/pull/31) merged as `102a158193dae9b6117137506aee1fd2fd5f1150`. The parents are `b598b8f97d18d87b2ac9ab5e26ebe8e25bd6c24b` and approved head `30a4a6d0c236d1617f5d611a518242b5c32c2288`. All eleven original commits remain reachable. The merged tree matches the approved head. Local and remote main were synchronized. Removed the merged feature refs after checking PR, workflow, deployment and integration dependencies. Visibility remained public.
- The three [PR checks](https://github.com/sujayv26/Orchestrix/pull/31/checks) passed. The [main backend run](https://github.com/sujayv26/Orchestrix/actions/runs/53160224820) passed 353 tests with five skips, 93% coverage and 179 mypy files. Forty offline evaluation cases passed with one pytest warning and zero recorded security failures. The [main frontend run](https://github.com/sujayv26/Orchestrix/actions/runs/53160224894) passed 47 Vitest cases, 66 standard Playwright cases and six dedicated SaaS cases on Ubuntu Chromium, Firefox and WebKit. Three SaaS-only tests were skipped during the standard pass. The container gate runs on PRs and manual dispatch.
- The [isolated acceptance rehearsal](RELEASE_REVIEW.md#engineering-acceptance-on-1-january-2027) covered verified PostgreSQL TLS, migrations, two restores, default closure, synthetic exclusions, role checks and concurrent edits. Test-only actors were verified with an in-process inbox, excluded from production aggregation and never sent to a provider.
- Render reported the earlier restricted deployment and manual settings. No hosted mutation, live AI request, integration credential retry or expenditure. The owner has no sending domain and chose to hold real email and registration. Neon backup configuration, hosted isolation, rollback and real capacity remain unverified. No real adoption or productivity results were collected.

### Hosted deployment recovery on 2 January 2027

- [PR #32](https://github.com/sujayv26/Orchestrix/pull/32) merged documentation head `fc33df339d19bcb93da11b99bcad594d87cb2bf0` as `a6448ea6cd589990dea03430b951eb61b5e91d77` on 1 January. Five documentation files changed. No workflow path matched. The PR #31 runtime and its passing checks still apply.
- Restored Neon access through the existing named CLI OAuth profile. No reauthentication or new key is needed. The Free project and PostgreSQL 18 endpoint responded over verified TLS. The hosted database remained at `20261229_0010`. No hosted migrations, writes or service changes were made.
- [Restore and migration evidence](RELEASE_REVIEW.md#neon-rehearsal-on-2-january-2027) covers two local restores from a fresh encrypted logical backup, the clean and populated upgrade paths, limited permissions and the Phase 5 fallback. The temporary copies and key were discarded. No durable backup was created.
- The owner confirmed Render Free headroom and zero paid overages for this period. The service inventory still showed only the restricted manual deployment. No new spend. The preferred free hostname remains unassigned to this project. Registration, recovery and real mail stay off.
- **Owner hold.** No image publication or deployment. Resume at the [isolated deployment gates](DEPLOYMENT.md#isolated-deployment-gates) after the owner designates secure storage, separate key custody and retention, and approves image delivery. Do not migrate the demo or reuse its identities. Hosted recovery, pilot capacity, end-to-end authenticated checks, privacy and manual accessibility acceptance remain open. Keep BLK-002 and paid model execution on hold.

### Zero-cost infrastructure and product presentation

- [PR #33](https://github.com/sujayv26/Orchestrix/pull/33) merged at `b27f7c62a108de5a5685366c28c2d97db97a51f4`. Only documentation changed. No CI workflow path matched.
- `bc27b93` updated the README, retained Royal Orbit and refined six original diagrams. GitHub rendered 26 image elements. All decoded in local light and dark previews at 320, 375 and 920 pixels without horizontal overflow. Both linked CI runs reported success on `102a158`. No runtime code changed.
- [Single-service plan](DEPLOYMENT.md#single-service-consolidation) supersedes the proposed second service. Verified the Render project, ungrouped service, paused Blueprint, current Neon capacity and [archived image](RELEASE_REVIEW.md#container-and-host-recheck). [Google identity](SAAS_BETA.md#google-sign-in-feasibility) remains a design assessment. No move, source change, backup upload, registration, image publication or deployment occurred. New spending was zero.
- The owner verified January 2027 GitHub zero-spend controls and sufficient personal OneDrive capacity. No registry publication, backup upload or account setting change was authorized by these confirmations.
- Resume with workspace-specific Render usage, separate key custody, 30-day retention and deletion rules, private image distribution approval and a safe transition plan. Keep publication, deployment and registration on hold. The existing service and demo data remain protected. No user activity or productivity was inferred.

## 2. Status definitions

| Status | Meaning |
|---|---|
| NOT STARTED | Work has not begun |
| IN PROGRESS | Work is currently underway |
| PREPARED | Document exists and its substantive content has been checked |
| REVIEW REQUIRED | Work exists but needs validation or approval |
| COMPLETED | Requirements and acceptance criteria have been verified |
| BLOCKED | An unresolved issue prevents progress |
| DEFERRED | Work has been intentionally postponed |

Do not mark work completed based solely on file creation or code generation.

## 3. Documentation progress

| ID | Document | Preparation status |
|---|---|---|
| DOC-01 | PRODUCT_VISION.md | PREPARED |
| DOC-02 | PRD.md | PREPARED |
| DOC-03 | DEVELOPMENT_ROADMAP.md | PREPARED |
| DOC-04 | TECH_STACK.md | PREPARED |
| DOC-05 | ARCHITECTURE.md | PREPARED |
| DOC-06 | DATABASE_SCHEMA.md | PREPARED |
| DOC-07 | API_CONTRACT.md | PREPARED |
| DOC-08 | AI_WORKFLOW.md | PREPARED |
| DOC-09 | RAG_DESIGN.md | PREPARED |
| DOC-10 | UI_UX_DESIGN.md | PREPARED |
| DOC-11 | SECURITY.md | PREPARED |
| DOC-12 | TESTING_STRATEGY.md | PREPARED |
| DOC-13 | CODING_STANDARDS.md | PREPARED |
| DOC-14 | DEPLOYMENT.md | PREPARED |
| DOC-15 | GIT_WORKFLOW.md | PREPARED |
| DOC-16 | AGENTS.md | PREPARED |
| DOC-17 | README.md | PREPARED |
| DOC-18 | CONTRIBUTING.md | PREPARED |
| DOC-19 | CHANGELOG.md | PREPARED |
| DOC-20 | PROGRESS_TRACKER.md | PREPARED |

All 20 planned Markdown files contain substantive content. The project owner approved the corrected documentation baseline for Milestone 1.1.

Track content preparation separately from final owner approval.

## 4. Overall development progress

| Phase | Description | Status |
|---|---|---|
| Phase 0 | Pre-development planning | COMPLETED |
| Phase 1 | Backend and database foundation | COMPLETED |
| Phase 2 | Dependency engine and approval workflow | COMPLETED |
| Phase 3 | AI planning, retrieval and frontend | COMPLETED for the approved offline scope |
| Phase 4 | Integrations and reporting | COMPLETED for the approved offline scope |
| Phase 5 | Deployment and release | COMPLETED for the approved synthetic demo |

Documentation completion does not represent equivalent application implementation completion.

Calculate progress using completed tasks and verified milestone gates rather than arbitrary percentages.

## 5. Phase 0 — Documentation and planning

- [x] Confirm the project root directory exists.
- [x] Create initial 20-file Markdown structure.
- [x] Verify all 20 documentation files contain appropriate content.
- [x] Review cross-document consistency and record findings.
- [x] Identify technical and security contradictions.
- [x] Record approved authorization, project plan, proposal and CI design decisions.
- [x] Confirm repository identity, visibility, author identity and authorization before Milestone 1.1.
- [x] Verify documentation links and review Mermaid structure.
- [ ] Verify Mermaid rendering on the intended publication platform.
- [x] Obtain project owner approval.
- [x] Update development authorization in AGENTS.md.

Only retain checked items if confirmed by the existing workspace state.

Completion gate: Approved documentation baseline and explicit authorization to begin Phase 1.

## 6. Phase 1 — Backend foundation

### Milestone 1.1: Repository initialization

- [x] Verify existing Git repository state.
- [x] Confirm authorized GitHub repository and verify it advertised no refs before bootstrap.
- [x] Confirm Git author identity.
- [x] Establish repository configuration.
- [x] Configure .gitignore.
- [x] Establish meaningful initial documentation commits.
- [x] Push validated initial changes to the authorized branch.
- [x] Verify availability of main branch protection and rulesets. GitHub returned HTTP 403 for both on the current plan for this private repository. No protection settings were changed.

Milestone 1.1 is completed and owner-approved. Bootstrap commit `38360162daa642d9516819fcbef97386cc3bf6b7` was verified on `origin/main`.

### Milestone 1.2: Backend setup

- [x] Establish backend directory structure.
- [x] Configure the isolated CPython 3.11.16 environment.
- [x] Configure approved runtime and development dependencies with uv.lock.
- [x] Initialize FastAPI with a reserved /api/v1 business router.
- [x] Implement validated application settings and local OpenAPI.
- [x] Implement root health and application readiness probes.
- [x] Establish structured logging, per-request correlation and safe error handling.
- [x] Configure initial automated checks.

- [x] Add initial database-free backend CI. PostgreSQL and migration checks are reserved for Milestone 1.3.

The first backend increment passed 8 tests, Ruff lint and formatting, mypy and dependency compatibility checks. A live Uvicorn smoke check returned HTTP 200 from health, readiness, Swagger UI and the OpenAPI schema. Readiness checks completed application startup only.

The observability increment passed 12 tests and the same static and dependency checks. It verified correlated logs and safe 404, 405, 422, 500 and 503 responses. A second Uvicorn smoke run confirmed the response and structured logging behavior.

Milestone 1.2 is completed and owner-approved. The [PR #1 backend check](https://github.com/sujayv26/Orchestrix/actions/runs/50615678088) passed at `ce409ef468a8570913a61c333cdc6b9e29253410`. Verified merge commit `d23323ba870154675f89b7ff55123f9896d50242` on remote `main` and fast-forwarded local `main` to it. The merge preserves the three backend foundation commits.

### Milestone 1.3: Database foundation

- [x] Configure separate local PostgreSQL services for persistent development and disposable tests.
- [x] Configure SQLAlchemy sessions and the database readiness query.
- [x] Configure Alembic.
- [x] Implement approved foundational models.
- [x] Create initial migration `20261220_0001`.
- [x] Establish dedicated test database.
- [x] Implement reproducible seed fixtures.
- [x] Verify migrations and constraints.
- [x] Configure PostgreSQL migration and integration checks in Backend CI.

The connection increment brings up PostgreSQL 17.12 on distinct local development and test ports. The existing suite passed 17 tests. A Linux-container smoke run verified readiness with a working connection, HTTP 503 with invalid credentials, and independent liveness. Windows Application Control blocked the native Psycopg binary, so live database validation uses Linux with the same uv lockfile.

Revision `20261220_0001` reached head on the development database. The disposable PostgreSQL suite verified a fresh upgrade, index presence, scope and integrity constraints, downgrade, re-upgrade and metadata parity. The model and migration increment passed 45 tests with 98% application line coverage, plus Ruff lint and formatting and mypy.

The development seed ran twice and left 3 synthetic identities, 2 workspaces, 4 memberships, 1 project and 4 tasks, with 0 password hashes. The integration test verifies that a repeat preserves task edits. The full local suite passed 46 tests with 94% application line coverage. Uvicorn returned HTTP 200 from both operational probes against the development database.

Milestone 1.3 is complete and owner-approved. [PR #2 CI](https://github.com/sujayv26/Orchestrix/actions/runs/50642832887) passed 46 tests at 94% coverage. Verified merge commit `7acd9d9e655c0240137596c8b8e3494b6cc39488` on remote and local `main`. The merge preserved all four feature commits.

### Milestone 1.4: Authentication and authorization

- [x] Approve local email and password authentication with Argon2id and server-managed opaque cookie sessions.
- [x] Implement Argon2id credentials, opt-in local registration, opaque sessions, browser CSRF and login throttling.
- [x] Implement workspace memberships, scoped roles and a separate administrator grant.
- [x] Verify creator bootstrap, last-administrator protection and revocation with assignment cleanup.
- [x] Verify positive and negative authorization, workspace isolation and lock contention.

The authentication increment passed 52 tests against PostgreSQL, plus locked dependency compatibility, Ruff lint and formatting, and mypy. Session migration `20261220_0002` is covered by fresh and round-trip migration tests.

The full milestone suite passed 62 tests at 94% application line coverage. In concurrent PostgreSQL tests, one competing removal succeeded, the other returned 409, and a write queued behind actor revocation returned 404. Revision `20261220_0003` reached head on the development database with the existing seed data preserved. Disposable databases verified upgrade from the previous milestone, table-scoped downgrade and repeat upgrade. Live Uvicorn verified registration, login, workspace creation and logout against disposable data. Milestone 1.4 is complete and owner-approved. [PR #3 CI](https://github.com/sujayv26/Orchestrix/actions/runs/50645489152) passed. Verified merge commit `3c102e894b6775a9c27397d97fbd6982bc876555` on remote and local `main`. The merge preserved both feature commits.

### Milestone 1.5: Projects and tasks

- [x] Implement workspace-scoped project creation, reads, filtering, updates and archival.
- [x] Implement scoped task CRUD, assignment validation, completion timestamps and archive behavior.
- [x] Validate task status, priority, timestamps, ordering, estimates and immutable fields.
- [x] Validate current workspace membership and exact project and task scope.
- [x] Implement the project write boundary and optimistic version checks.

The project increment verified 65 backend tests against PostgreSQL. Its focused project and workspace rerun passed eight tests, including version checks, no-op writes, archival, cursor traversal, isolation and transactional audit rollback. Ruff and mypy passed.

- [x] Verify manual mutation version preconditions and shared write boundary.
- [x] Verify deterministic cursors, task filters, summaries and manager-only manual audit history.
- [x] Execute PostgreSQL API, rollback and concurrency integration tests.

The full suite passed 71 tests at 96% application line coverage. PostgreSQL lock-contention cases verified competing project edits, competing task edits, archive versus task edit, and assignment versus revocation. Live Uvicorn verified authentication, creation of a project at version 1 and a task at version 2, stale-write rejection, summary counts and audit. Ruff lint and formatting, mypy, locked dependency compatibility and Alembic metadata checks passed. Phase 1 ended at database revision `20261220_0003`.

The owner approved completion of Milestones 1.1, 1.2, 1.3, 1.4 and 1.5. The Phase 1 gate passed for application startup, fresh migration, authorized project and task management, and rejection of unauthenticated and cross-workspace operations. [PR #4 CI](https://github.com/sujayv26/Orchestrix/actions/runs/50647723718) independently passed 71 tests at 96% coverage, plus migration parity and static checks. The [PR #4 merge](https://github.com/sujayv26/Orchestrix/pull/4) preserved both feature commits. Merge commit `7d7f8f445d0bfad3b77d6262db1704c8eb1218ef` was verified on remote and local `main`. [Post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50710952974) passed.

## 7. Phase 2 — Dependency engine and approvals

### Milestone 2.1: Dependency management

- [x] Implement dependency persistence.
- [x] Implement dependency create, list and delete APIs and active graph retrieval.
- [x] Reject self-dependencies.
- [x] Reject duplicate dependencies.
- [x] Reject cross-project and unavailable task references.
- [x] Prevent direct and indirect cycles inside the project write boundary.
- [x] Verify archive retention, version preconditions, and atomic dependency audit history.
- [x] Seed the synthetic directed graph without replacing existing graph changes.

Revision `20261221_0004` adds the project-scoped directed edge table. The disposable PostgreSQL 17 suite passed 72 tests at 96% application line coverage. It verified fresh and previous-revision upgrades, preserved existing rows, downgrade and re-upgrade, schema parity, both lookup indexes, and rollback of invalid edge inserts. Ruff and mypy passed.

The schema commit `ebe7f16bfc0019f84fdbcd4e668dd34c44466488` was pushed to `feat/dependency-management` and passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50711700852).

The full Milestone 2.1 suite passed 87 tests at 96% application line coverage on disposable PostgreSQL 17, with the new dependency graph, repository, schemas and service at 100% line coverage. The concurrency tests cover duplicate, opposing and distinct dependency writes, task archival and queued membership revocation. A fresh-version opposing write is rejected as a cycle. Injected failures after flush roll back dependency changes, project versions and audit rows together.

Ruff lint and formatting, mypy, locked dependency compatibility and Alembic schema checks passed. A live Uvicorn smoke run verified health, database readiness, registration, authenticated project and task creation, dependency creation and matching graph version. No development or hosted database was used for migration rollback testing.

Milestone 2.1 is complete and owner-approved. [PR #5](https://github.com/sujayv26/Orchestrix/pull/5) passed [its mandatory CI checks](https://github.com/sujayv26/Orchestrix/actions/runs/50712991428) with 87 tests at 96% line coverage. Merge commit `7a3b49f0aee46bc56999f6375ca5abf24cff0798` preserved both feature commits and was verified on remote and local `main`. [Post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50713839958) passed.

### Milestone 2.2: Deterministic graph analysis

- [x] Implement breadth-first search.
- [x] Detect invalid graph input in the analysis engine.
- [x] Implement shortest dependency path reconstruction.
- [x] Implement deterministic topological sorting.
- [x] Verify independent-task and diamond dependency behavior.
- [x] Implement supported schedule impact calculations.
- [x] Expose read-only impact analysis on the authorized, versioned graph snapshot.
- [x] Verify PostgreSQL snapshot consistency, API behavior and benchmark results.

The graph and scheduling increment passed 13 focused tests, including a 5,000-task chain, shortest-path tie-breaking, disconnected nodes, cycles, comparable slack and missing inputs. Ruff lint and formatting and strict mypy passed. Commit `e4ac91495dafa123012b9d39668eea4f26a8a7ea` was pushed to `feat/dependency-analysis` and passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50714211518).

The full suite passed 109 tests at 97% application line coverage on disposable PostgreSQL 17. The graph, impact and scheduling modules had 100% line coverage. Ruff lint and formatting, strict mypy, locked dependency installation and compatibility, and Alembic metadata parity passed. A live Uvicorn smoke test verified database readiness, authenticated impact retrieval, path and risk data, and unchanged project version. Analysis uses the existing PostgreSQL schema.

Impact reads return the active graph's version and preserve official project state and audit history. A PostgreSQL concurrency test verified that a read paused during node loading returned its original version and complete paths after a concurrent task archive. A subsequent read saw the new version and the archived task's exclusion. The integration suite also covered permission, archive, graph limits and database failure responses.

The benchmark separately measured engine, snapshot and in-process API time for five synthetic graphs. The 2,000-node, 9,985-edge case returned a complete result at median 11.447 ms in the engine and 488.352 ms for the request. The long chain returned the documented path-size error. [Benchmark conditions and results](TESTING_STRATEGY.md#81-dependency-analysis-benchmark)

The owner approved Milestone 2.2. [PR #6](https://github.com/sujayv26/Orchestrix/pull/6) passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50715165487) with 109 tests at 97% line coverage. Merge commit `b8c728950aaf14eb8702ab662ada5e361ec0b4d2` preserved both feature commits and was verified on remote and local `main`. [Post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50715750007) passed.

### Milestone 2.3: Proposal system

- [x] Implement proposal, source version and receipt models.
- [x] Define versioned proposal payloads.
- [x] Implement draft correction, validation, stale detection and review submission.
- [x] Preserve reviewed payloads and support linked refresh and revision drafts.
- [x] Implement manual and deterministic fixture proposals, comparison and pinned evidence.
- [x] Verify project isolation, plan version stability and concurrency.

The persistence increment adds Alembic revision `20261221_0005`. All 25 PostgreSQL schema tests passed, including fresh upgrade, parity, predecessor and evidence scope constraints, downgrade and re-upgrade with prior dependency data preserved. Commit `84048125843e18c02f665614b9b5e7e777205c58` was pushed to `feat/proposal-system` and passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50716915719).

The full suite passed 135 tests at 97% application line coverage on disposable PostgreSQL. Ruff lint and formatting, strict mypy, Alembic parity, and locked package installation and compatibility passed. Queued draft-edit and submission requests preserved the reviewed payload. Official writes made older proposals stale, and duplicate in-flight creation produced only one synthetic source and proposal. Submission revalidated assignee eligibility even when membership revocation left the official project version unchanged.

The live Uvicorn demo created, validated and submitted a fixture using a pinned synthetic Authentication blocker note. The proposal entered review at base version 7. The diff showed the hypothetical blocked status and the Checkout and Quality Assurance paths. Official Authentication stayed `todo`, and project version 7 and both committed dependency edges were preserved. Manager decisions and official application belong to Milestone 2.4.

The owner approved Milestone 2.3. [PR #7](https://github.com/sujayv26/Orchestrix/pull/7) passed both Backend CI checks at `8107d250746d4836bbf4b48b6f87594512ef8503`, then merged as `c87b48ee57f08d0b3e61ec604444152135ca4192`. The merge preserved both original commits and was verified on remote and local `main`. [Pull request CI](https://github.com/sujayv26/Orchestrix/actions/runs/50718019098) · [Branch CI](https://github.com/sujayv26/Orchestrix/actions/runs/50717966330) · [Post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50719729766)

### Milestone 2.4: Approval system

- [x] Implement manager authorization and decision endpoints for approval, rejection and requests for changes.
- [x] Persist scoped terminal decisions and transactional audit events in revision `20261221_0006`.
- [x] Apply all five allowlisted operations atomically with temporary task resolution and one version increment.
- [x] Revalidate evidence, assignment eligibility and the combined graph under the official write locks.
- [x] Verify equivalent retries, stale conflicts and fresh linked reviews.
- [x] Verify concurrent review decisions, edits, permission changes and all seven rollback stages.

The approval service, proposal routes, scoped decision model and shared task/dependency writers implement the review boundary. Approval compares the expected and reviewed project versions, rechecks evidence and current membership, and commits the task and dependency changes, version, decision, proposal state and audit event together. Rejection and requests for changes preserve the official plan.

The locked Linux suite passed 162 tests at 97% application line coverage on disposable PostgreSQL 17.12. Ruff lint and format checks, strict mypy, and locked package compatibility passed. Alembic verified fresh upgrade, upgrade from `20261221_0005` with data preserved, downgrade and re-upgrade on a disposable database, and SQLAlchemy schema parity. PostgreSQL tests verified competing decisions, manual edits, permission and evidence changes, and combined graph revalidation. Injected failures during task creation, task update, dependency creation, version increment, decision insert, proposal update and audit insert all rolled back the complete application attempt.

A live Uvicorn run with synthetic data approved Authentication at version 7. Version 8 retained the two dependency edges, Checkout and Quality Assurance stayed `todo` with potential structural risk, and Marketing was unaffected. An authorized retry returned the same decision and applied audit UUIDs, including after a later manual edit. The live run verified rejection, requests for changes, a linked revision, and HTTP 409 for stale approval followed by a refresh.

Known limitations include synthetic fixture evidence, a conservative fresh-review requirement for material evidence changes and legacy reviews without snapshots, and a downgrade guard once decisions exist.

The owner approved Milestone 2.4. [PR #8](https://github.com/sujayv26/Orchestrix/pull/8) merged as `265bb0ec5bb0f3506c5151498e9d7100b647db24`, preserving `f66542fd867e94f0fe4cdf317e72b405388bed29`. Local and remote `main` were verified at the merge. [Pull request CI](https://github.com/sujayv26/Orchestrix/actions/runs/50760113687) · [Branch CI](https://github.com/sujayv26/Orchestrix/actions/runs/50759961214) · [Post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50761477494)

### Milestone 2.5: Review and audit

- [x] Implement manager-only audit history and filters.
- [x] Implement the authenticated Jinja2 project review interface.
- [x] Display official tasks, dependency paths and calculated downstream risk.
- [x] Display proposal differences, decisions and authorized pinned evidence.
- [x] Integrate approval, rejection, requests for changes, linked revisions and stale refresh.
- [x] Provision opt-in synthetic demo login credentials and reproducible evidence.
- [x] Verify the complete deterministic approval workflow in a live browser.

The presentation layer shares existing authorization and read services. Same-origin actions go through the existing REST workflows and project locks. The PostgreSQL schema remains at `20261221_0006`. On PostgreSQL 17.12, the full suite passed 168 tests with 97% application line coverage. Ruff lint and formatting, strict mypy, Alembic schema parity and locked package checks passed.

The live Uvicorn and Chromium walkthrough signed in as synthetic manager, contributor and viewer accounts. Authentication moved from `todo` to `blocked` on approval, while Checkout and Quality Assurance remained `todo` and Marketing stayed unaffected. The plan advanced from version 1 to 2. A retry returned the same applied audit event, and the manager found it through the audit filter. Rejection, requested changes, linked revision, stale refresh, viewer restrictions, workspace isolation and logout passed. Keyboard checks and five axe-core scans passed, including the 390-pixel review layout. [Desktop review](assets/review-desktop.png) · [Mobile review](assets/review-mobile.png)

The initial review interface uses a textual dependency view and a JSON editor for linked revisions. It uses synthetic evidence. The Phase 2 acceptance gate verified downstream paths and unaffected independent tasks, cycle rejection, manager-only application, identical retries, stale conflicts and correlated applied audit events.

The owner approved Milestone 2.5 and Phase 2. [PR #9](https://github.com/sujayv26/Orchestrix/pull/9) merged as `f4649e4e4c7e04d114c58243977c84f79d203ea8`, preserving `210f8a8c9d1319ccf94c0987351af7d2a84576b1`. Local and remote `main` were verified at the merge. [Pull request CI](https://github.com/sujayv26/Orchestrix/actions/runs/50765413728) · [Branch CI](https://github.com/sujayv26/Orchestrix/actions/runs/50765326998) · [Post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50768532191)

## 8. Phase 3 — AI, retrieval and frontend

### Milestone 3.1: LLM provider integration

[PR #10](https://github.com/sujayv26/Orchestrix/pull/10) merged as `afe1f9c`, preserving `fb181b6` and `ef07a26`. [Pull request CI](https://github.com/sujayv26/Orchestrix/actions/runs/50772096517) and [post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50773433608) passed. The OpenAI adapter was verified against mocked HTTP responses. Live verification remains pending.

- [x] Establish provider abstraction and deterministic mock.
- [x] Configure and validate the synthetic structured output schema.
- [x] Establish versioned prompt templates with separate untrusted inputs.
- [x] Implement controlled timeouts, retries, usage limits and safe telemetry.
- [x] Implement and verify the OpenAI adapter with mocked responses.

The first increment separates LLM settings from application startup, enforces call and token limits per provider session, and validates structured output before returning it. The mock provider uses synthetic token counters and has no network or project write capabilities. The Linux foundation checks passed 41 focused tests, Ruff lint and formatting, strict mypy, locked dependency compatibility and the offline provider smoke command. The first increment passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50770155541).

The OpenAI adapter is implemented using the locked official SDK. It uses strict Responses output, exact input preflight, safe error classifications and an explicit live gate. A live request remains pending separate owner approval of the provider, exact model and usage budget. The current synthetic smoke path has no AI planner, project mutation, or evidence retrieval capabilities.

The full locked Linux suite passed 211 tests at 96% application line coverage on disposable PostgreSQL 17.12. The tests include mocked OpenAI HTTP transport and a PostgreSQL case that rejects model-derived mutation fields and then verifies an authorized manual edit. Ruff lint and formatting, strict mypy, locked dependency checks, Alembic schema parity, and the synthetic mock smoke command passed. The schema head is `20261221_0006`. No live model requests were sent.

### Milestone 3.2: AI planner

- [x] Implement natural language project planning.
- [x] Implement blocker interpretation.
- [x] Implement task reference resolution.
- [x] Implement ambiguity clarification.
- [x] Validate AI-generated entities and dependencies.
- [x] Generate structured drafts with the saved original and permitted evidence references.
- [x] Preserve human approval boundaries.

The planner preserves the exact brief or report before calling the mock. It builds a bounded, authorized project snapshot, resolves task references, calculates downstream paths and rechecks authorization and plan version before saving a draft. Retries use the saved input and a durable receipt. The existing manager review workflow controls official application.

The locked Linux regression suite passed 240 tests with 95% application line coverage on disposable PostgreSQL 17.12. Ruff lint and formatting, strict mypy, dependency compatibility, JavaScript syntax, and the mock provider smoke command passed. Alembic reached the single head `20261221_0007` with no metadata drift. Tests verified existing data preservation, a reversible empty receipt table and downgrade refusal after a receipt exists.

The live Chromium walkthrough verified a mobile contributor preparing a draft, correcting an invalid edit and submitting it at plan version 7. The manager applied the proposal, advancing the version to 8 and recording one applied audit event. Brief edits stayed in the draft, and clarification reused its saved blocker report. Live Uvicorn liveness and readiness returned HTTP 200.

The offline fixture recognizes explicit task lists and common blocker wording. Owner-approved [PR #11](https://github.com/sujayv26/Orchestrix/pull/11) passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50816840182) at `d8637c8`. Merge commit `a9b4a6e17c15e606851f65b809cc66d43c7a1acc` preserved all three feature commits. Local `main` was fast-forwarded to the verified remote commit, and [post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50972632709) passed. [Offline planning demo](DEVELOPMENT.md#offline-planning-demo)

### Milestone 3.3: Evidence management

- [x] Implement document persistence.
- [x] Implement document versioning.
- [x] Implement authorized keyword retrieval.
- [x] Preserve document source references.
- [x] Verify cross-workspace retrieval isolation.

The note API supports paste-only project notes, immutable versions, duplicate request handling, manager archival and metadata-only audit events. PostgreSQL keyword search ranks current note versions and returns exact original-text offsets. The focused retrieval and migration suite passed 35 tests, including fresh and previous-revision upgrades, data preservation and downgrade of the two indexes. Strict mypy passed for this increment.

The offline planner now supplies bounded evidence to the mock, resolves citations from authorized results and rechecks their lifecycle when saving a draft. The focused planning and approval suite passed 57 tests, including stale and archived sources, forged references, prompt injection in source text, and a source update during generation.

The existing browser interface now supports adding, searching, inspecting, updating and archiving notes. In Chrome a contributor ingested and retrieved a note with exact offsets, submitted a mock draft citing version 1, and saved version 2. A manager's approval attempt left the official plan at version 1, marked the review stale and enabled a linked draft pinned to version 2. The complete local PostgreSQL suite passed 252 tests with 95% application line coverage. Ruff, strict mypy, locked dependencies, Alembic parity, JavaScript syntax and live liveness/readiness checks passed. [Keyword evidence demo](DEVELOPMENT.md#keyword-evidence-demo)

Owner-approved [PR #12](https://github.com/sujayv26/Orchestrix/pull/12) passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50976777818) at `9768769`. Merge commit `5a20075edc9031f6aa9c122de7edb216ce7c9807` preserved all four feature commits. Local `main` fast-forwarded to the verified merge and [post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/50979611031) passed. Milestone 3.3 is complete.

### Milestone 3.4: Optional semantic and hybrid retrieval

- [x] Select approved embedding model.
- [x] Implement document chunking.
- [x] Configure pgvector.
- [x] Generate embeddings.
- [x] Implement semantic retrieval.
- [x] Establish the keyword comparison baseline.
- [x] Evaluate hybrid retrieval and retain it as an opt-in mode.

Permission-filtered keyword retrieval remains the default for the API, evidence browser and mock planner. The owner approved CPU-only BGE embeddings, the optional runtime and disposable PostgreSQL 17 with pgvector. The pinned local model returned a 384-dimensional vector in the Linux smoke check. Semantic search and hybrid rank fusion are opt-in. The separate vector migration preserves core evidence and proposal citations on downgrade. [Milestone 3.4 technical decision](RAG_DESIGN.md#28-milestone-34-technical-decision)

The reproducible PostgreSQL benchmark covers 12 synthetic notes and 16 labelled queries. Keyword, semantic and hybrid Recall@5 were 0.7500, 0.8333 and 0.9167 overall and 0.25, 0.50 and 0.75 on paraphrases. All modes found all four exact queries at rank one and returned zero unauthorized results in the scoped tests. Semantic had the highest mean reciprocal rank at five. The comparison used a small synthetic English corpus and serial in-process requests. [Full method, results and limitations](RAG_DESIGN.md#reproducible-comparison)

The pgvector and pinned real-model regression run passed 263 tests with 95% application line coverage. The standard locked install passed 259 tests with 93% line coverage and skipped the four optional profile cases. Ruff lint and formatting, strict mypy, locked dependency checks, JavaScript syntax, and both Alembic tracks passed. Live Chrome verified indexing version 1, retrieving a paraphrased query in semantic and hybrid modes, highlighting the original range, and creating a mock draft at plan version 1. [Browser demo](DEVELOPMENT.md#optional-semantic-and-hybrid-evidence-demo)

Owner-approved [PR #13](https://github.com/sujayv26/Orchestrix/pull/13) passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/51041166234) at `371c6a4`. Merge commit `d9c9d32ec928d3117e7c5ae17e56b0587c0bcfb8` preserves all six feature commits. Local `main` fast-forwarded to the verified merge and [post-merge Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/51048961474) passed. Milestone 3.4 is complete.

### Milestone 3.5: AI evaluation

- [x] Create synthetic project notes.
- [x] Create labelled evaluation questions.
- [x] Preserve a ten-query held-out evaluation slice.
- [x] Measure structured output validity with the deterministic mock.
- [x] Measure labelled grounding and citation validity.
- [x] Measure retrieval performance in the core and optional local profiles.
- [x] Test untrusted instructions and independent authorization controls.
- [x] Test provider failure handling and the manual fallback.
- [x] Measure two scripted manual and assisted workflow pairs.
- [ ] Run a separately approved live-provider quality and usage experiment.

The planning evaluation matched all labels in 8/11 cases and returned 11/11 schema-valid mock responses. Eight security cases and ten guardrail cases passed in each profile. The retrieval-v2 comparison measured Recall@5 of 0.7750, 0.8500 and 0.9000 for keyword, semantic and hybrid, respectively. All three modes returned zero unauthorized citations, with current-version and offset validation passing for every returned citation. [Methods, results and limitations](TESTING_STRATEGY.md#milestone-35-offline-evaluation)

The standard PostgreSQL regression suite passed 279 tests with 93% application line coverage and five optional-profile skips. The full pgvector and real local model suite passed 284 tests with 95% coverage. Ruff lint and formatting, strict mypy, locked installs and dependency compatibility, and core and optional Alembic parity passed. Backend CI runs the deterministic evaluation on the standard PostgreSQL service.

Owner-approved [PR #14](https://github.com/sujayv26/Orchestrix/pull/14) passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/51053937505) at `cef0fdf`. Merge commit `8b9119c9b48e52a638dbe2ad942c686e1acebb78` preserves all four feature commits. Local `main` fast-forwarded to the verified merge. [Post-merge Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/51062372237) passed with 279 regression tests, five optional-profile skips, 93% application line coverage and 32 deterministic evaluation tests. The approved offline scope of Milestone 3.5 is complete.

### Milestone 3.6: Frontend application

The owner approved Concept B — Intelligence Workspace in Milestone 3.6-A and authorized the design system and application shell in Milestone 3.6-B. Use the [approved Figma file](https://www.figma.com/design/nmz9ZsCI0MCvRQhySFsg10) and [frontend design system](FRONTEND_DESIGN_SYSTEM.md). Concept A contributes operational clarity; Concept C informs later dependency visualization.

- [x] Initialize approved React frontend.
- [x] Implement application shell.
- [x] Implement authentication interface.
- [x] Implement workspace selection.
- [x] Implement project dashboard.
- [x] Implement task management screens.
- [x] Implement dependency visualization.
- [x] Implement project planner.
- [x] Implement blocker reporting.
- [x] Expose saved-input retry and authorized manual fallback.
- [x] Implement proposal review.
- [x] Implement evidence browser.
- [x] Implement audit history.
- [x] Add frontend CI.
- [x] Verify responsive layouts and representative accessibility criteria.
- [x] Execute applicable frontend and end-to-end tests.

#### Planned implementation sequence

1. Set up the approved React, TypeScript, Vite and Tailwind frontend with React Router, TanStack Query and a same-origin API proxy. Keep the existing `/app` review interface available during development.
2. Connect session and CSRF handling, workspace selection, and administrator controls. Separate workspace role from the administrator grant and clear scoped client caches on logout or workspace changes.
3. Connect the committed project dashboard, filtered task management and versioned writes. Use the project-scoped eligible-assignee lookup for task writers and retain administrator authorization on membership lists.
4. Visualize the server graph and impact results with React Flow and an accessible textual alternative. Keep potential risk distinct from official task status.
5. Connect versioned evidence, project briefs, blocker clarification, saved-input retry and manual draft creation. Preserve exact source versions and original text offsets.
6. Build proposal review and manager audit. Require explicit confirmation and the reviewed project version for approval. Handle stale proposals and unavailable evidence through the existing review lifecycle.
7. Verify the primary workflow, permissions, concurrent edits and failure recovery with frontend CI and Playwright on disposable PostgreSQL. Validate keyboard use, focus, mobile layouts and applicable WCAG 2.2 AA requirements.

Milestone 3.6-B delivers the approved paper/graphite design tokens, keyboard-accessible shell and real session-aware workspace and project navigation. Authentication and workflow handoffs use `/app`; project mutation, planning and the graph remain later work. The documented aggregate `/risk` route remains planned.

Frontend lint, formatting, TypeScript checks, 11 tests and the production build passed. npm audit reported zero vulnerabilities for the committed lockfile. The clean backend regression run against disposable PostgreSQL passed 279 tests with five optional semantic skips. The initial regression run inherited the browser demo's auth flags and failed one production-policy test; removing those settings from the test process resolved it without backend changes.

Playwright verified a real session and authorized workspace/project navigation, the existing proposal route, loss of scoped content after logout, both self-hosted fonts, the two themes, keyboard focus return, and reduced-motion behavior. Desktop (1440 × 900), tablet (834 × 1194), and mobile (390 × 844) screenshots are local QA artifacts. A 320 px mobile check also found no horizontal overflow.

The owner approved 3.6-B and authorized 3.6-C. C1 adds native sign-in and logout, session restoration and expiration recovery, workspace creation, settings, membership administration and administrator grants. FastAPI still controls cookie sessions, CSRF and permissions. The browser removes confidential query state on logout, session loss and workspace changes. The existing `/app` is available from the workspace navigation. [Frontend implementation plan](FRONTEND_IMPLEMENTATION_PLAN.md) · [UI acceptance criteria](UI_UX_DESIGN.md#32-uiux-acceptance-criteria) · [End-to-end cases](TESTING_STRATEGY.md#18-end-to-end-testing)

C1 verification covered 12 frontend tests, production build, lint, formatting and TypeScript checks. Four Chromium journeys passed, including one against FastAPI and disposable PostgreSQL for native login, workspace creation and settings, final-administrator protection, expiration recovery and logout.

C2 adds a project-scoped eligible-assignee API using the existing task-write permission and assignment criteria. Only active manager and contributor IDs and display names are returned. The backend regression suite passed 280 tests with 5 optional semantic skips and 93% application line coverage on disposable PostgreSQL. Ruff lint and formatting and mypy passed.

C2 completes the native dashboard and tasks. The dashboard shows committed task counts, recently added tasks, a limited pending proposal preview where authorized, and manager-only recent activity. Task workflows use server filters and cursor pagination, provide an accessible inspection drawer, and support versioned create, edit, status, assignment and archival actions. Conflicts retain the draft, show the latest values and require a deliberate retry.

Frontend lint, formatting, TypeScript, 16 Vitest tests and the production build passed. Six Playwright journeys passed, including live FastAPI and PostgreSQL checks for workspace administration, manager/contributor/viewer permissions, task reads and writes, assignee isolation and cross-user version-conflict recovery. The browser suite also covered validation and network failures, both themes, keyboard focus and reduced motion. Captures at 1440, 834 and 390 px were inspected against the saved approved design renders, with a separate 320 px overflow check. [Visual QA](VISUAL_QA_CHECKLIST.md#milestone-36-c-observed-checks)

The owner approved 3.6-C and authorized D1–D3 in sequence. D1 adds React Flow, versioned dependency editing, keyboard-accessible lists, archived snapshots and large-graph recovery. Two Chromium scenarios covered the live three-task path, independent task, circular rejection, viewer restrictions, version conflicts, archive behavior and oversized graph fallback. Frontend lint, formatting, TypeScript, 19 tests and the production build passed.

D2 adds the project evidence library, keyword search, exact Unicode original-text highlights, immutable history, and manager archival. The new authorized evidence capabilities read controls visibility of optional semantic and hybrid retrieval and indexing. The live Chromium journey passed against disposable PostgreSQL. The focused backend run passed 5 tests with 2 optional skips, and the separate disposable pgvector run passed all 4 focused semantic tests using deterministic embeddings. Frontend checks, build and 20 unit and component tests passed.

D3 adds the native Planning Studio for saved briefs and blocker reports, task clarification, version-pinned evidence, structured previews, deterministic validation, retry, manual draft recovery and the existing proposal review handoff. Planning requests accept a supported retrieval mode and results identify the mode used. Keyword and the offline mock remain the defaults. Chromium verified that planning and validation preserve the official project version and tasks.

Final 3.6-D verification passed frontend lint, formatting, TypeScript, 22 Vitest tests, 11 Chromium journeys and the production build. The clean PostgreSQL and pgvector regression run used the pinned local BGE model and passed 285 tests with 95% application line coverage. Ruff lint, Ruff formatting and mypy passed. The core and semantic deterministic evaluations each passed all 32 cases with zero security failures. The mock matched 8 of 11 planning labels in each evaluation. [Visual QA](VISUAL_QA_CHECKLIST.md#milestone-36-d3-observed-checks)

The owner approved 3.6-D and authorized E1–E2 in sequence. E1 routes planning and dashboard links to the native React review queue and comparison. The project-scoped review API reuses the Jinja snapshot service with the same decision and evidence visibility. Structured forms support proposal creation, pre-review correction, validation, submission and linked successors. The E1 live Chromium journey passed and checked contributor and viewer access, frozen before-and-after values, exact dependency paths, the pinned original drawer, keyboard focus and paper and graphite captures at 1440, 834 and 390 px. All 11 backend proposal integration tests passed.

E2 adds explicit manager confirmation, approve-and-apply receipt recovery, rejection, requests for changes and a manager-only audit ledger. The contributor-to-manager journey verified that submission preserved the official plan. After an interrupted approval response, the same decision returned the original receipt, the plan advanced exactly one version, and the ledger contained one applied event. Browser coverage also exercised linked revisions, stale refresh, changed and unavailable evidence, revoked roles, denied viewer and cross-workspace reads, date and actor filters and network recovery.

Final 3.6-E checks passed frontend lint, formatting, TypeScript, 30 Vitest tests, 15 Chromium journeys and the production build. The disposable PostgreSQL and pgvector suite passed 286 tests at 95% application line coverage using the pinned local BGE model. Ruff and mypy passed. Core and semantic evaluations each passed 32 cases with zero security failures. E1 commit `4f0b94d` passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/51976387293). [Visual QA](VISUAL_QA_CHECKLIST.md#milestone-36-e2-observed-checks)

The owner approved 3.6-E and authorized 3.6-F. The refinement adds route-level splitting, a reserved graph canvas during loading, selected-path motion, named activity filters, and clearer loaded-page proposal search. Accessibility fixes align link labels with visible text, improve graph attribution contrast and restore default Tab navigation to the WebKit skip link. [Acceptance matrix and measured performance](PHASE_3_ACCEPTANCE.md)

Frontend lint, format, types, production build and 30 Vitest tests passed. The 48 browser cases passed across the full run and targeted reruns in Chromium, Firefox and WebKit. The final two-theme, six-width visual sweep passed across all three engines. Chromium recorded zero automatic violations in 24 axe scans. The browser approval journey verified one version increment and one applied audit event after retry. [Gallery and manual accessibility checks](VISUAL_QA_CHECKLIST.md#milestone-36-f-verification-and-gallery)

Standard PostgreSQL regression passed 281 tests with five optional skips at 93% application line coverage. The separate pgvector/BGE profile passed all 286 tests at 95% coverage. Both deterministic AI evaluations passed 32 cases with zero security failures. Mock output matched 8 of 11 planning labels in each profile. Frontend CI covers the production browser matrix on disposable FastAPI and PostgreSQL, and Backend CI continues to cover the core suite and deterministic evaluation.

Milestone 3.6 and the approved offline Phase 3 scope are complete. The owner approved [PR #15](https://github.com/sujayv26/Orchestrix/pull/15) at `84ec611` after verification of the scope and mandatory CI. GitHub merged it as `ca397c7` with all 15 submitted commits preserved. Local `main` fast-forwarded to the same commit.

Both post-merge workflows passed on `ca397c7`. Frontend CI passed 30 Vitest tests and 48 Playwright tests. Backend CI passed 281 tests with five optional skips at 93% line coverage, plus 32 deterministic evaluation cases with zero security failures. The accepted configuration uses the offline mock and permission-filtered keyword retrieval. The approved offline gate includes validated planning, deterministic impact, scoped evidence and transactional human approval. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52047458550) · [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52047458520)

### 3.7.3 — Final frontend refinement

- A · Standardized Orchestrix branding, tokens, account and project navigation, role-aware filters, task validation and graph relationships. Fit now prioritizes a selected task, with a 0.88 floor. Both 12- and 36-task chains measured at least 14.08 CSS px, 16 after selected Fit in Chromium at 1440, 834 and 390 px.
- Verified clean baseline c52e442 and main ca397c7, including [feature CI](https://github.com/sujayv26/Orchestrix/actions/runs/52261958756). Lint, native-EOL Prettier, types, build and 33 Vitest tests passed. Chromium visual/axe matrix passed. Seven targeted browser tests passed on rerun after distinguishing duplicate dashboard links. Linux Ruff, formatting, mypy and migration checks passed. Pytest reported 281 passed, 5 skipped, 93% coverage. Core offline evaluation passed 32 cases, with 8/11 planning labels matching and no security failures.

- B · A pushed at d812f35 and passed [Linux CI](https://github.com/sujayv26/Orchestrix/actions/runs/52311459150). Task and graph blocker links preserve the task in Planning, including scoped resolution beyond page one. Saved-input retry, editable drafts, proposal progress, changed text and exact pins lead into manager decisions. The confirmed approval receipt links to tasks, refreshed dependencies and the matching audit event.
- B validation · Lint, native-EOL format, typecheck, build and 34 Vitest cases passed. Seven Chromium checks passed including the interrupted-response replay, one version change, one applied event, refreshed graph status, stale evidence, revocation, rejection and revision, plus the visual and axe matrix. The synthetic recovery fixture is separate from the live PostgreSQL journeys.
- B passed [Linux CI at 995ad87](https://github.com/sujayv26/Orchestrix/actions/runs/52312513444).

- C · Preserved all eight commits after `c52e442` and pushed the six local commits through `3c9e507` by fast-forward. The existing synchronous router change and proposal URL assertions passed six consecutive Firefox runs. No further application changes were needed.
- C validation · ESLint, native-EOL formatting, TypeScript, 34 Vitest cases, production build and all 36 local Chromium and Firefox cases passed. The two-theme, six-width layout checks passed. All 24 Chromium axe scans reported zero violations. Windows Code Integrity blocked local WebKit. [Linux Frontend CI at 3c9e507](https://github.com/sujayv26/Orchestrix/actions/runs/52367941557) passed all 54 cases across Chromium, Firefox and WebKit.
- C evidence · Reviewed all 81 existing gallery captures. The seven-sample measurement repeated the 400-task workload. Median graph readiness was 969 ms and selection to highlight was 396 ms. See the [report](PHASE_3_7_ACCEPTANCE.md) for comparisons, accessibility review, prior unchanged backend evidence and the local demo.

**Phase 3.7 complete.** The owner approved the implementation and visual experience in [PR #16](https://github.com/sujayv26/Orchestrix/pull/16) at `fdc1536`. GitHub merged it into `main` as [`b5bd1e1`](https://github.com/sujayv26/Orchestrix/commit/b5bd1e1f0df46661c8c6cbdcb353745fe10fd9aa). The merge preserved all 13 submitted commits and matched the approved tree. Local `main` fast-forwarded to the verified merge.

[PR CI](https://github.com/sujayv26/Orchestrix/actions/runs/52369483802) and [post-merge CI](https://github.com/sujayv26/Orchestrix/actions/runs/52435307725) each passed 34 Vitest tests and 54 Playwright tests, 18 per browser in Chromium, Firefox and WebKit. Backend CI did not trigger because the changes did not touch the backend, Compose or its workflow. The earlier backend results remain separate evidence.

### 3.7.2 — Frontend experience

Baseline verified at local and remote main `ca397c7`. The owner approved the local 3.7.1 prototype, brand motion kit, experience guide and supplemental diagram. Figma Starter denied fresh reads. Use the approved local review captures for comparison.

- A — The React shell uses the supplied Royal Orbit mark, reduced-motion reveal, static sidebar, compact emblem and favicon. The overview shows official status distribution, a task search, up to three recent blockers with separate server impact counts, links to Dependencies, the authorized proposal queue and manager activity. No schedule inference or combined downstream total. Frontend lint, format (native line endings), types, production build and 30 unit tests passed. Browser verification uses a dedicated FastAPI instance and disposable PostgreSQL.
- A delivery — `5850174` and `42d34dc` pushed and remote head verified. Six local Chromium checks passed. [Hosted A](https://github.com/sujayv26/Orchestrix/actions/runs/52225767149) exposed an ambiguous Workspaces heading after viewer login in three engines. The B test now selects the page h1 and retains the restricted proposal and audit assertions.
- B — React Flow separates connected components, independent tasks and ranked branches. Curved paths use ordered endpoints. Automatic sizing has a 0.88 floor, with explicit overview fit, minimap, reset and temporary drag. Search, filters and synchronized task list retain the stored relationship editor and large-project fallback. The ten focused Chromium and Firefox cases passed, followed by four Chromium checks including drag and the visual accessibility matrix. Live 12- and 36-stage fixtures measured 14.08 CSS px at 1440, 834 and 390 widths. Backend regression passed 281 tests with five optional skips at 93% coverage after separating browser-only auth settings. Offline evaluation passed 32 cases with no security failures.
- B delivery — Pushed and verified `baa540f`. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52260424229) passed on Linux including WebKit.
- C — The dependency inspector joins scoped task details, assignment when permitted, dates, estimates, direct prerequisites and authoritative potential impact. It leads to the existing editor and planning controls, versioned evidence search results and manager-only recent activity. Escape restores focus. The mobile list opens the inspector first. The client rejects inconsistent counts and duplicate descendants. No server contracts changed.
- Verification — Frontend lint, format with native line endings, typecheck, production build and 33 Vitest tests passed. All 36 local Chromium and Firefox journeys passed with live checks on disposable PostgreSQL and FastAPI plus the existing intercepted failure fixtures. The Chromium axe checks used WCAG A and AA tags at 390 and 1440 px. Layout checks cover six widths in both themes. The 3.7.1 Windows WebKit Code Integrity restriction remains in force. Use Linux CI. Backend Ruff, formatting and mypy passed.
- Acceptance — The owner accepted 3.7.2 at [`c52e442`](https://github.com/sujayv26/Orchestrix/actions/runs/52261958756) before 3.7.3 began.

## 9. Phase 4 — Integrations and reporting

### Milestone 4.1: GitHub integration and read-only issue import

**COMPLETED for the approved offline scope.** The owner accepted the implementation and offline results. [PR #18](https://github.com/sujayv26/Orchestrix/pull/18) merged into `main` at `7e1486d`, preserving `ae1edc4`, `9c38529`, `250d37c` and `a46b1d0`.

Checkpoint A — Added explicit project and user grants, a local-only credential, bounded GitHub GET requests and deterministic HTTPX transport tests. Reclassified the locked HTTPX package for runtime use. Linux Ruff, formatting, targeted mypy and 19 provider tests passed. No live issue access.

Checkpoint B — A pushed as `ae1edc4`. Added migration `20261229_0009`, scoped status, verification, connection, import and snapshot APIs, and manager audit events. Linux Ruff, formatting, mypy, Alembic check, 29 schema tests and 22 GitHub tests passed. Browser audit decoding accepts the three new action names.

- [x] Configure approved read-only GitHub integration.
- [x] Implement authorized issue imports.
- [x] Prevent duplicate imported records.
- [x] Verify integration failure handling.

Checkpoint C — B pushed as `9c38529` and C as `250d37c`. Added the GitHub project view, source validation, issue drawer, manual import recovery and an explicitly labeled synthetic test server. Added a shared per-provider cooldown after rate limiting. Ruff, formatting, mypy and 23 targeted GitHub tests passed. ESLint, native-EOL Prettier, TypeScript, 40 Vitest cases, the production build and 38 Chromium and Firefox cases passed. Chromium separately exercised the full API and PostgreSQL with GitHub HTTP mocked. Four issues were imported and a second request skipped all four.

Local backend regression before the final cooldown test passed 303 cases with five optional skips and 93% coverage. The first run inherited local-cookie settings from the browser service. Removing those overrides from the test process resolved the configuration failure. The offline evaluation passed 32 cases with 8/11 mock label matches and zero security failures. See [branch CI](https://github.com/sujayv26/Orchestrix/actions?query=branch%3Afeat%2Fgithub-integration) for the exact submitted revisions and Linux WebKit results.

Both [backend](https://github.com/sujayv26/Orchestrix/actions/runs/52441273725) and [frontend](https://github.com/sujayv26/Orchestrix/actions/runs/52441273726) checks passed on PR head `a46b1d0`. On merged `main` at `7e1486d`, [backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52482619400) recorded 304 passes, five skips and 93% coverage. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52482619521) passed 40 Vitest tests and 57 Playwright tests, 19 each in Chromium, Firefox and WebKit. The [disposable demo](GITHUB_IMPORT.md#local-demo-with-no-github-account) uses synthetic issues.

**DEFERRED — live GitHub release gate (BLK-002).** GitHub returned HTTP 404 for repository metadata from both the backend container and Windows. The cause remains unresolved. No live connection, import, issue snapshot or integration audit event was created. No GitHub writes were attempted by the integration.

- [ ] Before release, obtain separate authorization and verify read-only access to the selected private repository, project binding, real issue titles, states and source links, duplicate prevention, access isolation, audit history, unchanged official plan and zero GitHub writes. Record redacted evidence before closing BLK-002.

### Milestone 4.2: Synchronization and permission-aware retrieval

**COMPLETED for the approved offline scope.** The owner accepted the implementation and offline results. [PR #20](https://github.com/sujayv26/Orchestrix/pull/20) merged into `main` at `57a1a3d`, preserving `bf93419`, `9aa62e4`, `3d648ed` and `7b02457`.

Checkpoint A implements manual incremental sync, versioned snapshots, project receipts, cursor recovery and manager audit. Migration `20261229_0010` backfills the 4.1 import history. Ruff, formatting, strict mypy, Alembic parity and 56 provider, PostgreSQL integration and schema tests passed. The synthetic #42 journey checks updates, closure, reopening, older responses and unchanged plan. BLK-002 remains open.

Checkpoint A pushed as `bf93419`. Checkpoint B adds request-scoped GitHub authorization, mixed keyword retrieval, exact historical citations and approval-time checks. Revocation hides source data and blocks approval and replay. Changed required content leads to a linked refresh. The existing mock planner and deterministic graph produced an editable blocker proposal without changing the official plan.

- [x] Reconcile source changes and access revocation.
- [x] Restrict retrieval to authorized project sources.

Linux checks passed with Ruff, formatting, strict mypy, Alembic parity and 313 tests passed, five optional skips and 93% coverage on disposable PostgreSQL. The locked dependency resolution check passed. Offline evaluation passed 32 cases with 8/11 mock label matches and zero security failures. The runner emitted a pytest assertion-rewrite warning for an already imported AnyIO module.

Checkpoint B pushed as `9aa62e4`. Both backend and frontend CI passed for A and B. Checkpoint C extends the GitHub workspace, evidence search, planning and proposal review. The synthetic walkthrough caught a saved-draft filter that discarded GitHub citations. The corrected client retains the exact version and offsets. A regression test covers reopening the draft.

- [x] Frontend lint, formatting (automatic line endings locally), type checking, production build and 43 Vitest tests passed.
- [x] Focused Playwright checks passed in Chromium and Firefox. A Chromium walkthrough against FastAPI, disposable PostgreSQL and mocked GitHub passed through issue history, evidence, blocker analysis, proposal source inspection and disconnect. Captures include both themes at desktop, tablet and mobile widths with automated accessibility checks.
- [x] Checkpoint C pushed as `3d648ed`. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52531099867) passed 43 unit tests and 57 Playwright cases (19 each in Chromium, Firefox and WebKit), including the GitHub workflow in all three. [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52531099837) passed 313 tests with five skips, 93% coverage and zero security failures in deterministic evaluation.
- [x] Updated the API, schema, security, retrieval, planning and UI contracts. The [offline demonstration](GITHUB_IMPORT.md#local-demo-with-no-github-account) and [seven synthetic screenshots](GITHUB_IMPORT.md#review-captures) cover the issue-to-proposal workflow.
- [x] Owner acceptance of the implemented, offline-verified scope. Both [backend](https://github.com/sujayv26/Orchestrix/actions/runs/52533043355) and [frontend](https://github.com/sujayv26/Orchestrix/actions/runs/52533043424) checks passed on approved head `7b02457`.
- [x] Post-merge verification at `57a1a3d`. [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52535237232) passed 313 tests with five skips and 93% coverage. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52535237212) passed 43 Vitest tests and 57 Playwright cases across Chromium, Firefox and WebKit.
- [ ] Verify live import and synchronization before release under BLK-002. No credential retry was performed for 4.2.

### Milestone 4.3: Evidence-grounded reporting and project Q&A

**COMPLETED for the approved offline scope.** The owner approved `bd8b1453c683cdc6edc69ed4e4d4162a2612ff3b`. [PR #22](https://github.com/sujayv26/Orchestrix/pull/22) merged as `162f817be73d3214f7332c7776fa90226272aebd`, preserving `0d84f28`, `d72c4b1`, `8dbb659`, `b86d0ae` and `bd8b145`. The merge tree matches the approved head. Local `main` fast-forwarded from `7212633`.

Checkpoint A adds a repeatable-read report using the existing graph, scoped evidence, issue freshness, role-filtered review counts and seven-day manager activity. Shared downstream tasks count once. No migration. Linux Ruff, formatting, strict mypy, Alembic upgrade and parity and nine focused PostgreSQL and graph tests passed.

- [x] Implement project summaries.
- [x] Implement evidence-backed reports.
- [x] Verify reporting permissions.
- [x] Evaluate report grounding.
- [x] Verify cited project answers and missing evidence handling.

Checkpoint A pushed as `0d84f28`. Checkpoint B uses a typed offline mock to interpret a bounded question. The backend resolves exact active task names, computes graph facts and checks version identity, provenance and exact source ranges. A test caught a greedy task match in “Why is Checkout potentially affected?” and passed after correction. Ruff and strict mypy passed. The 16 intelligence and GitHub tests passed, then all five intelligence tests passed again after separating shared snapshot loading. Cases include fabricated quotes, revocation, CSRF, provider failures and the unchanged four-task acceptance plan.

Checkpoint B pushed as `d72c4b1`. Checkpoint C adds the Intelligence route, weekly report, question form, task and graph links and an accessible version drawer. Local ESLint, Prettier, TypeScript, 45 Vitest tests and the production build passed. The build retained the existing React compiler directive warning. The focused journey passed on Chromium and Firefox. Chromium also passed the synthetic GitHub scenario through the real API, with automated accessibility checks and captures at 1440, 820 and 390 pixels in both themes. No live credentials were used.

Checkpoint C pushed as `8dbb659`. Checkpoint D extends the core evaluation with six labelled question cases, a branching graph and an edit committed between version and graph reads. All 40 core cases passed. Question intent, factual checks and grounding each passed 6/6 on synthetic inputs. Two questions required no citations. Existing planning labels matched 8/11, with zero recorded security failures. No release threshold is inferred.

Linux Ruff, format, strict mypy (151 files), Alembic upgrade and parity passed. The disposable PostgreSQL suite passed 326 tests with five optional skips and 93% coverage. The lockfile check passed offline. The evaluation emitted the existing AnyIO assertion-rewrite warning. BLK-002 remains open.

Checkpoint D pushed as `b86d0ae`. The [review guide and screenshots](PROJECT_INTELLIGENCE.md) describe the synthetic GitHub journey. The report and Q&A APIs are read-only, with no schema or dependency changes.

### Phase 4 closure

The owner accepted Milestones 4.1–4.3 for the implemented, offline-verified scope. Tests with synthetic issues and disposable PostgreSQL covered repeatable read-only import, manual synchronization, permission changes, pinned evidence and approval checks. Reports and answers use authorized project data and deterministic dependency paths. They leave the official plan unchanged.

Both [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52667290873) and [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52667290889) passed on the approved PR head `bd8b145`.

Post-merge verification on `main` at `162f817` passed both workflows.

- [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52670161422) passed 326 tests with five optional skips and 93% coverage. All 40 core evaluation cases passed with zero recorded security failures. Mock planning matched 8/11 labels. The six project questions passed all intent, fact and grounding checks.
- [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52670161448) passed lint, formatting, type checks, 45 Vitest tests, the production build and 60 Playwright tests. Chromium, Firefox and WebKit each passed the Intelligence journey.

**Open release gates**

- [ ] Resolve BLK-002 with separately authorized live GitHub verification. No credentials were retried during closure.
- [ ] Obtain approval for live LLM evaluation and measure quality and cost. The synthetic scores describe the offline mock only.
- [ ] Complete manual accessibility validation, including assistive technology and physical touch devices. See the [visual QA checklist](VISUAL_QA_CHECKLIST.md).
- [ ] Establish production readiness and obtain separate deployment approval. No deployment or release was made.

### Milestone 4.4 — Agentic orchestration

- A — Verified clean local and remote main at `d3fca50` (PR #23), private origin and merged PR #22. Created `feat/agentic-orchestration`. [Targeted review and design](AGENT_ORCHESTRATION.md) cover scope, risks and acceptance. Documentation checks only.
- A pushed as `22f5828`. B — Pinned LangGraph 1.3.6. The typed graph runs the existing planning, blocker, question and report endpoints, measures authorized tools, and uses owner-bound planning attempts with version checks and a retry cap. Added held-out PostgreSQL cases and conservative mock interpretation. No schema migration.
- B validation — Locked sync and package consistency, Alembic upgrade and parity, Ruff, strict mypy (156 files) and 50 focused tests passed. Reproduced the unchanged baseline before modifying interpretation (40 core cases, 8/11 planning matches, zero security failures).

- B pushed as `e028ed1`. Full local suite passed 330 tests with five optional skips and 93% coverage. Core evaluation passed 40 cases with 10/11 planning matches and zero security failures.
- C — Planning and Intelligence now display the request-local execution timeline, measured durations, keyboard disclosures and recovery actions. Added header validation, fallback without telemetry and browser comparisons against actual events. ESLint, TypeScript, Prettier with automatic Windows line endings, 47 Vitest tests and production build passed. Chromium passed planning, recovery and Intelligence checks, including axe scans in both themes. [Resumed blocker](agents/resume.png) · [Desktop](agents/desktop-paper.png) · [Tablet](agents/tablet-graphite.png) · [Mobile](agents/mobile-paper.png).

- C pushed as `31ccd85`. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52675997165) passed. Earlier Firefox validation at `e028ed1` timed out before a validation request appeared in the trace. The resumed test follows the draft link, waits for editor readiness and checks the server response as well as the visible receipt.
- D — Added a workflow deadline, PostgreSQL statement and lock limits, cancellation cleanup, interruption and cross-workspace tests. The local Linux run passed strict mypy across 157 files and 23 focused tests. Updated the API contract and recovery feedback. Final regression and delivery evidence follows below.

#### Phase 4.4 verification

- D pushed as `efa91ec`. Locked Python 3.11 sync and dependency consistency, Ruff lint and formatting, strict mypy, Alembic upgrade and schema parity passed. Disposable PostgreSQL 17 passed 332 tests with five optional skips and 93% application coverage. No new migration.
- The unchanged 40-case offline evaluation passed with zero security failures. [Scores and measured timings](AGENT_ORCHESTRATION.md#verification-and-limitations) distinguish 10/11 planning labels from 13/15 grounded claims. Question intent, facts and grounding each passed 6/6. No paid API calls. The existing AnyIO assertion rewrite warning remains.
- ESLint, Prettier on the LF Git snapshot, TypeScript, 47 Vitest tests and the production build passed. The existing React compiler directive warning remains. The first local run passed 39 browser tests before a long interruption timed out the last Firefox workspace case. Windows Code Integrity prevented local WebKit startup. All eight focused Chromium and Firefox checks on the updated build passed, including the interrupted case. The earlier hosted `31ccd85` run passed all 60 cases including WebKit.
- Both hosted checks passed on the last code commit `efa91ec`. [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52708203535) confirmed 332 passed, five optional skips, 93% coverage and 40 evaluation cases. [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52708203540) passed 60 Playwright tests across Chromium, Firefox and WebKit.

#### Phase 4.4 closure

The owner accepted the implemented, offline-verified scope. [PR #24](https://github.com/sujayv26/Orchestrix/pull/24) merged at [`2368784`](https://github.com/sujayv26/Orchestrix/commit/236878498224e800917580a63800c10da76d89cf) with parents `d3fca50` and `c4329eb`. All five original commits are in the history. The merged tree matches the approved feature head.

- Approved head `c4329eb` passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52709555155) and [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52709555151).
- On `main` at `2368784`, [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52712283408) passed migration parity and 332 tests with five optional skips and 93% coverage. All 40 offline evaluation cases passed with zero recorded security failures.
- [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52712283442) passed on the same merge with lint, formatting, type checks, 47 Vitest tests, the production build and 60 Playwright tests across Chromium, Firefox and WebKit.

**Known limitations and open gates**

- Mock planning matched 10/11 labels, up from 8/11. “Signing in” still requires a task choice. Two genuine source links did not support the blocker claim. The offline results establish neither live-model quality nor cost.
- BLK-002 remains open. Live GitHub verification and live LLM quality and cost evaluation each require separate approval. Do not retry the integration credentials.
- Manual accessibility verification, production load testing, backup and recovery validation, operational controls, retention decisions and deployment readiness remain outstanding. At Phase 4 closure the owner had not yet authorized Phase 5. See the [later demo authorization](#10-phase-5--devops-and-release).

### Frontend consolidation

COMPLETED. The owner accepted the retirement of Classic Review after Phase 4.4 closed at `9960655`. The React workspace now handles the user journey from sign-in through manager review and audit. The Milestone 2.5 record and screenshots describe the original implementation.

- Removed the sidebar and login links, Jinja2 dependency, page renderer, templates and static assets. [Bookmark redirects](../backend/app/api/bookmarks.py) serve no project content. All official actions still use the existing APIs and transaction boundaries. No migration or brand changes.
- Checked the former page actions against React and moved the server-rendered checks to [navigation and API tests](../backend/tests/integration/test_review_navigation.py). The single-click synthetic fixture shortcut was specific to the old demo. The fixture API remains available for testing and the React demo uses offline Planning.
- Local verification passed locked dependency and migration checks, Ruff, strict mypy, 333 PostgreSQL-backed suite tests with five optional skips and 93% coverage. The separate pgvector and local embedding profile passed 10 targeted tests. The new local-port redirect assertions also passed independently.
- Frontend checks passed ESLint, Prettier, TypeScript, 47 Vitest cases and the production build. Source discovery excluded an old generated copy inside `test-results`. Chromium and Firefox passed all ten focused checks for workspace access, evidence and decisions. Four focused dependency and evidence runs passed after adding graph bookmarks and optional interface checks. The browser capability response was simulated for the optional controls. The database tests used real pgvector.
- Pushed implementation `8c21d3a` to the refactor branch. The unchanged offline evaluation passed 40 cases with zero security failures. Mock planning matched 10/11 labels. Question intent, facts and grounding each passed 6/6. The existing AnyIO assertion rewrite and React compiler directive warnings remain.

#### Merge and verification

The approved head `878e3d5` passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52760982265) and [Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52760982111). [PR #26](https://github.com/sujayv26/Orchestrix/pull/26) merged into `main` at [`ceecaf8`](https://github.com/sujayv26/Orchestrix/commit/ceecaf8ec7c738d1bda5495c5eb2adcc9cb17dab). The merge preserved both original commits, `8c21d3a` and `878e3d5`, and matched the approved files exactly.

On `main` at `ceecaf8`, [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52766563066) passed 333 tests with five optional skips and 93% coverage. All 40 offline evaluation cases passed with zero recorded security failures. Mock planning matched 10/11 labels.

[Frontend CI](https://github.com/sujayv26/Orchestrix/actions/runs/52766567752) passed on the same merge, including lint, formatting, type checks, the production build, 47 Vitest tests and 60 Playwright tests across Chromium, Firefox and WebKit.

| Former workflow | React coverage |
|---|---|
| Session, workspaces and official task data | Native sign-in and sign-out, workspace directory, Overview and Tasks |
| Dependency paths and scheduling limits | Dependencies graph, accessible list and task inspector |
| Notes, immutable versions, search and optional indexing | Evidence and pinned excerpts, including historical versions |
| Briefs, blockers and retry | Planning with measured LangGraph execution and recovery |
| Draft edits, validation, submission, changes and stale refresh | Proposals and linked revisions |
| Approval, rejection and history | Manager confirmation, transactional receipts and filtered Audit |

BLK-002, live LLM quality and cost, task ambiguity, evidence relevance, manual accessibility, production load and recovery, operational controls, retention and deployment readiness remain open.

## 10. Phase 5 — DevOps and release

The approved baseline was `bd65154`. The zero-cost demo retains mock model responses, synthetic integration evidence and real application services.

**5-A** · Docker builds locked React and Python stages into a non-root image. Disposable Compose passed migrations, schema check and origin smoke. Ruff, mypy and two focused routing and migration contention tests passed. Trivy reported no critical or fixable high findings after switching to Debian 13 and removing installers. 53 unfixed high package findings remain for review. Both lockfiles passed high/critical scans. The [private candidate build](https://github.com/sujayv26/Orchestrix/actions/runs/52825110956) passed on d3889f8. The downloaded archive, compressed image and 148-component CycloneDX inventory passed checksum verification. The private artifact store held 456,053,857 bytes before the recovery push. PR updates retain every build and security check but avoid duplicate image uploads when only documentation changes. Five local workflow scenarios passed.

**5-B** · [Local monitoring](../ops/README.md) adds private HTTP, database, workflow, tool and provider metrics, production headers and a five-connection application pool. Ruff and mypy passed, nine focused tests passed, promtool validated four rules, an authenticated scrape returned up=1 and Grafana served the provisioned dashboard. Recovery and timing measurements follow with the isolated synthetic project. The 5-A checkpoint was pushed as `4cc07ba`.

**5-C** · `render.yaml` passed the provider's JSON schema. One Singapore Free service is live with auto-deploy and automatic Blueprint sync disabled. The existing Singapore Neon Free project runs PostgreSQL 18. The downloaded candidate migrated only the fresh demo database through 20261229_0010 with no schema drift. The driver confirmed TLS and verify-full. Its runtime role lacks neon_superuser, schema creation, audit deletion, document version changes, task truncation and migration edits. The owner confirmed the repository grant and no attached payment method. Both platforms are on Free. No paid expenditure. Monitoring shipped on the branch in `269bbc2`.

The [local scenario](../ops/README.md#seed-and-review) used synthetic GitHub transport and real PostgreSQL, graph execution, validation and manager approval. The viewer was denied workspace creation, audit and approval. Restore into a new database matched revision `20261229_0010`, project v2, 9 tasks, 6 edges, 5 issues, 8 document versions, 2 proposals, 1 decision, 10 audit events and 4 proposal sources. A 512 MiB local web container used 146.6 MiB at one observation. No Render CPU equivalence or peak memory claim.

After one warmup per route, 20 loopback samples each gave median/p95 milliseconds of 29.4/34.8 for graph (two readers), 45.4/56.1 for keyword search and 67.3/96.7 for reports (one reader each). The first mixed run exhausted a temporary synthetic access-check window and correctly hid issue matches. The recorded rerun separated samples by a minute and verified report evidence. Offline evaluation passed 40 cases with zero recorded security failures, planning 10/11, clarification 4/4 and question intent, facts and grounding each 6/6.

**5-D** · The portfolio README uses Royal Orbit branding, five hosted captures and six [technical diagrams](diagrams). The [engineering index](README.md) keeps historical evidence discoverable. The [developer guide](DEVELOPMENT.md) preserves setup, workflow and evaluation commands. GitHub returned the requested About description and 13 topics with private visibility and the verified Render homepage.

**5-E hosted verification** · [PR #28](https://github.com/sujayv26/Orchestrix/pull/28) merged after all three checks passed on `4c0a232`. The initial deployment used `f9e91a8`. See the [release review](RELEASE_REVIEW.md) for artifact verification, local rollback, keyboard checks, OS advisories and author-email exposure. The synthetic operator script ran in the downloaded image against Neon with mock transport. Counts matched the local scenario. One proposal was applied and one awaits review. Three synthetic users, zero non-synthetic emails and zero unrevoked sessions remained. Do not run the initializer again.

Render planning rejected a custom Free-tier shutdown delay despite JSON schema acceptance. Removing the override preserved the application deadline and the existing Blueprint planned successfully. Render rebuilt f9e91a8 with the same image inputs as the downloaded candidate. The secure transfer used Render's API. The [hosted review](RELEASE_REVIEW.md#database-and-hosting) covers viewer login, eight workflow steps, pinned evidence, a 403 audit denial, manager review and isolated approval. The rehearsal is separate from the original nine-task scenario. BLK-002 remains open. Do not retry live integration credentials.

### Milestone 5.1: Containerization

- [x] Finalize backend container configuration.
- [x] Finalize frontend container configuration.
- [x] Configure Docker Compose.
- [x] Verify reproducible local environments.

### Milestone 5.2: CI/CD

- [x] Configure applicable GitHub Actions workflows.
- [x] Automate required quality checks.
- [x] Automate migration validation.
- [x] Automate application builds.
- [x] Verify approved deployment pipeline.

### Milestone 5.3: Reliability and performance

- [x] Execute mandatory automated security tests for the offline demo. Public release review remains open.
- [x] Execute approval concurrency tests.
- [x] Measure API performance.
- [x] Measure retrieval latency.
- [x] Record actual AI evaluation results.
- [x] Test provider failure recovery with offline fixtures.
- [x] Verify backup and restoration on disposable data.
- [x] Rehearse rollback against a disposable restore.
- [ ] Verify hosted rollback with a previous compatible deploy.

### Milestone 5.4: Hosted deployment

- [x] Select hosting provider and approved budget.
- [ ] Configure staging environment.
- [x] Configure secure credentials.
- [x] Configure HTTPS.
- [ ] Configure private network connectivity if required for production. The demo uses a verified TLS endpoint.
- [x] Apply reviewed migrations.
- [x] Execute deployment smoke tests.
- [x] Configure basic monitoring.

### Milestone 5.5: Portfolio release

- [x] Finalize verified README setup instructions.
- [x] Capture actual desktop, tablet and mobile layouts on Render.
- [x] Record reproducible project demonstration.
- [x] Document measured benchmark results.
- [x] Document known limitations.
- [x] Update unreleased changelog.
- [x] Obtain owner acceptance for the synthetic portfolio scope.
- [ ] Obtain separate production release approval.
- [ ] Create authorized release tag.

Completion gate: Validated application release with reproducible setup, security controls, verified core workflows and recorded evaluation results.

### Phase 5 closure

The owner accepted the verified synthetic portfolio demonstration on 31 December 2026. [PR #28](https://github.com/sujayv26/Orchestrix/pull/28) merged at `bb7a3db`, preserving all eight commits from the approved head `4c0a232`. The final PR passed [backend](https://github.com/sujayv26/Orchestrix/actions/runs/52877812099), [frontend](https://github.com/sujayv26/Orchestrix/actions/runs/52877812107) and [container verification](https://github.com/sujayv26/Orchestrix/actions/runs/52877812234). Post-merge runs on main cover [backend and offline evaluation](https://github.com/sujayv26/Orchestrix/actions/runs/52911330716) and [frontend and three-engine verification](https://github.com/sujayv26/Orchestrix/actions/runs/52911330705).

[PR #29](https://github.com/sujayv26/Orchestrix/pull/29) changed only the service branch in render.yaml. Its [container check](https://github.com/sujayv26/Orchestrix/actions/runs/52911450703) passed. The manual Blueprint sync deployed merge commit `dbaeec0` to the existing Free service. Both Render references now use `main`. Automatic sync and deployment are off. The original HTTPS origin passed smoke and viewer checks, including secure cookies, anonymous and CSRF denial, five downstream tasks, eight workflow steps, pinned evidence and logout. No database initialization or reviewer-account replacement was required.

See the [release review](RELEASE_REVIEW.md) for cost, cold-start behavior, security findings and the separate publication decision. Keep production promotion, tags and history changes outside this acceptance.

## 11. Functional requirement traceability

| Requirement | Description | Implementation | Validation |
|---|---|---|---|
| FR-01 | Authentication and authorization | Server sessions and role checks protect reports and questions | Session, CSRF and unauthorized request tests passed |
| FR-02 | Workspace management | Workspace membership scopes access to project data | Isolation, role restrictions and revocation checks passed |
| FR-03 | Project management | Versioned official plans provide consistent report snapshots | Concurrent edits and unchanged plan versions after reads verified |
| FR-04 | Task management | Reports read official task statuses and active blockers | Assignment, archival and report status counts verified |
| FR-05 | Dependency management | Directed dependencies and interactive graph with links from answers | Cycle rejection, paths and browser navigation verified |
| FR-06 | AI-assisted project planning | LangGraph coordinates mock interpretation and authorized drafts | Graph execution, idempotency and manager approval boundaries verified |
| FR-07 | Blocker reporting | Mock interpretation, deterministic impact analysis and clarification | Ambiguous references and owner-scoped resume verified |
| FR-08 | Dependency impact analysis | Reports and answers use the read-only graph engine | Shared downstream tasks, branching paths and consistent snapshots verified |
| FR-09 | Evidence and document management | Versioned notes and authorized GitHub issues with pinned citations, default keyword search and optional semantic and hybrid profiles | PostgreSQL scope, revocation, version and excerpt checks, real-model comparison for notes and offline browser workflows passed |
| FR-10 | Proposal and approval management | Manager decisions and transactional application with required evidence checks | PostgreSQL lifecycle, authorization, revoked GitHub evidence and concurrency checks passed |
| FR-11 | Audit logging | Manager-only project audit includes approval, plan and GitHub activity | Atomicity, uniqueness and audit values verified with synthetic issues for GitHub |
| FR-12 | Project dashboard | Authorized overview and Intelligence workspace with role-filtered activity | Report permissions, citation inspection and unchanged graph verified |
| FR-13 | AI failure handling | Bounded retry, owner-scoped recovery and authorized manual fallback | PostgreSQL failure, interruption, stale version and revoked access checks passed |

Requirement identifiers and descriptions match the current PRD.

Update this table when approved functional requirements change.

## 12. Testing progress

| Test category | Status |
|---|---|
| Backend unit tests | PASSED locally |
| Database integration tests | PASSED locally on PostgreSQL 17.12 |
| API tests | PASSED locally for health, readiness, errors and request correlation |
| Graph algorithm tests | PASSED in the full backend suite |
| Approval concurrency tests | PASSED locally on disposable PostgreSQL |
| Security tests | PASSED for approval authorization, isolation, replay and CSRF, including indexed-evidence authorization and source lifecycle |
| LLM provider tests | PASSED with the deterministic mock and mocked OpenAI transport |
| Live LLM verification | PENDING provider, model and budget approval |
| AI evaluation | Frontend consolidation passed 40 core cases with zero security failures. The earlier Milestone 3.5 optional profile passed 32 cases |
| RAG evaluation | Milestone 3.4 benchmark preserved. Milestone 3.5 evaluation has 30 queries including ten held out |
| Frontend tests | Frontend consolidation passed lint, formatting, TypeScript, 47 Vitest tests and production build |
| End-to-end tests | Frontend consolidation passed 60 hosted Playwright tests across Chromium, Firefox and WebKit, including bookmark redirects and workflow timeline checks |
| Performance tests | Milestone 3.4 serial retrieval and CPU smoke measurements recorded. Load testing remains open |
| Deployment smoke tests | NOT RUN |
| Backup and restoration checks | NOT RUN |

Do not change NOT RUN to PASSED without observing actual test execution.

## 13. Evaluation and performance results

| Metric | Actual result |
|---|---|
| Backend test coverage | Frontend consolidation standard install 93% (333 passed, 5 optional skips). Historical Milestone 3.5 optional profile 95% (284 passed) |
| Project Q&A | Offline fixture of six questions. Intent, facts and grounding each passed 6/6, including two cases requiring no citation |
| Dependency accuracy | Not measured |
| Retrieval Recall@5 | Retrieval-v2 keyword 0.7750, semantic 0.8500, hybrid 0.9000 |
| AI grounding rate | Milestone 4.4 supported 13/15 scored mock claims. The earlier baseline supported 11/13 |
| Workflow latency | [11 local PostgreSQL executions](AGENT_ORCHESTRATION.md#verification-and-limitations) measured 61.018 ms p50 and 271.151 ms p95. Production load testing remains open |
| Citation validity | Retrieval-v2 keyword 328/328, semantic 156/156, hybrid 344/344 |
| Retrieval p95 latency | Retrieval-v2 keyword 12.76 ms, semantic 36.43 ms, hybrid 37.27 ms over 90 warm serial requests per mode |
| API p95 latency | Not measured |
| AI generation latency | Mock only, 0.78 ms p50 and 8.00 ms p95 in the measured core run |
| Workflow token usage | Mock adapter reported 42,609 input and 1,841 output synthetic units across 11 cases. Live token usage pending |
| Cost per completed workflow | ₹0 API fees for the offline experiment. Live workflow costs pending |
| Permission leakage | Zero unauthorized results across all three retrieval-v2 modes and scoped security probes |

Update this table only after reproducible testing.

See the [historical Milestone 3.4 benchmark](RAG_DESIGN.md#reproducible-comparison) and the [Milestone 3.5 methodology](TESTING_STRATEGY.md#milestone-35-offline-evaluation).

## 14. Open decisions register

| ID | Decision | Required before | Status |
|---|---|---|---|
| DEC-01 | Private sujayv26/Orchestrix repository and main default branch | Phase 1 | CONFIRMED |
| DEC-02 | Git author identity and reviewed merge commits by default | Phase 1 | CONFIRMED |
| DEC-03 | Local passwords with Argon2id and server-managed opaque cookie sessions | Identity schema in 1.3, authentication workflows in 1.4 | APPROVED |
| DEC-04 | Separate administrator grant and workspace permission model | Authentication milestone | APPROVED DESIGN |
| DEC-05 | Scheduling calendar conventions | Scheduling milestone | OPEN |
| DEC-06 | LLM provider and model | AI integration | OPEN |
| DEC-07 | Pinned CPU BGE small English ONNX export with 384 dimensions | Semantic retrieval | APPROVED FOR THE OPTIONAL PROFILE |
| DEC-08 | Project-inherited evidence access approved; retention periods and purge procedures remain open | Evidence/deployment milestones | PARTLY RESOLVED |
| DEC-09 | LangGraph and worker adoption | Relevant advanced workflow | OPEN |
| DEC-10 | Hosting provider and budget | Hosted deployment | OPEN |
| DEC-11 | Final license | Public distribution | OPEN |
| DEC-12 | Release and benchmark thresholds | Relevant validation phase | Proposed Milestone 3.5 objectives pending owner approval |
| DEC-13 | Initial setup and one-time main push authorized; standing Git permissions cover explicitly approved future tasks and their feature branches | Repository initialization | APPROVED |
| DEC-14 | Project plan version and X-Expected-Project-Version header | Project and task management | APPROVED DESIGN |
| DEC-15 | Manager changes requests, linked revisions, submission and blocker analysis response contracts | Proposal workflows | APPROVED DESIGN |
| DEC-16 | Keyword retrieval remains the default, with semantic and hybrid opt-in | Retrieval milestone | IMPLEMENTED AND EVALUATED |
| DEC-17 | Phase 1 backend CI, frontend CI when available, Phase 5 hosted release | Backend setup | APPROVED DESIGN |

Record actual approval decisions and their justification.

Do not treat proposed technologies or settings as finalized merely because they appear in a design document.

### Audit correction status

- C-01 and H-01 through H-05 are resolved in the planned authorization, project-version, proposal, integrity, evidence and MVP contracts.
- M-01 through M-10 and L-01/L-02 are resolved at the documentation level. Calendar/timezone specifics, provider selection, hosting, budgets, retention, licensing, recovery objectives and measured thresholds remain deferred.
- I-01 remains open for target-renderer verification. The diagrams were reviewed structurally. No claim of rendering or application validation is made.
- The owner approved the documentation baseline and authorized repository initialization only. Application and infrastructure work have not started.

## 15. Blocker register

| ID | Description | Impact | Status |
|---|---|---|---|
| BLK-001 | Owner approved the corrected baseline and Milestone 1.1 | Phase 1 repository setup authorized; later milestones remain gated | RESOLVED |
| BLK-002 | GitHub repository metadata returned HTTP 404 on Windows and in the backend | Live issue import and synchronization verification are required before release. Phase 4 acceptance covers the offline scope only. | OPEN — verification deferred |

Add new blockers only when they are actually identified.

Record resolution and supporting evidence before closing blockers.

## 16. Git and GitHub tracking

- Repository initialization: Initialized locally in Orchestrix.build.
- Authorized remote: https://github.com/sujayv26/Orchestrix.git.
- Accepted Phase 4.4 implementation baseline: `2368784` after PR #24. PR #23 recorded the earlier Phase 4 closure at `d3fca50`.
- PR #25 recorded Phase 4.4 closure at `9960655`. PR #26 merged the approved frontend consolidation at `ceecaf8`.
- Initial commit and push: Verified on origin/main at `38360162daa642d9516819fcbef97386cc3bf6b7`.
- Implementation and acceptance history through PR #22 includes Phase 3 (#15), [Phase 3.7](PHASE_3_7_ACCEPTANCE.md) (#16 and #17), Milestone 4.1 (#18 and #19), Milestone 4.2 (#20 and #21) and Milestone 4.3 (#22).
- Release tags: None verified.

Inspect repository state before modifying these values.

Use actual Git information rather than fabricated commit counts or identifiers.

## 17. Completed task log

Maintain chronological records using the following template:

### Task ID — Task title

- Date:
- Phase:
- Milestone:
- Status:
- Requirements addressed:
- Files changed:
- Implementation summary:
- Validation commands:
- Actual test results:
- Engineering decisions:
- Known limitations:
- Git branch:
- Commit message:
- Commit identifier when known:
- Push status when known:
- Next task:

Add entries for meaningful completed development tasks, not every individual file edit.

### Milestone 3.2 — Mock planning engine and review integration

- Date: 2026-12-21.
- Status: Complete. Owner-approved PR #11 merged and post-merge CI passed.
- Requirements addressed: FR-06, FR-07 and FR-13 connect to the existing deterministic graph, review and audit services.
- Main files: `backend/app/planning/`, `backend/app/api/planning_routes.py`, `backend/app/review_ui/`, revision `20261221_0007` and the planning and schema tests.
- Validation: Locked dependencies, Ruff, mypy, Alembic, 240 pytest cases, mock-provider smoke and the live Chrome workflow. [Test procedure](TESTING_STRATEGY.md#12-ai-functionality-testing)
- Git branch: `feat/ai-planning-engine`. The context increment passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50774441262). The planner backend increment `4a1679b` was pushed and verified on the remote branch.
- Next task: Milestone 3.3 evidence management and keyword retrieval.

### Milestone 3.4 — Optional semantic and hybrid retrieval

- Date: 2026-12-22.
- Status: Complete. PR #13 merged with owner approval and post-merge CI passed.
- Requirements addressed: FR-09 and the Milestone 3.4 roadmap criteria.
- Main files: `backend/app/evidence/`, `backend/migrations/semantic/`, `backend/app/review_ui/`, `compose.semantic.yaml` and the retrieval evaluation and schema tests.
- Validation: Standard PostgreSQL and optional pgvector pytest suites, Ruff lint and format, strict mypy, dependency locks, both Alembic tracks, JavaScript syntax and a Chrome walkthrough. [Reported run results](#milestone-34-optional-semantic-and-hybrid-retrieval) · [Benchmark reproduction](RAG_DESIGN.md#reproducible-comparison)
- Known limitations: English synthetic benchmark, explicit indexing and serial timings. The optional profile requires the local model and vector schema.
- Git branch: `feat/semantic-retrieval`. The evaluated implementation at `725ecc3` was verified on origin and passed [Backend CI](https://github.com/sujayv26/Orchestrix/actions/runs/50985169648).
- Next task: Milestone 3.5 AI evaluation.

### Milestone 3.5 — AI Evaluation and Quality Assurance

- Date: 2026-12-22.
- Status: Approved offline scope complete. PR #14 merged with owner approval and post-merge CI passed. Live-provider approval remains pending.
- Requirements addressed: FR-01, FR-06 through FR-11, FR-13, NFR-03 and NFR-11.
- Main files: `backend/tests/evaluation/`, planning and retrieval evaluation tests, versioned synthetic fixtures and the Backend CI workflow.
- Validation: Both 32-test evaluation profiles passed. Full PostgreSQL, optional pgvector, migration and static checks passed. [Method and metrics](TESTING_STRATEGY.md#milestone-35-offline-evaluation)
- Known limitations: Synthetic mock and English retrieval labels, two scripted workflow pairs, and serial in-process timings. The proposed release thresholds await approval.
- Git branch: `feat/ai-evaluation`. The reviewed head was `cef0fdf` and the verified merge was `8b9119c`.
- Next task: Owner authorization to begin the planned Milestone 3.6 implementation.

### 4.2 — GitHub synchronization and permission-aware retrieval

- Date: 2026-12-29
- Status: Owner accepted the offline scope. PR #20 merged from `feat/github-synchronization` and both post-merge workflows passed.
- Requirements addressed: FR-07 through FR-11. The GitHub, evidence and proposal modules preserve exact citations and keep official changes behind manager approval.
- Validation: See the [4.2 results](#milestone-42-synchronization-and-permission-aware-retrieval) and [synthetic walkthrough](GITHUB_IMPORT.md#local-demo-with-no-github-account). Live GitHub verification remains open under BLK-002.

### 4.3 — Project Intelligence and Phase 4 closure

- Date: 2026-12-30
- Status: Owner accepted the implemented offline scope of Phase 4. PR #22 merged from `feat/project-intelligence`.
- Requirements addressed: FR-01, FR-08 through FR-13. Scoped reports and grounded answers preserve manager approval and return explicit gaps when evidence is insufficient.
- Validation: See [Phase 4 closure](#phase-4-closure) and the [synthetic walkthrough](PROJECT_INTELLIGENCE.md).

### 4.4 — Agentic orchestration

- 2026-12-30 — COMPLETED for the owner-approved offline scope in PR #24.
- FR-06 through FR-10, FR-12 and FR-13 use existing authorization and approval boundaries. Planning and Intelligence display measured tool activity and recovery options.
- [Closure and CI evidence](#phase-44-closure) · [Engineering gaps and offline evaluation](AGENT_ORCHESTRATION.md)

### Frontend consolidation after Phase 4.4

- 2026-12-30 — Owner accepted [PR #26](https://github.com/sujayv26/Orchestrix/pull/26). React replaced the temporary review interface and kept the existing authentication, evidence, approval and audit boundaries.
- [Workflow coverage and CI results](#frontend-consolidation) · [Bookmark redirects](API_CONTRACT.md#browser-bookmarks)

## 18. Progress update policy

After completing a meaningful task:

1. Update the corresponding milestone checklist.
2. Update applicable requirement status.
3. Record actual validation results.
4. Record unresolved issues.
5. Update the completed task log.
6. Set the next proposed task.
7. Follow the approved Git workflow.

Include progress updates in the related development commit where practical.

Do not create unnecessary follow-up commits solely to record the commit's own identifier.

When metadata becomes known after committing, report it in the completion summary or record it with the next meaningful update.

## 19. Current next action

Hold public registration and live mail. Before a hosted rehearsal, verify the isolated target, budget, backup and rollback prerequisites in [deployment](DEPLOYMENT.md#controlled-beta-rehearsal). Keep BLK-002 open and do not retry earlier credentials.

## 20. Completion and authorization rules

- Record actual progress only.
- Do not mark planned functionality as implemented.
- Do not mark unexecuted tests as passed.
- Do not invent deployment status.
- Do not fabricate Git activity.
- Do not bypass development phase approval.
- Do not silently introduce changes outside the approved scope.
- Maintain accurate project status across sessions.

This file is the authoritative progress record for Orchestrix, supported by actual code, test evidence and Git history.

---
