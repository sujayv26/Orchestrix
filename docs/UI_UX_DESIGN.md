# Orchestrix AI — UI/UX Design Specification

## 1. Design vision

Orchestrix should provide a modern, professional and intuitive enterprise SaaS interface for AI-assisted project planning, dependency management and human-approved decision-making.

The interface must prioritize clarity, usability, accessibility and explainability over decorative complexity.

## 2. Design principles

- Clean and minimal visual hierarchy.
- Consistent spacing and typography.
- Clear task and project status indicators.
- Evidence-backed AI recommendations.
- Transparent approval workflows.
- Responsive layouts.
- Accessible interactions.
- Predictable navigation.
- Original visual identity rather than copying existing proprietary products.

## 3. Frontend technologies

Milestone 2.5 serves a basic review interface under `/app` with FastAPI, Jinja2 templates, reusable CSS and a small same-origin JavaScript client. The client uses the existing session and CSRF endpoints and submits decisions to the existing proposal APIs. The approved Phase 3 frontend stack follows.

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- React Router.
- TanStack Query.
- React Flow.
- Lucide icons as a proposed icon library.

## 4. Visual identity

Product name: Orchestrix AI.

Design style:

- Modern enterprise SaaS.
- Professional and engineering-focused.
- Minimal and structured.
- Data-rich without excessive visual clutter.
- Consistent rounded surfaces and subtle borders.

The visual identity should communicate intelligent coordination, reliability and transparency.

## 5. Color system

### Dark theme

| Token | Proposed color |
|---|---|
| Main background | #0F1117 |
| Surface | #1B1E29 |
| Elevated surface | #252936 |
| Border | #303442 |
| Primary text | #F8FAFC |
| Secondary text | #94A3B8 |
| Primary/action | #6366F1 |
| Primary accent | #818CF8 |

### Light theme

| Token | Proposed color |
|---|---|
| Main background | #F8FAFC |
| Surface | #FFFFFF |
| Elevated surface | #F1F5F9 |
| Border | #E2E8F0 |
| Primary text | #0F172A |
| Secondary text | #475569 |
| Primary/action | #4F46E5 |

### Semantic colors

| Meaning | Color |
|---|---|
| Success / completed | Green |
| Warning / at risk | Amber |
| Error / blocked | Red |
| Information | Blue |
| AI-related features | Indigo |

Use accessible foreground and background combinations.

Never communicate status using color alone. Include text labels or appropriate icons.

## 6. Typography

Proposed font: Inter, with system sans-serif fallbacks.

Typography hierarchy:

- Page heading: 28–32px.
- Section heading: 20–24px.
- Card heading: 16–18px.
- Body text: 14–16px.
- Supporting metadata: 12–14px.

Use consistent font weights and line spacing.

## 7. Layout system

Use a consistent spacing scale based on 4px increments.

Preferred layout:

- Collapsible left navigation sidebar.
- Top application header.
- Main content region.
- Contextual right-side review or evidence panel where appropriate.
- Responsive modal dialogs for focused actions.

Use shared design tokens for colors, spacing, borders, radii and typography.

## 8. Application navigation

### MVP navigation

- Overview.
- Projects.
- Tasks.
- Dependency Graph.
- AI Planner.
- Blocker Reports.
- Proposals and Approvals.
- Documents.
- Audit History.
- Workspace administration for users with an active administrator grant.

### Enhanced navigation

- AI project Q&A.
- Reports.
- Integrations.

Display navigation and actions according to user role and available features.

Do not display unavailable future functionality as if it were implemented.

## 9. Application routes

Proposed frontend routes:

| Route | Screen |
|---|---|
| /login | Authentication |
| /register | Registration, if supported |
| /workspaces | Workspace selection |
| /workspaces/:workspaceId | Workspace overview |
| /projects/:projectId | Project dashboard |
| /projects/:projectId/tasks | Task management |
| /projects/:projectId/graph | Dependency graph |
| /projects/:projectId/planner | AI planner |
| /projects/:projectId/updates | Blocker reporting |
| /projects/:projectId/proposals | Proposal queue |
| /projects/:projectId/proposals/:proposalId | Proposal review |
| /projects/:projectId/documents | Evidence browser |
| /projects/:projectId/audit | Audit history |
| /workspaces/:workspaceId/administration | Workspace settings, membership and grants for authorized administrators |

Frontend routes must not bypass backend authorization.

## 10. Authentication screens

Include:

- Login form.
- Registration form if enabled.
- Appropriate authentication errors.
- Loading states.
- Session-expired handling.

The exact screens must align with the selected authentication mechanism.

Avoid exposing whether protected user accounts exist through error messages.

## 11. Workspace selection

Display:

- Authorized workspace names.
- User role within each workspace.
- Workspace selection controls.
- Workspace creation action where authorized.
- Empty state for users without memberships.

Users must not see workspaces they are unauthorized to access.

The authenticated creator receives manager membership and a separate administrator grant. The workspace administration screen shows settings, membership changes and administrator grant/revoke actions only when authorized. Handle last-administrator conflicts without suggesting that the change was saved.

## 12. Workspace overview

Display:

- Permitted projects.
- Project statuses.
- Relevant task and risk summaries.
- Pending proposals.
- Recent authorized activity.

Do not aggregate data from inaccessible projects or documents.

Use the authorized workspace summary API. Project audit shortcuts and audit-derived activity are available only to managers in the MVP.

## 13. Project dashboard

### Header

- Project name.
- Project status.
- Project version where relevant.
- Project actions based on permissions.

### Summary cards

- Total tasks.
- Completed tasks.
- In-progress tasks.
- Blocked tasks.
- Tasks potentially at risk.
- Pending proposals.

Define counting semantics consistently. Potential risk may overlap with execution statuses.

### Main content

- Project progress.
- Task overview.
- Dependency graph preview.
- Current blockers.
- Pending AI recommendations.
- Recent approved changes.

Every displayed metric must derive from authorized application data.

## 14. Task management screen

Provide:

- Task table.
- Search.
- Status filters.
- Priority filters.
- Assignee filters.
- Pagination.
- Sorting.
- Create and edit forms.

Task table columns:

- Task title.
- Assignee.
- Status.
- Priority.
- Start date.
- Due date.
- Dependency count.
- Risk indicator.
- Available actions.

### Task detail panel

Display:

- Task information.
- Prerequisites.
- Dependent tasks.
- Relevant blockers.
- Supporting evidence.
- Permitted modification actions.

A task's official status must remain distinguishable from its calculated risk.

Use task q search and documented filters. Task assignment offers eligible active managers or contributors only. Distinguish an explicit cancellation status update from archival. Manual changes to the official plan include X-Expected-Project-Version and refresh authoritative state after a conflict.

## 15. Dependency graph screen

Use React Flow to display:

- Task nodes.
- Directed dependency edges.
- Task names.
- Execution status.
- Risk indicators.

Interactions:

- Zoom and pan.
- Fit graph to viewport.
- Select task nodes.
- Highlight incoming dependencies.
- Highlight downstream affected tasks.
- Display dependency explanation paths.
- Create or remove dependencies when authorized.

Dependency editing must use backend validation and version checks.

Do not visually imply that an invalid or uncommitted dependency has been applied.

Provide an accessible task-list representation as an alternative to graph-only navigation.

## 16. AI planner screen

Provide:

- Project brief input.
- Relevant source selection.
- Generate plan action.
- Loading and generation status.
- Structured task preview.
- Proposed dependency preview.
- Assumptions.
- Supporting evidence.
- Validation and clarification messages.

AI-generated content must be labelled as proposed rather than approved.

Generation returns a draft. Authorized managers and contributors may inspect, correct, validate and explicitly submit it. Send selected source version IDs. If generation fails, show the authorized original input and offer an explicit retry or manual planning actions.

Do not silently overwrite the current project.

## 17. Blocker reporting screen

Provide:

- Task selection or natural language task reference.
- Description of blocker.
- Optional explicit delay value and unit (minutes, calendar days or working days), with the original report preserved.
- Supporting source references.
- Analyze impact action.

After analysis, display:

- Identified blocked task.
- Affected downstream tasks.
- Unaffected tasks where relevant.
- Dependency explanation paths.
- Scheduling uncertainty.
- Proposed schedule changes when supported.
- Original reported information.

If multiple task references match, display a clarification selector.

Potential risks must not be shown as confirmed deadline changes.

## 18. Proposal queue

Display:

- Proposal title.
- Proposal type.
- Requesting user.
- Current state.
- Creation time.
- Base project version.
- Affected task count.
- Review action.

Filters:

- In review.
- Applied.
- Rejected.
- Stale.
- Draft.
- Invalid.
- Validated.
- Changes requested.

Display only proposals the user is authorized to access.

## 19. Proposal review screen

Use a structured review layout with:

### Proposal summary

- Proposed action.
- Requesting actor.
- Rationale.
- Current proposal state.
- Base project version.

### Current versus proposed comparison

| Field | Current | Proposed |
|---|---|---|
| Task status | Existing value | Suggested value |
| Due date | Existing date | Suggested date |
| Dependencies | Existing relationships | Proposed relationships |

### Evidence panel

- Original source excerpt.
- Document title and version.
- Dependency explanation paths.
- Assumptions and uncertainties.

### Decision controls

- Approve.
- Reject with reason.
- Request changes with a reason, for authorized managers. Show a linked revision action to eligible managers and contributors when changes were requested.
- Refresh stale proposal.

Approval must require explicit confirmation.

Display pending state while the request is processing.

Disable duplicate submission while an approval is in progress.

The backend remains responsible for preventing duplicate approval execution.

Bind approval to X-Expected-Project-Version. Submitted proposals show an immutable reviewed payload and exact source versions, subject to current authorization. A revision or refresh opens a new draft and requires a separate submission and fresh review. Show a redacted approval-blocking message if required evidence becomes restricted or unavailable.

## 20. Conflict and stale proposal handling

When the API returns STALE_PROPOSAL:

- Explain that the project changed after the proposal was created.
- Display the current and reviewed project versions when authorized.
- Disable approval of the stale proposal.
- Offer a refresh action.
- Require a new proposal review and approval.

The frontend must not automatically resubmit an outdated approval.

Handle VERSION_CONFLICT by fetching the current state and asking the user to reconcile unsaved manual changes. Use distinct messages for invalid state, last administrator and unavailable evidence. Generic HTTP 409 alone does not identify a stale proposal.

## 21. Document and evidence browser

The existing server-rendered project interface now includes an **Evidence** tab. Authorized members can search and inspect project notes. Managers and contributors can add notes and versions, and managers can archive. Search and proposal citations link to an exact version and highlight the cited original-text range when it is available. Version history retains earlier views while the note is active.

Display:

- Document title.
- Source type.
- Project association.
- Current version.
- Creation and update information.
- Available historical versions.
- Authorized source content.

Support opening the exact document version referenced by a proposal.

Highlight cited excerpts when possible.

Do not expose restricted document text or metadata.

## 22. Audit history screen

Display authorized audit information:

- Timestamp.
- Actor.
- Action.
- Project.
- Related entity.
- Related proposal.
- Relevant change metadata.

Support filtering and pagination.

Project audit history is read-only and visible only to authorized managers in the MVP. Use documented date, action, actor and proposal filters. Operational security logs are outside this interface.

Sensitive information must not be exposed through raw audit metadata.

### Milestone 2.5 behavior

The workspace, project and review pages render real authorized data. The task table keeps execution status distinct from the dependency screen's potential risk labels. Dependency paths have a textual representation and identify the project version used in the calculation. The proposal queue filters by state. Review pages display the saved before-and-proposed values, original operation payload, pinned sources and any unavailable-evidence warning. A manager confirms approval with a labeled checkbox. Review actions show pending feedback and the verified outcome. A stale conflict disables decision controls and offers an eligible author or manager a linked refresh.

The project audit view supports action, actor, proposal and timestamp filters with cursor pagination. It shows scoped identifiers and safe before-and-after values from the shared audit service. Wide tables are scrollable and can receive keyboard focus. Layouts stack on narrow screens. [Startup and demonstration](../README.md#browser-review-demo)

## 23. Enhanced AI question-answering screen

Introduce during the enhanced release.

Provide:

- Natural language query input.
- Evidence-backed answer.
- Source citations.
- Relevant task references.
- Insufficient-evidence messages.

The interface must distinguish supported facts from AI-generated recommendations.

Project Q&A does not directly execute project mutations.

## 24. Component library

Create reusable components during implementation:

- ApplicationShell.
- Sidebar.
- Topbar.
- WorkspaceSelector.
- ProjectCard.
- SummaryCard.
- TaskTable.
- TaskForm.
- StatusBadge.
- RiskBadge.
- DependencyGraph.
- AIInputPanel.
- ProposalCard.
- ProposalDiff.
- EvidencePanel.
- ApprovalDialog.
- AuditTable.
- EmptyState.
- ErrorState.
- LoadingSkeleton.
- ConfirmationDialog.

Use consistent styling, accessibility and interaction patterns.

## 25. User roles and interface behavior

### Manager

- Access authorized project information.
- Create and manage permitted project resources.
- Review AI proposals.
- Approve, reject or request changes to eligible proposals.
- Manage workspace settings, memberships or grants only with the separate administrator grant.
- View authorized audit history.

### Contributor

- View authorized project information.
- Manage tasks according to permissions.
- Report blockers.
- Generate, validate and submit draft proposals; create linked revisions when eligible.
- Cannot approve or reject proposals.

### Viewer

- Read-only access to permitted project information.
- No project modification or approval controls.

Do not rely exclusively on hidden buttons for security.

Clear or invalidate cached workspace data when access changes. Disable unavailable actions and re-fetch permissions. The backend makes every authorization decision.

## 26. Responsive design

### Desktop

- Persistent or collapsible sidebar.
- Multi-column dashboard.
- Side-by-side proposal and evidence panels.

### Tablet

- Collapsible navigation.
- Reduced dashboard columns.
- Flexible detail panels.

### Mobile

- Compact navigation.
- Stacked dashboard cards.
- Scrollable task tables or card alternatives.
- Stacked proposal review and evidence.
- Full-width primary actions where appropriate.

Prioritize usability of essential workflows on smaller screens.

## 27. Accessibility requirements

- Keyboard-accessible navigation and controls.
- Visible keyboard focus indicators.
- Semantic HTML.
- Associated form labels.
- Accessible validation messages.
- Consistent interaction behavior.
- Adequate contrast in both themes.
- Text alternatives for important visual indicators.
- Reduced-motion support where appropriate.
- Accessible dialogs and confirmation workflows.

Target WCAG 2.2 AA accessibility practices and verify relevant requirements during implementation.

## 28. Application states

Every relevant screen must support:

- Loading.
- Success.
- Empty.
- Error.
- Restricted access.
- Session expired.
- Partial or unavailable information.

AI features must additionally support:

- Generating.
- Clarification required.
- Insufficient evidence.
- Validation failed.
- Provider unavailable.
- Awaiting approval.

Avoid generic error messages when a specific safe explanation is available.

## 29. Interaction and animation

Use subtle transitions to communicate:

- Panel opening.
- Loading status.
- Selection changes.
- Confirmation feedback.

Avoid unnecessary animation, distracting effects or delays in critical workflows.

## 30. Frontend data integrity

- Retrieve server state through approved APIs.
- Use TanStack Query for relevant request caching and invalidation.
- Refresh project state after committed changes.
- Revalidate permissions when necessary.
- Do not treat cached data as authoritative.
- Clear sensitive cached state after logout or workspace changes.
- Prevent optimistic UI from presenting unapproved AI changes as committed.
- Display real API errors and operation results.

## 31. Wireframe documentation

The wireframes show proposed layouts with fictional project data. Bracketed labels represent proposed controls. Actions and evidence appear only when the backend authorizes access. Project screens share a workspace switcher and role-appropriate navigation.

### Login and workspace selection

```text
LOGIN                           WORKSPACE SELECTION
Orchestrix AI                   Choose a workspace

Email     [                 ]   Alpha   Manager      [Open]
Password  [                 ]   Beta    Contributor  [Open]
[Sign in]                       [Create workspace, if permitted]
[Register, if enabled]

Error feedback near the form    Empty state for users without memberships
Authentication fields depend on the selected sign-in mechanism.
```

### Project dashboard

```text
[Menu]  Alpha / Storefront     Active   Version 4

[Total 4] [Completed 0] [In progress 1] [Blocked 1]
[Potentially at risk 2]       [Pending proposals 1]

Committed task overview       Current blockers
Authentication   Blocked      Authentication testing delayed
Checkout         Todo
Quality Assurance Todo        Pending recommendations
Marketing        In progress  [Review proposed schedule change]

[Open dependency graph]       [View recent approved changes]
```

### Task management

```text
Storefront / Tasks                         [New task, if permitted]
[Search] [Status] [Priority] [Assignee] [Sort]

Task            Assignee  Status  Priority  Start  Due  Links  Risk       Action
Checkout        Unset     Todo    High      —      —    2      Potential  [Open]

[Next page]

CHECKOUT DETAILS
Prerequisite   Authentication
Dependent      Quality Assurance
Blocker        Authentication testing delayed
Evidence       [Open permitted source]
[Edit, if permitted]
```

### Dependency graph

```text
Storefront / Dependency Graph       [Zoom −] [Zoom +] [Fit] [Task-list view]

[Authentication: Blocked] → [Checkout: Todo, potential risk]
                                      ↓
                             [Quality Assurance: Todo, potential risk]

[Marketing: In progress, independent]

CHECKOUT DETAILS
Prerequisite   Authentication
Downstream     Quality Assurance
Impact path    Authentication → Checkout → Quality Assurance
[Add dependency] [Remove selected dependency]  Authorized editors only
```

### AI planner

```text
Storefront / AI Planner

Project brief  [Describe the project                               ]
[Select permitted sources, where supported]
[Generate plan]

PROPOSED PLAN / DRAFT
Proposed tasks         Authentication, Checkout, Quality Assurance
Proposed dependencies  Authentication → Checkout → Quality Assurance
Assumption             Checkout requires completed authentication
Evidence               [Open original brief]
[Validate draft] [Submit for review]
```

### Blocker reporting

```text
Storefront / Blocker Reports

Task    [Select a task or enter a reference]
Report  [Authentication testing is delayed by three days]
[Analyze impact]

POTENTIAL IMPACT
Resolved task   Authentication
Affected        Checkout, Quality Assurance
Independent     Marketing
Path            Authentication → Checkout → Quality Assurance
Schedule        Estimates needed before suggesting new dates
[View original report] [Open proposal review]

If the reference is ambiguous, show permitted task candidates for selection.
```

### Proposal review

```text
Storefront / Proposal Review                  In review   Base version 4

CHANGE SUMMARY                               EVIDENCE
Proposed schedule adjustment                 Blocker report, version 2
                                             [Open cited excerpt]
Field       Current       Proposed           Authentication → Checkout
Due date    15 Jan        16 Jan             Assumption   Delay exceeds slack by one day

Eligible manager  [Approve…] [Reject with reason]
                  [Request changes with reason]

Approval opens a confirmation dialog. While pending, disable resubmission.
Stale proposal  Reviewed version 4 / current version 5  [Refresh proposal]
The successor starts as a draft and requires submission and fresh review.
```

### Evidence browser

```text
Storefront / Documents

AUTHORIZED SOURCES               AUTHENTICATION BLOCKER REPORT
Authentication blocker report    Blocker report / Storefront
Checkout planning notes          Created 12 Jan / updated 13 Jan
                                 [Current version 3] [Open cited version 2]
                                 “Authentication testing is delayed.”
```

### Audit history

```text
Storefront / Audit History                        Read-only
[Action filter] [Date filter]

Time           Actor   Action             Entity     Proposal   Details
15 Jan 10:30   Mira    Proposal applied   Checkout   [Open]     [View changes]

[Next page]
```

## 32. UI/UX acceptance criteria

- Users can navigate all authorized MVP screens.
- The dashboard reflects committed project information.
- Task and risk indicators are understandable.
- Dependency paths are explainable.
- AI proposals are visibly distinguished from official changes.
- Evidence is accessible during proposal review.
- Only authorized roles receive relevant modification controls.
- Stale proposals cannot be approved through the interface.
- Loading and failure states are handled.
- Essential workflows remain usable on smaller screens.
- Accessibility requirements are tested.

## 33. Open design decisions

- Final logo and branding assets.
- Final typography and color tokens after contrast testing.
- Default light or dark theme.
- Authentication screen requirements.
- Large graph rendering and interaction strategy.
- Final mobile navigation behavior.

Resolve these decisions before implementing the corresponding frontend components.

---
