# Orchestrix AI — Frontend Implementation Plan

The owner approved Concept B as the primary direction. This sequence preserves the existing FastAPI, PostgreSQL and Jinja review workflow during the transition.

1. **3.6-B shell.** Establish the pinned stack, tokens, primitives, project/workspace navigation, inspection pane, same-origin read client and session boundary. Read real session and navigation data. Keep existing sign-in and review actions in `/app`. Validate light and dark, responsive layouts, keyboard and reduced motion.
2. **Later authentication and workspace work.** Connect approved session/CSRF flows and membership administration. Separate permission to manage workspace membership from task-write permission. Confirm an eligible-assignee contract before adding an assignee picker.
3. **Later committed project work.** Connect project dashboard and filtered tasks. Require the expected project version for official writes. Verify conflict recovery.
4. **Later impact.** Render the server graph with React Flow and a keyboard-accessible path list. Resolve the documented [risk route discrepancy](API_CONTRACT.md#15-dashboard-and-reporting-endpoints) before adding aggregate risk. Use the existing per-task impact route for explicit task exploration.
5. **Later planning and review.** Connect versioned text evidence, saved input, clarification, safe retry, manual fallback, immutable proposal review and manager audit. Keep keyword retrieval and the mock provider as defaults.
6. **Later integrated verification.** Run frontend CI and disposable PostgreSQL end-to-end workflows, including concurrent edits, roles, restricted evidence and failure recovery.

Each later increment requires separate authorization.
