# Orchestrix — Frontend UI and UX Specification

## Shell

Use the Royal Orbit wordmark on the desktop rail and the emblem in compact navigation. Group Work, Changes and History by permitted routes. The breadcrumb opens a paginated project switcher. The Account dialog includes role, plan version, theme and sign-out controls. Keep touch navigation, keyboard focus containment and return.

Use the server's session and resource reads. Distinguish checking, signed out, expired, unavailable and signed-in states. Clear scoped query data on session loss and account change, and clear the old project scope on workspace change. A selected resource gives context only after an authorized response. Use the native sign-in form to resume the current location on expiration. Show workspace settings and membership actions only for a confirmed administrator. Use the project’s Proposals section for review. Keep the sign-in screen and workspace navigation free of alternate application links.

## Intelligence

Show the official plan version and snapshot time separately from issue sync time. Use a labelled status distribution and textual dependency paths with links to tasks and the focused explorer. Keep review counts distinct from official work and hide restricted activity. Show the submitted question, offline interpretation label, structured outcome and related sources. The citation drawer rechecks access, highlights the pinned text and restores keyboard focus on close. Refreshing the report starts a new read.

## Project overview and tasks

The overview uses the authorized project dashboard for unarchived task counts. Pair the distribution bar with linked status labels and counts. Show recently added tasks, up to three proposals awaiting review for managers and contributors, and recent audit activity for managers. Link pending proposals to the native studio.

The task table uses server search, filters, sorting and cursor pagination. On narrow screens, show the task title and status in the table and keep priority, assignee and schedule in the inspection drawer. Use text and icons for statuses. On opening and closing a drawer, move focus inside and return it to the initiating task, or the work list heading when the task row is unavailable. Respect reduced motion.

Lock the expected plan version to the editor's starting snapshot. If a version conflict occurs, retain the draft and block another write until the user refreshes. Show the newer committed fields, keep edits, and require explicit save or archive confirmation. Use the task-writer assignee lookup for selection. A viewer sees whether a task is assigned without querying member names.

## Dependency explorer

The dependency canvas and inspector adapt the Systems Observatory graph composition to the approved paper and graphite shell. Arrows point from prerequisite to dependent. Long teal dashes identify upstream links. Violet marks selection and shorter dashes indicate downstream paths. Expanding a path isolates the server-returned route. Connected bands reflect only stored edges. Automatic framing keeps 16 px titles at or above 14.08 CSS px. Fit centers the focused task when present and observes the same floor. For a wider overview zoom out manually or use the minimap. Drag the grip for a temporary arrangement and use Reset graph to restore automatic layout. The List view includes independent tasks. Committed task status, potential downstream impact and schedule assessment have separate labels.

On phones the task list opens by default unless a task is deep-linked. Selecting a task brings its inspector above the graph on narrow screens. On desktop it opens beside the graph. Follow direct prerequisite and downstream controls without leaving Dependencies. The inspector withholds details when plan versions differ. Official status stays separate from potential effects. The API does not assess schedule delay.

Only authorized roles can look up assignee names. The project evidence action searches the selected title on demand and links up to three keyword matches to exact source versions. A match is not a verified task citation. Manager activity shows up to three matching records among the latest 20 project events. The task drawer links back to impact.

The Relationships view lists stored dependencies with cursor pagination. Large in-limit graphs use a focused neighborhood. If the graph API rejects the project size, the Relationships view remains available. Archived projects have a read-only graph and no impact analysis.

## Evidence workspace

In the GitHub workspace, separate initial import from manual synchronization. Show the last confirmed receipt, a retry for failures and the latest saved state alongside expandable snapshot history. Use only authorized actions and server counts.

In Evidence, search all eligible sources or filter by project notes or GitHub issues. Display repository, issue number, state and source time for issue results. Inspect the exact returned source version in a drawer. Planning and proposal review use the same pinned version and distinguish it from the external link. Show current and historical versions separately. Render matched excerpts against the original text using Unicode code-point offsets and preserve whitespace. A missing or archived note or version opens an unavailable state with no source text.

Managers and contributors create notes and append immutable versions. Managers archive notes with confirmation. Index the current version only when the project capability response permits it. Keyword is the default even when semantic and hybrid modes are available. Label search results with the actual response mode.

## Planning studio

The input column holds the project brief or blocker report, selectable current notes and the preserved original. The context and evidence column links to the dependency explorer and the exact authorized source versions. The results continue in the main column with proposed operations, deterministic validation and an editable preview and a direct proposal link. On small screens the sections follow the same reading order.

During requests, show an honest pending state. Keep the original brief or report available by its authorized source ID on clarification or recoverable failure. Let users choose a candidate task, specify a delay with a unit, retry the saved original, or create a manual draft. A timeout or uncertain network response reuses the same idempotency key for the same request. A deliberate retry after a definitive failure uses a fresh key.

## Proposal Review Studio

The project review queue uses the authorized cursor and lifecycle filters. Search applies to the loaded page set. The selected revision has a stable project URL, author, base version and official plan version. Desktop shows the queue, proposal reading column and pinned evidence panel. Small screens use a separate queue and stacked comparison. Selecting a proposal focuses its heading. Escape closes the evidence drawer and restores focus to the source control.

Draft editing uses labelled task and dependency operations with explicit field selection for updates. Validation results reference operation numbers. Submission freezes the server comparison and evidence. Before and proposed values identify additions, removals and modifications. Use the server's exact potential-impact paths and show the historical version for reviewed comparisons. Original inputs and cited document versions use authorized reads. Never substitute the current version for a pin.

Managers open a decision dialog from the frozen comparison. Approval requires an explicit checkbox and button, a reviewed plan version and a count of each operation type. Rejection and requests for changes require a reason. Show pending status while the server decides. An interrupted response can be confirmed again with the same proposal, reviewed version and decision. The success announcement and version transition use the confirmed receipt. Link to the first updated task that remains active, its dependency view and the authorized filtered ledger with the returned event expanded. For changes without an updated task, use the official tasks and graph views. A stale proposal or materially changed required evidence leads to a linked draft for validation and fresh review.

## Project audit history

Managers can read a dated, expandable activity ledger. Filter by action, actor, proposal or inclusive UTC dates and load more with the server cursor. Expanded events show public before-and-after fields, recorded plan versions, operation details and a link to the proposal. Use the existing project audit endpoint and keep workspace security logs outside this view.
