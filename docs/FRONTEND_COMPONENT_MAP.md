# Orchestrix — Frontend Component Map

| Surface | Implementation |
|---|---|
| Masthead, sidebar, project tabs and context | React Router links and landmarks, Lucide icons, responsive shadcn/Radix sheets. The same workspace data powers desktop and mobile menus. |
| Primitives | Local shadcn-style button, input, dialog, sheet, tooltip, status badge and state components. Use Slot for link buttons and native elements for keyboard controls. |
| Session and API | Central same-origin JSON reader, explicit contract decoding, TanStack Query session and authorized navigation. Keep user data ephemeral in memory. |
| Task and project work | Role-aware overview, server-filtered task table, and task sheet. Official edits carry the committed version precondition. Project lifecycle operations are available through the API. |
| Dependency exploration | Lazy React Flow canvas, task selection, relationship list and ordered impact paths. The deterministic API owns paths and risk. |
| Intelligence | Lazy project report, question form, labelled dependency paths and accessible citation drawer. Reuses exact evidence inspection, task routes and focused graph navigation. |
| ExecutionTimeline | Shared by Planning and Intelligence. Validates request-local telemetry in `lib/workflow.ts`. Native disclosures show measured tool activity. Source links stay with the authorized result. |
| GitHub workspace | Grant-aware connection actions, import and sync receipts, retries, state filter and version history drawer. |
| Planning and evidence | Source filters, note and GitHub provenance, immutable version viewer, exact excerpt highlights, draft citations, validation states and saved-input retry. |
| Proposal review | Server-filtered lifecycle queue, search over loaded pages, frozen operation diff, pinned evidence drawer and an explicit manager decision dialog with server-backed receipts. |
| Project audit | Manager-only timeline and server filters. The actor selector uses names available to the authorized project, with an ID entry for historical actors. |

Use class merging and shared semantic styles rather than duplicating interactivity and theme classes. A generic primitive should have a narrowly defined behavior and receive meaningful labels from its caller.
