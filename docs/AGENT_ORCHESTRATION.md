# Agent orchestration · Phase 4.4

## Targeted review at d3fca50

The owner accepted the original offline scope through 4.3. The review sampled the paths used by the orchestrator against the [PRD](PRD.md), [closure](PROGRESS_TRACKER.md#phase-4-closure) and [evaluation](TESTING_STRATEGY.md#milestone-35-offline-evaluation). It identified no unfinished prerequisite requiring earlier milestones to be rebuilt.

| Classification | Finding and evidence | Disposition |
|---|---|---|
| Already resolved | Phases 1–2 enforce project roles, graph validity, version locks and transactional manager approval. The approval and concurrency suites cover stale and duplicate decisions. | Keep official mutations outside the graph. |
| Already resolved | 3.2–4.3 preserve original inputs, pin excerpts, filter GitHub grants and calculate reports and paths in a consistent snapshot. | Reuse planning, intelligence, evidence and proposal services. Keep citation inspection behind fresh authorization. |
| Required for Phase 4.4 | Planning retry lookup in `app/planning/service.py` uses project and source without actor ownership. A clarification can silently use a later plan version. | Fence continuation by owner and version. Preserve deliberate new attempts after failed generation. |
| Required for Phase 4.4 | The mock missed conversational task lists, stalled work with a paraphrased task and conflicting evidence. Duplicate names already trigger clarification. | Improve conservative matching and test held-out ambiguity. Prefer an unresolved task to guessing its identity. |
| Required for Phase 4.4 | The API and UI agree on final results but expose no measured execution stages. Planning has manual recovery and question failures use an error envelope. | Add bounded request-local events without breaking exact idempotent response bodies or inventing progress. |
| Required before production release | BLK-002 remains open after two baseline metadata 404s. No real synchronization was proven. Live model quality, cost, prompt robustness and approved thresholds remain unmeasured. | Require separate authorization and redacted verification. Keep the repository private. |
| Required before production release | Manual assistive technology and touch review, concurrent load, security review, hosting and budget, retention, backups and restore objectives, monitoring, rollback and deployment verification remain open. | Resolve with the owner before release. No Phase 5 implementation here. |
| Deferred optional enhancement | Broader multilingual retrieval, semantic indexing by default, multi-turn memory and calendar projections need more evidence or requirements. | Keep keyword defaults and report only potential impact. |

## Design decision

Use the [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) in-process. One typed graph coordinates the existing HTTP operations. The selected endpoint limits capabilities before interpreting text. A question can never select a draft tool. The graph controls routing and termination while deterministic services own facts, validation and transactions.

[Full graph snapshots](https://docs.langchain.com/oss/python/langgraph/persistence) would duplicate untrusted context, introduce another authorization surface and risk persisting raw excerpts. Reconstruct a fresh execution from the existing PostgreSQL planning attempt and original version instead. Read-only requests can always restart. Never store graph internals, trace history, credentials or hidden reasoning. Keep request and execution telemetry separate from immutable business records.

## Execution contract

FastAPI authenticates the session, enforces CSRF for writes and parses a typed request. [The adapter](../backend/app/api/workflows.py) supplies the actor, database session, access checks and one command through LangGraph runtime context. [The compiled graph](../backend/app/agents/workflow.py) has no global user state. Its typed state carries the route and, only on relevant paths, a prepared run, classified intent, structured output, safe failure or final result. Termination is complete, clarification or recovery.

```mermaid
flowchart TD
    S[Authenticated request] --> D{Dispatch}
    D -->|Report| R[Calculate authorized report]
    D -->|Question| Q[Interpret bounded intent]
    Q -->|Source-capable| E[Check evidence access]
    E --> A[Answer from authorized snapshot]
    Q -->|Activity, reviews or unclear| A
    Q -->|Provider failure| F[Recovery]
    D -->|Brief or blocker| P[Reserve or resume]
    P -->|New attempt| G[Offline interpretation]
    G --> V[Reauthorize and validate under lock]
    P -->|Retrieval error| V
    P -->|Existing receipt| O{Outcome}
    V --> O
    A --> O
    O -->|Ambiguous| C[Clarify]
    O -->|Failure| F
    O -->|Success| T[Answer, analysis or draft]
    R --> X[End]
    C --> X
    F --> X
    T --> X
```

### Tool registry

The graph binds functions at compile time. Inputs never supply callable names. The [event vocabulary](../backend/app/agents/events.py) also covers deterministic operations nested inside existing transactions. Splitting these into separate database snapshots would introduce consistency errors.

| Tools | Trusted input and output | Authority |
|---|---|---|
| `route`, `access` | Validated Plan or Read command and server identity → operation and scoped permission check | API dependencies and current project policy |
| `reserve`, `resume`, `replay` | Brief or blocker request, key and original version on retry → PreparedRun or Outcome | Planning service and PostgreSQL receipts |
| `context`, `resolve`, `impact` | Authorized graph, selected UUID or title → candidates, reachable tasks and paths | Planning context, dependency and impact services |
| `evidence`, `search`, `github` | Scoped query → allowed version matches, bounded excerpts and provenance | Keyword retrieval by default, optional existing search modes and verified issue citations |
| `planner`, `validate` | PreparedRun → BriefOutput or BlockerOutput → PlanningResult or safe error | Offline provider, quote and reference checks, existing transactional draft staging |
| `question`, `answer`, `report` | Question → validated Intent → Answer, or authorized project → Report | Mock classification and deterministic repeatable-read calculations |
| `clarify`, `recover` | Ambiguity or classified failure → stop and return the existing result or error | No automatic retry or decision |

Answer text and counts are calculated by the backend. The mock only interprets. A retrieved match can contradict a report. The planner flags explicit recovery wording for the same task and requests review. This conservative heuristic can overmatch an unrelated recovery in the same excerpt. It cannot establish truth or infer dates. No tool submits, approves, applies, synchronizes, executes arbitrary code, runs caller-supplied SQL or fetches arbitrary URLs.

### Checkpoints, isolation and recovery

1. Project authorization and the existing workspace/project lock protect reservation. A scoped idempotency key and canonical fingerprint distinguish replay, conflict and new work. Store the exact original document version before generation. Release the transaction before model work.
2. Validate against the current session, role, plan version and source permissions. Commit the draft and receipt together. Approval stays in the existing manager-only transaction with version, evidence and audit checks.
3. On lost delivery, replay the identical request and key. An unfinished attempt is fenced for two minutes. Expiry records a safe failure on demand. Only the original actor can resume using the source ID and a new key. A stale clarification requires fresh input. A deliberate restart of a failed generation rebuilds context at the then-current version. A completed draft cannot be regenerated by retry.
4. Bound each source to eight attempts including the initial call. The acyclic graph has a ten-step recursion limit and a 75-second deadline. Planning and question interpretation have 45- and 15-second ceilings. Workflow transactions set local PostgreSQL lock and statement timeouts of five and ten seconds. Cancellation waits for an in-flight synchronous worker to release the session safely, so wall time can exceed the deadline. Treat a timeout during commit as uncertain.
5. Discard graph state and event collection after the request. No new table or cleanup job. Existing original versions and receipts remain for provenance and replay. Global retention and erasure policy remain owner decisions. Reopening an input retrieves the saved source under current permissions. It cannot reconstruct previous timings.

The [HTTP contract](API_CONTRACT.md#workflow-execution-44) keeps request-local events separate from response bodies. Planning and Intelligence render these in start order using native keyboard disclosures. Only current results expose source links, and opening a citation checks access again. Timings are server measurements, not progress indicators. No intermediate reasoning is shown.

### Deployment implications

Sync the Python 3.11 lockfile with `uv sync --locked`. The open-source package includes transitive SDKs. The graph disables ambient tracing and requires no account, key, service or new infrastructure. Preserve the same-origin proxy and the optional workflow header. If a proxy strips it, the core result still works. Allow for cancellation cleanup in server deadlines. No migration, release, live credential verification or deployment is part of this milestone.

## Three-minute offline demonstration

Follow the [isolated PowerShell startup instructions](GITHUB_IMPORT.md#local-demo-with-no-github-account) using disposable PostgreSQL and the synthetic manager. Do not set live credentials. Select **Workspace Alpha → Sample E-commerce**.

1. In **Planning**, choose **Blocker report** and enter “Authentication and Checkout are stalled because the sandbox is offline.” Submit, open **Task lookup** and inspect the two candidates.
2. Select **Authentication** and retry the saved input. Inspect **Dependency analysis**, the paths to Checkout and Quality Assurance, and the draft. The official version and statuses stay unchanged. Open proposal review without approving.
3. In **Intelligence**, ask “What depends on Authentication?” Expand **Selected task paths**. Compare the paths and total with the graph. Open **Project report execution** to compare the deterministic report with the mock-classified question. A project without matching notes can still answer from its graph.
4. For issue evidence, follow the [synthetic synchronization walkthrough](PROJECT_INTELLIGENCE.md#try-it-locally). For provider failure and manual recovery, run the tests below without changing real provider configuration. Stop the disposable setup using its documented cleanup steps.

[Resumed blocker](agents/resume.png) · [Desktop question](agents/desktop-paper.png) · [Tablet graphite](agents/tablet-graphite.png) · [Mobile question](agents/mobile-paper.png)

## Verification and limitations

Run in the configured testing environment from the repository root. Browser tests require the test API with registration enabled and the trusted loopback origin documented in [Frontend CI](../.github/workflows/frontend-ci.yml).

```powershell
Set-Location backend
uv run --no-sync python -m pytest --require-postgres -qs tests/integration/test_agent_workflow.py
uv run --no-sync python -m tests.evaluation.runner --profile core --output test-results/agent-core.json
Set-Location ../frontend
$env:ORCHESTRIX_E2E_LIVE = "1"
$env:ORCHESTRIX_E2E_PRODUCTION = "1"
npm.cmd run build
npm.cmd run test:e2e -- live-planning.pw.ts intelligence.pw.ts planning-recovery.pw.ts
```

The unchanged synthetic v1 benchmark was run before and after the interpretation changes. The held-out workflow tests independently observe compiled graph calls, selected tools, permission denial, exact replay, recovery and unchanged official state. These are small English fixtures. No live accuracy or throughput estimate follows from them.

| Offline measure | Before | Phase 4.4 |
|---|---:|---:|
| Planning cases matching every outcome label | 8/11 | 10/11 |
| Blocker event classification | 7/8 | 8/8 |
| Required clarifications identified | 3/4 | 4/4 |
| Requested task titles extracted | 2/4 | 4/4 |
| Correct task identity | 6/7 | 6/7 |
| Correct path cases including unresolved input | 2/3 | 2/3 |
| Question intent, facts and grounding, each | 6/6 | 6/6 |
| Unsupported evidence links | 2 | 2 |
| Security failures | 0 | 0 |

The conversational brief and conflicting-evidence outcomes improved. “Signing in” is still an unconfirmed alias for Authentication. The provider recognizes the stalled event but the backend requests a task choice. Two retrieved fixture versions did not support the blocker claim according to the labels, one recovery report and one instruction-bearing note. The mock returned zero fabricated references. Grounding passed for 13 of 15 scored claims. Matching a title does not verify a claim. Inspect the excerpts.

The 11 in-process planning requests measured 93.105 ms p50 and 259.295 ms p95 before the change and 102.444 ms p50 and 151.227 ms p95 in the final run. Different background activity and a small sample make these observations unsuitable for a speed claim.

The local PostgreSQL workflow suite emitted 11 measured executions across reports, questions, planning, replay, clarification and failure. Nearest-rank p50 was 61.018 ms and p95 was 271.151 ms, also the maximum. Nested median times were 5.343 ms for graph context (10 calls), 0.178 ms for impact (7), 3.700 ms for evidence (9), 1.512 ms for mock planning (7) and 26.111 ms for validation (7). These durations overlap and exclude browser and transport time. See the [tracker](PROGRESS_TRACKER.md#milestone-44--agentic-orchestration) for regression and delivery evidence.
