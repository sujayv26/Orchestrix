# Orchestrix AI — Frontend Implementation Plan

The owner approved Concept B as the primary direction. This sequence preserves the existing FastAPI, PostgreSQL and Jinja review workflow during the transition.

1. **3.6-B shell.** Establish the pinned stack, tokens, primitives, project/workspace navigation, inspection pane, same-origin read client and session boundary. Read real session and navigation data. Keep existing sign-in and review actions in `/app`. Validate light and dark, responsive layouts, keyboard and reduced motion.
2. **3.6-C1 authentication and workspaces.** Use native React forms with FastAPI's cookie session and a fresh CSRF token for each write. Scope confidential reads to the actor and workspace, and remove them on logout, expiry, or a scope change. Workspace administration uses the existing manager-plus-grant policy.
3. **3.6-C2 committed project work.** Read task counts, recently added tasks, pending proposals and permitted project activity from the existing API. Use server task filters, sorting, and cursor pagination. The task editor sends the version of its starting snapshot and updates only changed fields. If the plan advances, refresh, show the current committed values and retain the user's changed fields for explicit retry. The scoped assignee lookup uses the same active manager/contributor policy as assignment.
4. **3.6-D1 dependency explorer.** Render the official graph in the React Flow canvas and provide a paginated relationship list and keyboard-accessible impact paths. Use the per-task impact API for downstream classifications and explanations. Require explicit refresh and retry after a version conflict.
5. **Later planning and review.** Connect versioned text evidence, saved input, clarification, safe retry, manual fallback, immutable proposal review and manager audit. Keep keyword retrieval and the mock provider as defaults.
6. **Later integrated verification.** Run frontend CI and disposable PostgreSQL end-to-end workflows, including concurrent edits, roles, restricted evidence and failure recovery.

Milestone 3.6-E and subsequent increments require separate authorization.
