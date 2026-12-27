# Orchestrix AI — Frontend Implementation Plan

The owner approved Concept B as the primary direction. This sequence preserves the existing FastAPI, PostgreSQL and Jinja review workflow during the transition.

1. **3.6-B shell.** Establish the pinned stack, tokens, primitives, project/workspace navigation, inspection pane, same-origin read client and session boundary. Read real session and navigation data. Keep existing sign-in and review actions in `/app`. Validate light and dark, responsive layouts, keyboard and reduced motion.
2. **3.6-C1 authentication and workspaces.** Use native React forms with FastAPI's cookie session and a fresh CSRF token for each write. Scope confidential reads to the actor and workspace, and remove them on logout, expiry, or a scope change. Workspace administration uses the existing manager-plus-grant policy.
3. **3.6-C2 committed project work.** Read task counts, recently added tasks, pending proposals and permitted project activity from the existing API. Use server task filters, sorting, and cursor pagination. The task editor sends the version of its starting snapshot and updates only changed fields. If the plan advances, refresh, show the current committed values and retain the user's changed fields for explicit retry. The scoped assignee lookup uses the same active manager/contributor policy as assignment.
4. **3.6-D1 dependency explorer.** Render the official graph in the React Flow canvas and provide a paginated relationship list and keyboard-accessible impact paths. Use the per-task impact API for downstream classifications and explanations. Require explicit refresh and retry after a version conflict.
5. **3.6-D2 evidence workspace.** Connect project note ingestion, search, immutable versions and original-text inspection. Discover optional indexing and retrieval modes from the authorized project capability endpoint.
6. **3.6-D3 planning studio.** Connect saved input, clarification, safe retry and manual fallback. Keep keyword retrieval and the mock provider as defaults.
7. **3.6-E1 native proposal review.** Integrate the authorized queue, structured drafts, validation and submission, and the frozen comparison with pinned evidence. Retain `/app` as a fallback.
8. **3.6-E2 decisions and audit.** Add explicit human confirmation and use the existing transactional decision receipt, project-version header and manager-only audit endpoints.
9. **3.6-F integrated verification.** Review the approved desktop and mobile layouts, refine scoped proposal and audit filters, and verify the full contributor-to-manager workflow. Run the production build in Chromium, Firefox and WebKit against disposable PostgreSQL. Use keyword retrieval and the mock planner in mandatory CI. Verify local BGE and pgvector in a separate profile.

See the [Phase 3 acceptance matrix](PHASE_3_ACCEPTANCE.md) for the implementation references, evidence and remaining decisions.
