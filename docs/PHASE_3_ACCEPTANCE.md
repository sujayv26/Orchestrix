# Phase 3 acceptance

Milestone 3.6-F verifies the Intelligence Workspace against the approved offline MVP. The core profile uses the mock planner, permission-filtered keyword retrieval and disposable PostgreSQL. The separate semantic profile uses local BGE-small ONNX embeddings and pgvector.

## Requirement matrix

| Requirement | Implementation | Acceptance evidence | Limits and remaining decisions |
|---|---|---|---|
| 3.1 and FR-06 — provider boundary and structured output | [LLM contracts and service](../backend/app/llm), [versioned planning adapter](../backend/app/planning/provider.py) | [Provider and output tests](../backend/tests/test_llm.py), [deterministic evaluation](TESTING_STRATEGY.md#milestone-35-offline-evaluation) | Live provider, model, budget and representative live evaluation require approval. |
| 3.2 and FR-06/07 — briefs, blockers, clarification and validation | [Planning service](../backend/app/planning/service.py), [Planning Studio](../frontend/src/components/planning-studio.tsx) | [Planning integration](../backend/tests/integration/test_planning.py), [browser planning](../frontend/e2e/live-planning.pw.ts), [integrated approval](../frontend/e2e/live-proposal-review.pw.ts) | The deterministic fixture recognizes a limited set of phrases. Delay values retain their supplied units. Schedule delay stays unassessed when required data is unavailable. |
| FR-05/08 and NFR-06 — directed dependencies and explainable impact | [Dependency services](../backend/app/plans), [graph and ordered explanations](../frontend/src/components/dependency-explorer.tsx) | [Graph rules](../backend/tests/test_dependency_graph.py), [live graph and versioning](../frontend/e2e/live-dependencies.pw.ts), [oversized graph fallback](../frontend/e2e/dependency-limit.pw.ts) | Large graphs use a focused canvas and a paginated relationship list. Paths describe reachability and potential impact. |
| 3.3 and FR-09 — immutable, authorized supporting evidence | [Evidence API and retrieval](../backend/app/evidence), [original-text inspection](../frontend/src/components/evidence-original.tsx) | [Evidence-to-approval integration](../backend/tests/integration/test_evidence_planning.py), [browser ingestion, search and offsets](../frontend/e2e/live-evidence.pw.ts), [stale and archived evidence](../frontend/e2e/live-manager-review.pw.ts) | Plain-text project notes are supported. Document visibility inherits current project access. |
| 3.4 — optional semantic and hybrid retrieval | [Semantic migration track](../backend/migrations/semantic), [scoped retrieval](../backend/app/evidence), [optional database](../compose.semantic.yaml) | [Semantic lifecycle tests](../backend/tests/integration/test_semantic_retrieval.py) and [labelled comparisons](RAG_DESIGN.md#reproducible-comparison) | Optional profile. Reported quality comes from synthetic English examples. |
| 3.5 and NFR-03/11 — quality measurements and guardrails | [Versioned evaluation sources](../backend/tests/evaluation), [evaluation methodology](TESTING_STRATEGY.md#milestone-35-offline-evaluation) | Core and optional reports measure retrieval, output validity, grounding, scope, latency and fixture behavior. | Held-out data, live-provider cost and representative latency remain open. Proposed numerical objectives await approval. |
| 3.5 and FR-13 — provider failure and recovery | [Saved input and provider failure handling](../backend/app/planning/service.py), [manual draft and retry](../frontend/src/components/planning-studio.tsx) | [Injected backend failures](../backend/tests/integration/test_planning.py), [controlled browser failure responses](../frontend/e2e/planning-recovery.pw.ts) | Browser failure fixtures exercise the rendered recovery states. |
| 3.6 and FR-01/02, NFR-01 — authentication, administration and isolation | [Session query boundary](../frontend/src/lib/queries.ts), [workspace settings](../frontend/src/components/workspace-settings.tsx), [server security decisions](SECURITY.md) | [Session and workspace browser tests](../frontend/e2e/live-workspaces.pw.ts), [revocation and cross-workspace checks](../frontend/e2e/live-manager-review.pw.ts), [workspaces integration](../backend/tests/integration/test_workspaces.py) | An active workspace administrator grant remains separate from the manager role. Adding a member requires an existing account UUID. |
| 3.6 and FR-03/04/12 — committed project and task workflows | [Project overview](../frontend/src/components/project-dashboard.tsx), [task work list](../frontend/src/components/task-worklist.tsx), [server project routes](../backend/app/api/plan_routes.py) | [Role-aware dashboard, filtering and optimistic concurrency in the browser](../frontend/e2e/live-project.pw.ts), [server project lifecycle](../backend/tests/integration/test_projects.py) | React opens and browses authorized projects. The API owns project creation, metadata updates and archival. |
| FR-10 and NFR-02 — human decisions and safe application | [Review Studio](../frontend/src/components/proposal-studio.tsx), [manager decisions](../frontend/src/components/manager-decision.tsx), [server approval logic](../backend/app/proposals) | [Full browser workflow and lost-response retry](../frontend/e2e/live-proposal-review.pw.ts), [rejection, changes, stale state and role revocation](../frontend/e2e/live-manager-review.pw.ts), [atomic approval and concurrency](../backend/tests/integration/test_approval.py) | Queue search covers loaded pages of the selected lifecycle state. |
| FR-11 — scoped and attributable audit history | [Manager audit timeline](../frontend/src/components/project-audit.tsx), [server audit filters](../backend/app/plans/audit.py) | [Browser verifies exactly one applied event and one version increment](../frontend/e2e/live-proposal-review.pw.ts) | Current eligible actor names depend on the existing scoped lookup. Historical IDs remain filterable. |
| NFR-05/07/08 — maintainability, recovery and accessible UI | [Frontend design system](FRONTEND_DESIGN_SYSTEM.md), [browser accessibility coverage](../frontend/e2e/live-visual-qa.pw.ts), [frontend CI](../.github/workflows/frontend-ci.yml) | [Visual QA, browser and audit scope](VISUAL_QA_CHECKLIST.md) | WCAG 2.2 AA is an assessment target. Browser and automated checks cover representative states. |
| NFR-04/09/10 — realistic capacity, monitoring and recovery | [Deployment strategy](DEPLOYMENT.md), [backend operational endpoints](../backend/app/api/operational.py) | Local readiness, disposable migrations and synthetic test fixtures verify the development environment. | Production-scale load, monitoring, backups, restoration, rollback and deployment require their own verification. |

## Frontend performance

The [measurement script](../frontend/scripts/measure-frontend.mjs) compared production Vite previews of baseline `c8a2a10` and the measured 3.6-F refinement at `c3bdc98` in consecutive runs. It launched headless Chromium 161.0.8219.4 at 1440 × 900 on the same Windows host with Node.js 26.13.1. Each scenario ran seven times with a fresh browser context and intercepted API responses. The graph fixture has 400 synthetic tasks and 399 edges. Readiness is navigation to a visible sign-in button or task selector. Graph response time includes Playwright selection and observation of the first highlighted edge. Layout shift excludes recent-input entries. Timings are medians and include automation wait overhead.

Run `npm.cmd run build`, then `npm.cmd run preview -- --port 5179` in `frontend`. In a second terminal, run `node scripts/measure-frontend.mjs`. To compare a clean baseline build, use the same script with the baseline preview and set `ORCHESTRIX_MEASURE_ORIGIN` if the server uses another loopback port.

| Observation | Baseline | 3.6-F refinement |
|---|---:|---:|
| Sign-in JavaScript transferred | 152,232 bytes | 145,397 bytes |
| Focused graph JavaScript transferred | 242,135 bytes | 236,372 bytes |
| Sign-in readiness | 319 ms | 315 ms |
| Graph selector readiness | 1,096 ms | 1,078 ms |
| Task selection to highlighted edge | 906 ms | 897 ms |
| Layout shift, sign-in | 0.0001 | 0.0001 |
| Layout shift, focused graph | 0.0143 | 0.0184 |
| Graph DOM nodes | 60 | 60 |
| Requests, sign-in / focused graph | 1 / 5 | 1 / 5 |
| Font resources on each route | 2 | 2 |

The Vite entry bundle fell from 487.31 kB to 458.71 kB before compression. Its build-time gzip estimate went from 153.84 kB to 146.86 kB. Vite emitted separate workspace administration, overview and task work-list chunks. React Flow and its CSS load with the graph canvas. Selecting an explanation path avoids recomputing the focused graph layout, and motion follows the selected path. The signed-out and graph routes transferred 4.5% and 2.4% less JavaScript respectively. Timing ranges overlapped, so these samples establish a payload reduction. Focused-graph layout shift increased by 0.0041 despite the reserved loading canvas.

The tested loads issued one request per API path. Scoped TanStack Query keys and server revalidation retain their existing session, invalidation and freshness rules. The self-hosted Geist and JetBrains Mono Latin subsets were the two requested font resources. Other subsets remain available for international characters.

## Known limitations

- Queue search matches loaded proposals for the chosen lifecycle state. **Load more proposals** adds the next authorized page.
- Audit can name current eligible actors exposed by the authorized lookup. Historical or unavailable actors remain selectable by ID through the filter or their audit event.
- Vite reports `MODULE_LEVEL_DIRECTIVE` for the locked `react-compiler-runtime@1.0.0` dependency in React Flow. The build emits the graph bundle. Resolve the warning through a compatible upstream release.
- A keyboard command palette would duplicate the current project destinations and work-list controls in the approved MVP. Keyboard access uses the existing navigation and skip link.

## Verification results

| Suite | Result |
|---|---|
| Frontend lint, formatting, TypeScript and production build | Passed. Vite emitted the production assets. |
| Frontend Vitest | 30 passed across 11 files. Frontend coverage is recorded by scenario. Line coverage was collected for the backend suites. |
| Standard backend regression | 281 passed and 5 optional semantic cases skipped, with 93% application line coverage. Ruff, mypy and locked dependency checks passed. |
| Optional semantic backend regression | 286 passed with 95% application line coverage on disposable pgvector with the pinned local BGE model. |
| Core and optional deterministic evaluations | 32 passed in each profile, with zero security failures. The offline planner matched 8 of 11 planning labels and grounded 11 of 13 claims in each profile. |
| Integrated browser approval | Chromium, Firefox and WebKit verified the authorized task update, one version increment and one applied event after an interrupted response and retry. |
| Complete browser regression | 48 distinct browser cases passed across the initial run and focused reruns. Each engine ran 16 cases. The targeted reruns covered the synchronized approval journey and the final visual checks. |
| Accessibility and responsive layout | All three engines passed the two-theme, six-width sweep and keyboard and touch assertions. Chromium ran 24 axe scans with zero automatic violations. Check the [manual QA scope](VISUAL_QA_CHECKLIST.md#milestone-36-f-verification-and-gallery) for the items axe could not resolve. |
| Hosted verification | Frontend CI exercises the same production browser matrix. The review branch includes backend changes from 3.6-C through 3.6-E, so both workflows apply to the pull request. |

The approved offline core is ready for pull-request review. The separate semantic profile passed its local validation. The remaining release decisions concern production operation, representative model quality and dedicated assistive-technology testing.

## Release decisions

- Review the complete frontend branch and its exact-head checks before deciding whether to merge.
- Calibrate quality and performance objectives with an approved workload and a held-out dataset. Obtain separate approval for a live provider, model, operating budget and usage limits.
- Phase 4 integrations and reporting remain optional. After frontend review, the next recommended development phase is owner-approved Phase 5 release engineering and isolated staging validation.
