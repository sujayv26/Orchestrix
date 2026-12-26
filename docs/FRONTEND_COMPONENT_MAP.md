# Orchestrix AI — Frontend Component Map

| Surface | Implementation |
|---|---|
| Masthead, sidebar, project tabs and context | React Router links and landmarks, Lucide icons, responsive shadcn/Radix sheets. The same workspace data powers desktop and mobile menus. |
| Primitives | Local shadcn-style button, input, dialog, sheet, tooltip, status badge and state components. Use Slot for link buttons and native elements for keyboard controls. |
| Session and API | Central same-origin JSON reader, explicit contract decoding, TanStack Query session and authorized navigation. Keep user data ephemeral in memory. |
| Task and project work | Future semantic data table and filters. Use the existing read and mutation contracts and preserve version checks. |
| Dependency exploration | Future React Flow graph, task inspector and equivalent ordered path list. The deterministic API owns paths and risk. |
| Planning and evidence | Future labelled forms, source version and excerpt viewer, validation states and saved-input retry. |
| Proposal review | Future operation diff and explicit manager decision dialog, with reviewed-version checks and server-backed receipts. |
| Command palette and charts | Re-evaluate once navigation and measured dashboard needs justify them. |

Use class merging and shared semantic styles rather than duplicating interactivity and theme classes. A generic primitive should have a narrowly defined behavior and receive meaningful labels from its caller.
