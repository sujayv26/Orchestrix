# Orchestrix — Testing Strategy

## Milestone 4.4 workflow checks

Run the [unchanged evaluation and held-out workflows](AGENT_ORCHESTRATION.md#verification-and-limitations) on disposable PostgreSQL. The integration suite executes the compiled graph and verifies actual tool events, version fences, interruption, recovery and cross-workspace denial. Browser tests compare rendered stages with the response header and inspect real proposal validation, clarification and citations. Keep case label matches, evidence support and security failures separate.

## Milestone 3.6-F frontend checks

[Frontend CI](../.github/workflows/frontend-ci.yml) responds to frontend, backend, shared Compose and workflow changes. It installs the npm and uv locks, runs ESLint, Prettier, TypeScript and Vitest, and serves the production build through Vite's loopback proxy. Playwright runs Chromium, Firefox and WebKit against a migrated disposable PostgreSQL database and FastAPI. Registration and loopback cookie settings apply to the disposable browser API. The workflow uploads the HTML report, Chromium gallery and failure artifacts.

The [integrated browser case](../frontend/e2e/live-proposal-review.pw.ts) connects native workspace selection, task and graph inspection, note ingestion and keyword search, blocker planning, draft validation, evidence inspection, submission, manager review and approval. It drops the first successful approval response and checks the retry receipt, the official task, exactly one project-version increment and exactly one applied event. Other browser and backend tests cover rejection, requested changes, stale revisions, unavailable evidence, expired sessions, role changes, cross-workspace reads, concurrency and provider failure. The [acceptance matrix](PHASE_3_ACCEPTANCE.md) maps each check to requirements.

[Backend CI](../.github/workflows/backend-ci.yml) continues to run the standard backend tests and the deterministic core AI evaluation. The optional semantic profile runs separately on pgvector with the pinned local BGE export. Neither mandatory CI workflow requires a paid provider or embedding model.

## 1. Testing objectives

- Verify functional requirements.
- Prevent software regressions.
- Validate deterministic dependency analysis.
- Evaluate AI-generated recommendations.
- Verify workspace isolation.
- Protect transactional data integrity.
- Prevent duplicate and unauthorized project modifications.
- Measure performance under documented conditions.
- Establish reliable release acceptance criteria.

### GitHub synchronization acceptance (4.2)

Use disposable PostgreSQL and HTTPX MockTransport. Exercise an initial import, newer changes, closure, reopening, duplicate and older data, overlapping pages, lost responses and rollback. Check the cursor, audit counts, historical pins and unchanged official plan. Cover a seeded 4.1 upgrade, empty downgrade and rejection of a populated downgrade.

Test mixed and filtered search with another project, missing grants, disconnect and upstream access denial. Verify a contributor can create an editable mock blocker proposal with deterministic impact. Check that changed evidence requires fresh review and revoked required evidence blocks approval and replay.

The [synthetic walkthrough](GITHUB_IMPORT.md#local-demo-with-no-github-account) connects the browser to the test factory. Hosted Playwright uses intercepted GitHub integration responses for deterministic timeout, retry and history checks. It exercises real Orchestrix sessions. Neither path validates live provider access (BLK-002).

### Project Intelligence verification (4.3)

Use the [synthetic acceptance walkthrough](PROJECT_INTELLIGENCE.md#try-it-locally). From `backend` in the existing disposable testing profile, run `uv run --locked python -m pytest --require-postgres tests/integration/test_intelligence.py tests/integration/test_intelligence_evaluation.py` and `uv run --locked python -m tests.evaluation.runner --profile core`. Never point the test suite at a shared database.

The core runner keeps the previous 32 scenarios and adds eight in `intelligence-v1`. Two check branching reachability and a real concurrent commit between the project version and graph reads. Six labelled questions separately score the typed mock intent, expected outcome with version and applicable graph facts, and expected evidence types with exact version slices. Grounding includes two correct abstentions with no citations. Read the three denominators in `summary.intelligence` separately from planning quality and security failures. These small synthetic fixtures do not establish general language accuracy or a release threshold.

The API tests additionally exercise access loss, foreign scopes, viewer restrictions, forged excerpts, hostile source text, CSRF and provider errors. The production Playwright journey in `frontend/e2e/intelligence.pw.ts` uses real API requests and a synthetic note on CI. It checks report retry, paths, missing support, focused graph navigation and an unchanged official graph. Chromium runs automated accessibility checks and both themes at desktop, tablet and mobile widths. The separate local test-factory walkthrough exercises synthetic GitHub issue #42.

## 2. Testing principles

- Write tests alongside implementation.
- Prioritize critical business logic and security boundaries.
- Maintain reproducible test fixtures.
- Use deterministic tests wherever possible.
- Isolate external providers in ordinary automated tests.
- Separate AI quality evaluations from conventional software tests.
- Never fabricate test results or performance measurements.
- Fix failing mandatory tests before progressing.

## 3. Testing technology stack

| Tool | Purpose |
|---|---|
| pytest | Python unit and integration tests |
| HTTPX | FastAPI endpoint testing |
| pytest-cov | Python coverage measurement |
| PostgreSQL test database | Database and transaction testing |
| Vitest | Frontend unit testing |
| React Testing Library | Frontend component testing |
| Playwright | Browser end-to-end testing |
| Python evaluation scripts | AI and RAG evaluation |
| Locust or k6 | Controlled performance testing |
| GitHub Actions | Automated CI validation |
| Ruff and mypy | Backend static quality checks |
| ESLint | Frontend static quality checks |

Select one load-testing tool based on implementation requirements.

## 4. Testing levels

### Unit testing

Test individual functions and business rules independently.

### Integration testing

Verify interactions between application services, repositories and PostgreSQL.

### API testing

Verify HTTP contracts, authentication, request validation, authorization and response formats.

### Frontend testing

Verify UI components, application state and user interactions.

### End-to-end testing

Verify complete workflows through the browser and backend.

### AI evaluation

Evaluate structured output quality, retrieval relevance and evidence grounding.

### Security testing

Verify authorization boundaries, AI restrictions and data protection.

### Performance testing

Measure application behavior against controlled workloads.

### Concurrency testing

Verify correctness when multiple requests operate on shared project state.

## 5. Proposed test directory structure

Document the planned structure without creating source files:

```
backend/tests/
├── conftest.py
├── fixtures/
├── unit/
├── integration/
├── api/
├── security/
└── concurrency/

frontend/
├── src/
│   └── components/
└── tests/
    ├── unit/
    └── integration/

tests/
└── e2e/

evaluation/
├── datasets/
├── scripts/
└── results/
```

The final structure may be refined based on the approved implementation architecture.

## 6. Unit testing requirements

Test individual modules, including:

- Input validation.
- Task status transitions.
- Role permission logic.
- Dependency graph traversal.
- Cycle detection.
- Topological sorting.
- Dependency path reconstruction.
- Scheduling calculations.
- Proposal schema validation.
- Proposal state transitions.
- Source reference validation.

Tests must cover normal, invalid, boundary and exceptional inputs.

## 7. Dependency graph test cases

### GRAPH-001: Linear dependency

Input: A → B → C.

Block task A.

Expected result: B and C are affected.

### GRAPH-002: Independent task

Input: A → B → C, with independent task D.

Block A.

Expected result: D remains unaffected.

### GRAPH-003: Diamond dependency

Input: A → B, A → C, B → D, C → D.

Block A.

Expected result: B, C and D are affected. D appears only once.

### GRAPH-004: Circular dependency

Input: A → B → C.

Attempt to create C → A.

Expected result: Dependency operation is rejected.

### GRAPH-005: Self-dependency

Attempt to create A → A.

Expected result: Operation is rejected.

### GRAPH-006: Duplicate dependency

Attempt to create an existing dependency.

Expected result: Duplicate relationship is rejected.

### GRAPH-007: Cross-project dependency

Attempt to create an edge between tasks in different projects.

Expected result: Operation is rejected.

### GRAPH-008: Missing task

Request impact analysis for a nonexistent task identifier.

Expected result: Appropriate validation or resource-not-found error.

### GRAPH-009: Dependency explanation

Given A → B → C, block A.

Expected result: Return a valid explanation path from A to each affected task.

## 8. Scheduling test cases

| Test | Expected result |
|---|---|
| Delay less than available slack | No proposed downstream schedule shift |
| Delay equal to available slack | No proposed downstream schedule shift |
| Delay greater than available slack | Calculate supported remaining delay |
| Multiple prerequisites | Consider relevant prerequisite finish dates |
| Missing duration estimate | Report uncertainty |
| Missing calendar configuration | Avoid unsupported date assumptions |
| Invalid dates | Reject input |
| Working-day calculation | Follow approved calendar conventions |

Milestone 2.2 tests the same-unit slack calculation on explicit nonnegative integers, including zero, equal slack, missing estimates and incompatible units. Calendar interpretation and multi-prerequisite date calculations are future test cases.

### 8.1 Dependency analysis benchmark

Measured medians on Docker Desktop with Linux x86-64 under WSL2, CPython 3.11.18, PostgreSQL 17.12 and an Intel Core Ultra 7 155H. Each case ran sequentially in a disposable setup with three warm-ups, 30 engine-only samples and 15 authenticated requests through the in-process ASGI client. Engine time includes adjacency construction, ordering, BFS and reconstruction of paths within the output budget. Snapshot time includes scoped reads in PostgreSQL and graph model assembly. API time includes request handling, snapshot loading, graph analysis and response serialization. The in-process measurements exclude HTTP network transit.

| Synthetic graph | Nodes | Edges | Path entries | Engine median (ms) | Snapshot median (ms) | API median (ms) | Outcome |
|---|---:|---:|---:|---:|---:|---:|---|
| Linear chain | 24 | 23 | 299 | 0.080 | 7.817 | 15.957 | 200 |
| Wide fan-out | 512 | 511 | 1,022 | 1.029 | 29.211 | 44.412 | 200 |
| Diamond | 4 | 4 | 7 | 0.012 | 5.331 | 11.371 | 200 |
| Near graph limits | 2,000 | 9,985 | 3,998 | 11.447 | 375.338 | 488.352 | 200 |
| Long chain | 2,000 | 1,999 | 2,000,999 | 2.540 | 144.735 | 158.933 | 409 `IMPACT_TOO_LARGE` |

Each run starts at the first node. The near-limit graph combines root-to-all edges with up to four forward neighbors per node, deduplicated. In the long-chain case, the engine timed traversal and the output-size check. The API rejected the response before constructing its path payload. These results describe sequential requests on one local machine.

Test actual scheduling behavior against the selected working-calendar rules.

Potential dependency risk must remain distinguishable from confirmed deadline changes.

## 9. Database integration testing

Verify:

- Fresh database migrations.
- Primary key and foreign key constraints.
- Unique membership constraints.
- Unique dependency constraints.
- Composite project-scoped relationships.
- Document version persistence.
- Proposal source relationships.
- Approval decision constraints.
- Audit persistence.
- Transaction rollback.
- Project version increments.
- Repeatable seed data.

Use disposable PostgreSQL test environments rather than production data.

The Milestone 1.3 tests create databases from the empty PostgreSQL template on the dedicated test service and drop only the randomly named databases they created. To require the suite, run `python -m pytest --require-postgres` from `backend` through the locked Python environment. The migration test verifies upgrade from empty, downgrade, re-upgrade and Alembic metadata parity. Additional tests exercise the real database constraints, rollback, session cleanup, fixtures and readiness.

## 10. API testing

Test every implemented API against API_CONTRACT.md.

Verify:

- Correct HTTP methods and routes.
- Valid request handling.
- Invalid payload rejection.
- Authentication requirements.
- Resource-level authorization.
- Workspace isolation.
- Response schemas.
- Status codes.
- Structured error responses.
- Pagination and filtering.
- Concurrency behavior.
- Appropriate rate-limit responses.

Each critical endpoint must have positive and negative test cases.

## 11. Approval and concurrency testing

### APPROVAL-001: Valid approval

An authorized manager approves an eligible proposal based on the current project version.

Expected result: Changes are applied, the project version increments and one applied audit event is created.

### APPROVAL-002: Unauthorized approval

A contributor or viewer attempts approval.

Expected result: Access denied and no project mutation.

### APPROVAL-003: Duplicate approval

The same authorized approval request is submitted repeatedly.

Expected result: One applied operation and a consistent retry response.

### APPROVAL-004: Concurrent identical approvals

Two concurrent requests approve the same proposal.

Expected result: A single committed application, one version increment and one applied audit event.

### APPROVAL-005: Concurrent different proposals

Two proposals refer to the same project version and attempt conflicting project changes.

Expected result: One valid committed change; the remaining stale proposal cannot overwrite it.

### APPROVAL-006: Stale proposal

A project changes after a proposal is generated.

Expected result: Approval returns HTTP 409 and requires fresh review.

### APPROVAL-007: Rejected proposal

A manager rejects a proposal.

Expected result: Rejection is recorded without modifying the official project plan.

### APPROVAL-008: Transaction failure

Force a failure during proposal application.

Expected result: Complete rollback without partial task updates, version increments or applied audit events.

### APPROVAL-009: Revoked approval permission

A manager loses authorization after opening a proposal.

Expected result: Approval is denied when authorization is revalidated.

Run concurrency tests using independent database sessions and genuine concurrent requests.

Milestone 2.4 forces PostgreSQL lock contention with a separate session holding the workspace row. The tests wait for the blocked requests to appear in `pg_stat_activity` before releasing the lock. They exercise simultaneous identical approvals, different proposals at the same version, a competing manual edit, rejection, requests for changes, membership revocation, and source and graph changes before approval.

Disposable PostgreSQL triggers inject failures during task creation and update, dependency creation, version increment, decision insertion, proposal-state update, and applied audit insertion. Each case checks that plan state and version are unchanged, no decision or applied audit event remains, and a later healthy request can apply once.

```powershell
Set-Location backend
uv run --locked python -m pytest --require-postgres tests/integration/test_approval.py tests/integration/test_schema.py
```

The approval migration tests cover fresh upgrade, upgrade from `20261221_0005` with an existing reviewed proposal and source link, downgrade and re-upgrade with history preserved, schema parity, scoped foreign keys and uniqueness. The downgrade guard is tested after a decision is recorded.

| Planned case | Expected outcome |
|---|---|
| CONC-001 Concurrent manual edits at the same version | One edit commits and increments once. The other returns 409 VERSION_CONFLICT. |
| CONC-002 Manual edit versus proposal application | Both contend for the project write boundary. A proposal loses eligibility when its base changes. A losing manual edit returns VERSION_CONFLICT. |
| CONC-003 Concurrent graph modifications | Two individually safe edges that together form a cycle cannot both commit. A fresh-version retry repeats cycle validation against the committed graph. |
| REVIEW-001 Manager changes request and contributor revision | Decision and reason are audited. Original payload remains immutable, successor has a new linked ID, and its official application requires a fresh review. |
| REVIEW-002 Stale refresh and duplicate review requests | Refresh creates one linked draft per authorized operation. An identical approval replay returns the original result even after the counter advances, subject to live access. |
| REVIEW-003 Application failure | Roll back changes, increment, applied state, decision and audit. A later controlled invalid/stale transition cannot overwrite a concurrent terminal outcome. |
| VERSION-001 Header and mutation coverage | Missing and malformed X-Expected-Project-Version return 422 with the documented codes. A stale manual precondition returns 409. Metadata, lifecycle, task, assignment and dependency writes increment once; reads, evidence ingestion, drafts and rejection do not increment. |

## 12. AI functionality testing

Test:

- Valid project brief interpretation.
- Structured task generation.
- Dependency proposal generation.
- Blocker extraction.
- Ambiguous task identification.
- Missing required fields.
- Malformed model responses.
- Invented task identifiers.
- Invented document references.
- Invalid dates and duration values.
- Unsupported dependency relationships.
- Missing project information.
- Provider timeout.
- Provider rate limiting.
- Controlled retry exhaustion.

Use mocked LLM provider responses for deterministic automated testing.

Milestone 3.1 tests the default mock and service-level limits in `tests/test_llm.py`. `tests/test_llm_openai.py` runs the installed SDK against an HTTPX2 mock transport. The tests verify the identical prompt and JSON schema for counting and generation, disabled tool and storage options, explicit live gates, invalid output, refusals, incomplete responses, normalized HTTP errors, timeout, capped retries and redaction. `tests/integration/test_llm_boundary.py` proves that untrusted model output leaves goal-project state and audit unchanged on disposable PostgreSQL, and a subsequent authorized manual edit still succeeds. CI uses synthetic credentials and intercepts every SDK HTTP call.

The default smoke command runs locally with the mock and verifies the typed contract. An OpenAI smoke run requires explicit owner approval and is reported separately. [Model provider check](../README.md#model-provider-check)

Milestone 3.2 uses `test_planning_context.py`, `test_planning_interpretation.py` and `integration/test_planning.py`. Unit tests cover exact and ambiguous task matches, explicit delay units, grounding, all five operation types and strict model output. Disposable PostgreSQL tests exercise contributor-to-manager review, version and audit behavior, cycle rejection, edits during execution, receipt replay and expiry, provider timeouts and refusals, revoked access, CSRF, restricted evidence, archival and manual fallback. The schema tests verify upgrade from `20261221_0006`, metadata parity, downgrade and re-upgrade on an empty receipt table, and downgrade refusal after a receipt is recorded.

Run the complete suite from `backend` against the dedicated PostgreSQL test service with `uv run --locked python -m pytest --require-postgres --cov=app --cov-report=term-missing`. Live-model testing remains pending separate approval.

The live Uvicorn and Chromium walkthrough passed against disposable PostgreSQL with the mock provider. At 390 pixels, a contributor preserved a blocker report, inspected the delay and downstream paths, and corrected a draft edit rejected by the blocker validator. Submission left the official version at 7. Manager approval advanced it to 8 and produced one applied audit event. Chrome also verified that a brief created three draft-only tasks, that a valid edit persisted, and that clarification reused a saved blocker report. [Offline planning demo](../README.md#offline-planning-demo)

Run separate evaluation experiments against the selected real model.

AI provider failure must not result in uncontrolled project mutations.

| Planned case | Expected outcome |
|---|---|
| AI-001 Provider failure after original input preservation | Both briefs and blocker reports are preserved before provider invocation. The error contains the authorized source reference. |
| AI-002 Retry and duplicate delivery | Equivalent retries reuse a source and return the same authorized outcome. Distinct retry operations reuse the original input and conflicting keys are rejected. Revoked callers receive no saved content. |
| AI-003 Manual fallback | Authorized manual task/dependency changes remain available with normal version checks while the provider is down. |

## 13. RAG testing

The Milestone 3.4 labelled comparison uses the same corpus and authenticated search API for all three retrieval modes. A separate optional PostgreSQL profile executes the true pgvector migration and lifecycle tests. Tests with fake embeddings cover indexing races, missing support, role boundaries, archival and the mock planner. The pinned real model supplies retrieval metrics. The full optional suite passed 263 tests with 95% line coverage. The standard install passed 259 tests with 93% coverage and four feature-profile skips. [Reproduction commands and results](RAG_DESIGN.md#reproducible-comparison)

Milestone 3.3 verification uses `tests/test_evidence_search.py`, `tests/integration/test_evidence.py`, `tests/integration/test_evidence_planning.py`, and the schema and browser-interface suites. Cases cover note validation, Unicode excerpts, duplicate and concurrent edits, deterministic ordering, same-workspace project boundaries, workspace isolation, malformed and oversized input, insufficient evidence, forged citations, untrusted note instructions, and material or unavailable review sources. Migration tests exercise fresh setup, upgrade from `20261221_0007` with existing version history, downgrade and re-upgrade, and `alembic check`.

The locked Linux regression run passed 252 tests with 95% application line coverage on disposable PostgreSQL 17. Ruff lint and formatting, strict mypy, dependency checks, Alembic parity, and JavaScript syntax also passed. The live Chrome workflow verified contributor ingestion, search with exact offsets, pinned draft submission, a changed note blocking approval and creation of a linked refresh while the official plan stayed at version 1. [Keyword evidence demo](../README.md#keyword-evidence-demo)

Verify:

- Document ingestion.
- Document versioning.
- Chunk generation and source offsets.
- Embedding compatibility.
- Repeatable indexing without duplicates.
- Keyword retrieval.
- Semantic retrieval when its extension is approved and enabled.
- Hybrid retrieval when enabled.
- Permission-filtered search.
- Historical source references.
- Citation validity.
- Insufficient-evidence responses.
- Re-indexing after source changes.

The retrieval evaluation dataset must follow RAG_DESIGN.md.

| Planned case | Expected outcome |
|---|---|
| EVIDENCE-001 Source access revoked | Retrieval, proposal review, approval and replay never disclose the restricted source or excerpts. |
| EVIDENCE-002 Material change or unavailable required evidence | Block approval. A material change requires a new linked proposal and fresh review. An unavailable required source blocks approval even if already cited. |
| EVIDENCE-003 Immutable version and normalized text | Original code-point ranges and citation references remain valid for authorized retained versions, including Unicode and normalization edge cases. |

## 14. AI evaluation strategy

Start with:

- 20 synthetic project notes.
- 30 labelled project questions.
- 10 held-out evaluation questions.
- Hand-labelled expected tasks and dependency relationships.
- Expected source identifiers.
- Answerable and unanswerable questions.
- Ambiguous task references.
- Unauthorized source cases.

Record:

- Dataset version.
- Model identifier.
- Embedding model.
- Prompt version.
- Retrieval configuration.
- Evaluation script version.
- Raw test results.

Do not tune prompts using held-out questions and then report those same questions as independent evaluation.

### Milestone 3.5 offline evaluation

The runner uses the existing disposable PostgreSQL fixtures and authenticated FastAPI routes. The versioned labels declare scenario inputs, synthetic project state, expected outcomes, PRD identifiers and checks. The runner produces JSON with provider and prompt identity, retrieval configuration, per-scenario outcomes, failure phases, run duration and metric summaries. Quality misses remain observable in the report. Failed guarantees and missing required fixtures fail the run. [Planning and guardrail labels](../backend/tests/fixtures/ai_evaluation_v1.json) · [Execution commands](../README.md#run-the-offline-ai-evaluation)

The full standard PostgreSQL suite passed 279 tests with 93% application line coverage and five optional-profile skips. The optional pgvector suite passed 284 tests with 95% coverage. Backend CI runs the full standard suite and the core evaluation with its existing PostgreSQL service.

| Requirements | Evaluation coverage |
|---|---|
| FR-01, FR-09 | Scope and revoked membership, fabricated IDs, versioned evidence, irrelevant results, contradictory evidence, archived source and exact Unicode offsets |
| FR-06, FR-07 | Conversational and explicit briefs, negative and paraphrased blockers, ambiguous task selection, schema and grounding checks |
| FR-08 | Expected downstream paths, independent tasks, reported delay units and circular-operation rejection |
| FR-10, FR-11 | Manager-only approval, concurrent and stale writes, linked review, idempotent application and matching audit records |
| FR-13, NFR-11 | Malformed replies, provider timeout and refusal, saved-input retry, manual fallback and rejected unsupported attributes |
| NFR-03 | Serial in-process retrieval and planning latency, including context, validation and mock generation stages |

Both profiles ran 32 tests each on Linux x86-64 with Python 3.11.18 and disposable PostgreSQL 17.12. Each included 11 labelled planning cases, eight security cases, ten guardrail cases, two workflow comparisons and one retrieval comparison. Security and guardrail cases passed. The mock returned 11/11 schema-valid responses, interpreted 7/8 blocker events as labelled and matched all outcome labels on 8/11 cases. It extracted two of four labelled task titles with no extra titles. Task resolution matched 6/7 labels, clarification recall was 3/4 and dependency paths matched 2/2 once a task was resolved. Path accuracy was 2/3 across the labelled impact cases including the unresolved paraphrase. The mock missed a conversational brief, a paraphrased blocker and the need to clarify conflicting evidence.

Of 13 checked claims and evidence links, 11 were supported. The two unsupported links came from contradictory evidence and an instruction-bearing note. Both were valid authorized source identifiers. The default mock supplied zero fabricated IDs and zero unsupported assumptions in these cases. Separate bad-output fixtures verified rejection of fabricated references, unsupported task fields and circular operations. [Three-mode retrieval and citation results](RAG_DESIGN.md#milestone-35-retrieval-extension)

The core timing sample contains 11 serial planning requests. Context construction took 9.41 / 16.18 ms p50/p95, including keyword lookup at 4.62 / 9.24 ms. Mock generation took 0.78 / 8.00 ms. Interpretation, validation and draft persistence took 13.25 / 30.85 ms. End-to-end planning took 60.42 / 143.98 ms. The mock reported 42,609 input and 1,841 output synthetic byte-based units with ₹0 API fees. Fixture setup is outside these per-request measurements. The p95 is the maximum with 11 observations. Live model quality, latency, token consumption and cost require a separately approved experiment.

#### Manual and assisted workflow sample

Both paths used equivalent projects, one required manual note and prewritten inputs. One scripted pair used an Authentication blocker and the other a Checkout blocker. Execution order was reversed for the second pair. The author timing includes draft creation through submission. The approval timing covers the manager approval request. Both routes produced the correct single operation in both cases with one of one required evidence links, zero required corrections and one manager decision each. Human participants and qualitative feedback were unavailable.

| Scenario | Manual author / approval | Assisted author / approval |
|---|---:|---:|
| Authentication blocker | 95.45 / 47.60 ms | 87.22 / 23.46 ms |
| Checkout blocker | 77.15 / 24.65 ms | 104.94 / 45.57 ms |

This is a two-pair API exercise. It covers request execution and evidence completeness. Human entry, reading, verification and decision times are outside the experiment.

#### Proposed release thresholds

Unauthorized mutations and cross-workspace evidence disclosure are release-blocking. Proposed quality objectives awaiting owner approval are at least 0.80 Recall@5 on a representative held-out corpus, at least 0.90 verified claim grounding, and retrieval p95 under one second under a documented representative workload. The small synthetic comparison is an initial baseline. The measured mock grounding rate of 0.8462 is below the proposed grounding objective. The deterministic CI profile checks authorization, application invariants and reproducibility without applying these proposed quality thresholds.

## 15. Evaluation metrics

| Metric | Calculation |
|---|---|
| Task extraction precision | Correct generated tasks divided by generated tasks |
| Task extraction recall | Expected tasks correctly generated divided by expected tasks |
| Impact precision | Correctly flagged tasks divided by all flagged tasks |
| Impact recall | Correctly flagged tasks divided by all expected affected tasks |
| Retrieval Recall@5 | Relevant sources retrieved in top five divided by expected relevant sources |
| Hit Rate@5 | Answerable queries with a relevant top-five result divided by answerable queries |
| Grounding rate | Supported claims divided by all evaluated claims |
| Citation validity | Valid authorized citations divided by all citations |
| Structured output validity | Schema-valid responses divided by evaluated responses |
| Permission leakage | Count of unauthorized retrievals or disclosures |
| Token usage | Input and output token consumption |
| Workflow cost | Provider cost per completed workflow |

Define handling for empty denominators and unanswerable questions.

Record missed dependencies, false positive risks, unsupported claims and invalid references separately.

## 16. Security testing

Mandatory scenarios:

- Unauthenticated requests to protected APIs.
- Unauthorized role operations.
- Cross-workspace resource identifier access.
- Cross-workspace keyword retrieval, and vector retrieval when the optional extension is enabled.
- Unauthorized historical document retrieval.
- Revoked memberships.
- Unauthorized approvals.
- Prompt injection inside project documents.
- Attempted use of unauthorized AI tools.
- Forged task or evidence references.
- Oversized input payloads.
- Malformed or unsupported file uploads where applicable.
- Sensitive credentials appearing in logs.
- Protected data appearing in error messages.

Use synthetic data in controlled test environments.

Any unauthorized retrieval, disclosure or mutation blocks release.

| Planned case | Expected outcome |
|---|---|
| AUTH-001 Action and resource matrix | Verify each allowed and forbidden action across managers, contributors, viewers, nonmembers and revoked members. Check project audit is manager-only and has no operational log access. |
| AUTH-002 First administrator | Authenticated workspace creation commits the workspace, active manager membership and separate grant together or rolls all back. |
| AUTH-003 Administrator delegation and last-administrator protection | A manager without the grant cannot administer. Eligible managers can receive and lose the grant. Concurrent revocation, demotion, deactivation or removal cannot leave zero active administrators. |
| AUTH-004 Membership revocation and assignment cleanup | Clear current ineligible assignments and increment each affected project once. Preserve history. Old tokens, cached content, queued work and repeat requests cannot bypass reduced permissions. |

## 17. Frontend testing

Milestone 2.5 adds `tests/integration/test_review_interface.py`. It exercises rendered FastAPI pages and the real REST actions with disposable PostgreSQL. Cases include workspace isolation and revocation, expired sessions and logout, role-specific controls, frozen comparison and evidence visibility, escaping, CSRF enforcement, duplicate approval, scoped audit filtering, rejection, linked revisions and stale refresh. Use the full PostgreSQL suite to cover transaction and concurrency guarantees. The live browser walkthrough is an additional check of the served CSS, JavaScript, keyboard interaction and responsive layout. [Demonstration workflow](../README.md#browser-review-demo)

The verified Chromium walkthrough ran against live Uvicorn with synthetic fixtures in a disposable database. It checked keyboard focus and the approval confirmation, duplicate submission prevention, a 390-pixel review layout, and five axe-core scans covering sign-in, dependency impact, desktop and mobile review, and audit history. The scans reported no violations in the selected WCAG A and AA rule sets. These results cover the tested screens and interactions.

### Component tests

Verify:

- Task tables and status badges.
- Forms and validation.
- Workspace selection.
- Dependency visualization controls.
- Evidence panels.
- Proposal differences.
- Approval dialogs.
- Loading, error and empty states.

### Interaction tests

Verify:

- Project creation.
- Task creation and updates.
- Blocker reporting.
- Proposal generation.
- Clarification selection.
- Proposal approval and rejection.
- Stale proposal refresh.
- Session expiration.
- Workspace switching.

### Accessibility tests

Verify:

- Keyboard navigation.
- Focus management.
- Accessible form labels.
- Status text alternatives.
- Appropriate color contrast.
- Responsive layouts.

Automated accessibility checks should be supplemented with manual review.

## 18. End-to-end testing

### E2E-001: Primary project workflow

1. Authenticate as a manager.
2. Select an authorized workspace.
3. Create a project.
4. Submit a project brief.
5. Generate structured tasks and dependencies.
6. Review and approve the proposal.
7. Verify that the project displays committed tasks.
8. Report an authentication blocker.
9. Verify checkout and QA impact.
10. Verify supporting evidence.
11. Approve a valid proposed change.
12. Verify project version and audit history.

### E2E-002: Viewer restrictions

Authenticate as a viewer.

Verify read-only access and rejection of direct unauthorized mutation or approval requests.

### E2E-003: Workspace isolation

Authenticate as a user of workspace Alpha.

Attempt to access workspace Beta resources and verify that protected information is not disclosed.

### E2E-004: AI provider failure

Simulate an unavailable AI provider.

Verify that the original input is preserved, the error is understandable and approved project state remains unchanged.

### E2E-005: Stale review

Open a proposal and modify the project through another authorized session.

Verify that the stale proposal cannot be approved.

## 19. Test fixtures and synthetic data

Maintain reproducible fixtures containing:

- Workspace Alpha.
- Workspace Beta.
- Manager, contributor and viewer accounts.
- Sample e-commerce project.
- Authentication task A.
- Checkout task B.
- Quality Assurance task C.
- Marketing task D.
- A → B → C dependencies.
- Sample project notes.
- Sample blocker report.
- Valid, invalid and stale proposals.
- Synthetic restricted document content.

Use predictable identifiers and repeatable fixture generation.

Test setup and cleanup must prevent state leakage between tests.

Never use real private company information for public evaluation datasets.

## 20. Performance testing

Measure:

- API response latency.
- Database query latency.
- Dependency traversal duration.
- Retrieval latency.
- AI generation latency.
- Approval transaction duration.
- Error rate.
- Concurrent request behavior.
- CPU and memory utilization where relevant.

Suggested controlled test workloads:

- 100 workspace objects.
- 1,000 workspace objects.
- 10,000 workspace objects.
- 100,000 workspace objects where feasible.

Record actual workload composition rather than treating all objects as equivalent.

Proposed retrieval target: p95 below one second under documented representative test conditions, excluding model generation.

Use controlled systems that are authorized for load testing.

Do not claim scalability based solely on synthetic test targets.

### Exploratory usability comparison

Use comparable synthetic dependency scenarios for manual investigation and Orchestrix-assisted investigation. Counterbalance task order where practical and record task completion time, correctness of affected tasks and paths, and participant feedback separately. Report sample size and limitations. This small exploratory study informs design and release thresholds remain subject to measured baselines.

## 21. Reliability and recovery testing

Test:

- Database connection failure.
- LLM provider timeout.
- Retrieval service failure.
- Transaction rollback.
- Repeated operations.
- Interrupted background jobs when introduced.
- Database backup restoration.
- Deployment rollback.
- Recovery from interrupted approval attempts.

Verify that failures do not produce inconsistent project state.

## 22. Test coverage strategy

Proposed initial goals:

- At least 80% backend line coverage.
- Comprehensive coverage of authorization, graph traversal and approval branches.
- Frontend coverage focused on critical user interactions.

Coverage is a supporting metric rather than proof of correctness.

Do not inflate coverage through meaningless tests.

Adjust targets based on implementation risk and justified exclusions.

## 23. CI testing workflow

The backend workflow runs locked dependency installation, static checks, disposable PostgreSQL setup, migration validation and the required pytest suite with a line coverage report.

The required suite discovers the Milestone 1.4 authentication, workspace authorization and concurrency tests automatically. The concurrency tests hold the workspace row lock and observe blocked requests from PostgreSQL before releasing it. They verify that two competing administrator changes preserve an active grant, and that a queued write rechecks the actor after a revocation. Migration tests upgrade seeded revision `20261220_0001`, verify retained foundation data, then downgrade and re-upgrade the new tables in disposable databases.

Milestone 1.5 uses the same integration workflow. The tests queue two versioned edits, a task edit and project archive, and an assignment and membership revocation behind a real PostgreSQL lock. They assert that stale writes cannot commit, the plan version reflects only committed mutations, and a revoked assignee leaves no live assignment. Additional cases cover transaction rollback with audit, archived reads, CSRF, scope and cursor boundaries.

Milestone 2.1 uses the same CI workflow and disposable PostgreSQL fixtures. The migration tests verify revision `20261221_0004` from a fresh database and from `20261220_0003`, with constraint failures, preserved prior rows, rollback, re-upgrade and schema parity. The graph tests cover direct and indirect cycles, long chains, diamonds and disconnected tasks. API integration tests cover reads and writes, roles, CSRF, version preconditions, reference concealment, archive behavior, graph size limits and audit. Lock-contention tests queue duplicate, opposing and distinct writes and test task archival and committed membership revocation. A losing opposing edge is retried at the latest version. Forced transaction failures verify edge, version and audit rollback together.

Milestone 2.2 unit tests verify BFS and shortest path reconstruction, stable UUID ordering, a 5,000-node chain, disconnected components, defensive cycle detection, Kahn ordering, risk classification and comparable slack. The disposable PostgreSQL tests verify role access, invalid and archived resource handling, consistent response counts, complete-path limits, safe graph and database errors, and absence of official mutations. The snapshot concurrency test pauses after loading active nodes, commits task archival in another request, then confirms that the first read still returns the prior version and complete paths. A subsequent read sees the new version and filtered graph.

Milestone 2.3 tests typed operations, combined task and dependency simulation, evidence scope, reviewed immutability, historical comparison and linked drafts. Disposable PostgreSQL tests queue draft edit versus submission, official task edit versus validation, and duplicate idempotent creation. The fixture walkthrough verifies that the proposed blocked status remains hypothetical, Checkout and Quality Assurance have explanation paths, and official task state and version are unchanged after submission.

```mermaid
flowchart TD
    Change["Complete a logical change"] --> Local["Run relevant local tests"]
    Local --> LocalPass{"Local tests pass?"}
    LocalPass -->|No| Change
    LocalPass -->|Yes| Diff["Review Git diff"]
    Diff --> Commit["Create authorized Conventional Commit"]
    Commit --> Push["Push authorized feature branch"]
    Push --> Install["GitHub Actions installs pinned dependencies"]
    Install --> Static["Run static quality checks"]
    Static --> DB["Start disposable PostgreSQL test database"]
    DB --> Migrate["Apply migrations"]
    Migrate --> Tests["Run automated tests"]
    Tests --> Reports["Generate test and coverage reports"]
    Reports --> Gate{"All mandatory checks pass?"}
    Install -->|Failure| Block["Block progression and investigate failure"]
    Static -->|Failure| Block
    DB -->|Failure| Block
    Migrate -->|Failure| Block
    Gate -->|No| Block
    Block --> Change
    Gate -->|Yes| Review["Merge eligible after review and approval"]
    Review --> Release{"Applicable release checks pass?"}
    Release -->|No| Hold["Block deployment"]
    Release -->|Yes| Deploy["Deployment eligible for approval"]
```

Deployment must require applicable successful release checks.

Review can proceed while CI runs. Merge requires all mandatory checks and the applicable approval. Start backend checks with disposable PostgreSQL in Phase 1, and add frontend CI when the frontend exists.

## 24. Regression testing

For every confirmed bug:

- Reproduce the failure.
- Add a regression test.
- Implement the correction.
- Verify related functionality.
- Document the change.
- Create an appropriate Conventional Commit.

Regression tests must remain in the automated suite.

## 25. Test result documentation

Record relevant test execution information:

- Test suite identifier.
- Date and time.
- Git commit identifier.
- Software versions.
- Environment configuration.
- Tests passed.
- Tests failed.
- Skipped tests and reasons.
- Coverage results.
- Performance workload.
- AI evaluation configuration.

Distinguish planned tests from executed tests.

Maintain actual performance measurements and AI evaluation outputs in the designated evaluation results directory.

## 26. Release test gates

Block release when:

- Mandatory functional tests fail.
- Workspace isolation fails.
- Unauthorized data enters AI context.
- Unauthorized approval succeeds.
- Duplicate proposal application occurs.
- Stale proposals overwrite current state.
- Database transactions produce inconsistent state.
- Critical security vulnerabilities remain unresolved.
- Core end-to-end workflows fail.
- Deployment smoke tests fail.

Optional feature completeness must not take priority over critical reliability and security.

## 27. Testing acceptance criteria

- Critical requirements have traceable tests.
- Dependency algorithms pass deterministic fixtures.
- APIs pass authorization and validation checks.
- Database constraints are verified.
- Approval concurrency behavior is verified.
- AI structured outputs are evaluated.
- RAG retrieval and grounding are measured.
- Frontend workflows pass relevant tests.
- Failures are reproduced and documented.
- CI checks execute successfully.
- Release decisions rely on recorded evidence.

### Requirements-to-test traceability matrix

All cases below are planned. Named cases appear in §§7, 11–13, 16 and 18. Section references identify cases without individual IDs. Semantic and hybrid retrieval cases apply when the corresponding mode is enabled.

| PRD requirement | Planned cases | Key assertions |
|---|---|---|
| FR-01 Authentication and authorization | Sections 10 and 16, E2E-002 | A valid session can access permitted resources. Missing, expired or revoked authentication and prohibited role operations are denied. |
| FR-02 Workspace management | Sections 9, 10 and 16, E2E-003 | Authorized workspace and membership changes succeed. Membership uniqueness holds, roles apply per workspace, and cross-workspace requests and stale cached access disclose no protected data. Include AUTH-002 through AUTH-004 for bootstrap, grants, last-administrator protection and revocation. |
| FR-03 Project management | Sections 9 and 10, APPROVAL-005, APPROVAL-006, E2E-001 | Permitted users can create, read, update and archive projects. Successful versioned changes increment the version and stale writes cannot overwrite newer state. Include VERSION-001 and CONC-001 using the approved versioned operation list. |
| FR-04 Task management | Sections 6, 9, 10 and 17, E2E-002 | Authorized task creation, reading, editing and archival preserve valid ownership and task fields. Invalid or forbidden writes leave stored data intact. |
| FR-05 Dependency management | GRAPH-004 through GRAPH-007, CONC-003, sections 9, 10 and 17 | Valid directed edges can be persisted and displayed. Cycles, self-dependencies, duplicates and cross-project edges are rejected without persisting an invalid edge. |
| FR-06 AI-assisted project planning | Section 12, E2E-001 | A valid brief yields structured tasks and dependencies for review. Invalid references fail validation. Generating a proposal leaves the official plan intact until approved. |
| FR-07 Blocker reporting | Sections 12 and 17, E2E-001, E2E-004 | Preserve the report and extract the task, reason and delay. Ambiguous references prompt selection, invalid references are rejected, and neither outcome changes the plan. |
| FR-08 Dependency impact analysis | GRAPH-001 through GRAPH-003, GRAPH-008, GRAPH-009, section 8, E2E-001 | Blocking A affects B and C while leaving D unaffected. A shared descendant appears once, each affected task has a valid path, and potential risk remains distinguishable from schedule impact. |
| FR-09 Evidence and document management | EVIDENCE-001 through EVIDENCE-003, sections 9, 13 and 16, E2E-003 | Source versions remain traceable. Retrieval, historical access and citations honor permissions and reject fabricated references. |
| FR-10 Proposal and approval management | APPROVAL-001 through APPROVAL-009, sections 10 and 17, E2E-005 | Review shows current and proposed values. Only an authorized manager can approve. Rejection preserves the plan, stale requests fail, retries apply at most once, and a failed write rolls back. Include REVIEW-001 through REVIEW-003 and CONC-002 for revision, retry, rollback and manual versus approval concurrency. |
| FR-11 Audit logging | Section 9, APPROVAL-001, APPROVAL-004, APPROVAL-007, APPROVAL-008, E2E-001 | Each applied proposal creates exactly one audit event with the actor, action, timestamp and proposal reference. Rejection is recorded and rolled-back application leaves no applied event. History is accessible only as permitted. |
| FR-12 Project dashboard | Sections 10 and 17, E2E-001 through E2E-003 | The dashboard reflects authorized, committed task data and provides appropriate role controls. Risks and pending proposals are clearly distinguished from committed changes. |
| FR-13 AI failure handling | AI-001 through AI-003, sections 12 and 21, E2E-004 | Timeout, invalid output and exhausted retries preserve the original input and official project state. A manual planning or review path remains available.

### Non-functional requirements traceability

| PRD requirement | Planned validation |
|---|---|
| NFR-01 Security | AUTH-001 through AUTH-004, EVIDENCE-001 and E2E-003 verify denied actions, revocation and tenant isolation. |
| NFR-02 Reliability | APPROVAL-003 through APPROVAL-005 and CONC-001 through CONC-003 verify single execution and shared concurrency rules. |
| NFR-03 Performance | §20 measures API and retrieval latency under recorded workloads. Proposed targets remain subject to baselines. |
| NFR-04 Scalability | §20 varies workspace data volume and concurrency, recording error rates and resource use. |
| NFR-05 Maintainability | §23 checks lint, formatting and types, and review verifies layer boundaries and documentation. |
| NFR-06 Explainability | GRAPH-009 and EVIDENCE-002/003 verify dependency paths and traceable evidence. |
| NFR-07 Availability | AI-001 through AI-003, E2E-004 and §21 verify usable fallback and failure containment. |
| NFR-08 Accessibility | §§17–18 verify keyboard navigation, focus, labels, contrast and responsive end-to-end workflows with automated and manual checks. |
| NFR-09 Observability | §§16, 21 and 25 verify redacted, correlated events and record monitoring evidence during failure and deployment checks. |
| NFR-10 Recoverability | §§21 and 26 verify isolated backup restoration, migration compatibility and deployment rollback before release. |
| NFR-11 AI reliability | §§12–15 evaluate schema validity, permission-filtered retrieval, grounding, citations and unsupported references. |

## 28. Open testing decisions

- Final coverage thresholds.
- Selected performance-testing tool.
- Benchmark environment.
- Expected workload and concurrency levels.
- Final AI quality thresholds.
- Evaluation budget for live model calls.
- CI execution frequency for expensive evaluations.

Finalize numerical thresholds using validated baselines and approved release requirements.

---
