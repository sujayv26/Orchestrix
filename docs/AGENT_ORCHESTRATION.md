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

Acceptance requires real graph execution, grounded results, safe retries, no unauthorized reads or official writes, preserved human decisions and a responsive execution view backed by actual events. The offline comparison uses unchanged v1 fixtures plus separate scenarios.
