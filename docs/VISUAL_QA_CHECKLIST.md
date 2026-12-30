# Orchestrix — Frontend Visual QA Checklist

## Shell gate

- Compare the wordmark, project tabs, workspace panel, primary content and contextual panel against the approved desktop and mobile Figma frames. Use real endpoint data in the implementation.
- Inspect desktop, tablet and mobile. Verify text and column reflow, scrolling at narrow widths, focus visibility, portal themes and touch target size. Check both themes and browser zoom.
- Tab through the shell. Verify active navigation, skip-to-main, focus movement into modal sheets, Escape and focus return. Confirm accessible names on icon controls.
- Verify loading, signed-out, backend outage, empty workspaces and selected-resource failures. Do not show scoped data before session verification or after account loss. Check that sign-in and both navigation layouts expose only React. Open old workspace, dependency, proposal and pinned evidence bookmarks. Verify the selected item and check revoked access again.
- Check that `prefers-reduced-motion` removes sheet movement without changing interaction semantics.
- Run lint, formatting, TypeScript, component tests, build and applicable backend regressions. Retain desktop, tablet and mobile screenshots outside source control unless requested.

## Later workflow gates

Verify equivalent graph/list navigation, before/after proposal labels and evidence provenance. Test a stale proposal, timed-out planner, ambiguous blocker, unavailable evidence, duplicate approval and concurrent project edit against disposable data. WCAG 2.2 AA remains a release target and requires a full assessment during workflow implementation.

## Milestone 3.6-B observed checks

The desktop shell follows the approved masthead and three-column hierarchy. Tablet retains the left rail and moves the contextual pane to a sheet. At 390 px, the project tabs stay in the masthead and navigation and context open in separate keyboard-operable sheets. Proposal comparison and evidence inspection stay in React.

Playwright used a real FastAPI session and synthetic resources in disposable PostgreSQL. Verified 1440, 834, 390 and 320 px widths; both variable fonts; paper and graphite; visible focus; Escape and focus return; and an immediate drawer under reduced motion. The shell hid scoped content after server-side logout. Screenshots are stored locally in `frontend/test-results/milestone-3.6-b/`.

## Milestone 3.6-C observed checks

Inspected the Chromium captures in `frontend/test-results/milestone-3.6-c/`. The desktop paper overview at 1440 px keeps the approved masthead, workspace sidebar, reading column and context panel. The tablet graphite table at 834 px moves context to a sheet and retains the task columns. The 390 px paper overview follows the saved Concept B project and work-list hierarchy, with live task counts and the authorized review preview. The 390 px drawer shows the selected task's committed fields and permitted edit action. A separate 320 px check confirmed no page overflow.

The live browser fixture seeded synthetic workspace, project, task and proposal data in disposable PostgreSQL through FastAPI. Keyboard coverage included opening a task, Escape, focus return and reduced-motion drawer behavior. Saved 3.6-A design renders supplied the comparison because the Figma MCP account had reached its call limit.

## Milestone 3.6-D1 observed checks

Inspected the dependency explorer at 1440, 834 and 390 px in `frontend/test-results/milestone-3.6-d/dependencies/`. The Systems Observatory reference informed the dotted graph canvas, directed paths and inspector. Tablet and mobile stack the inspector below the graph with a jump link, and mobile uses a vertical layout. The Chromium fixture confirmed graph selection, exact path text and reduced-motion behavior.

## Milestone 3.6-D2 observed checks

Reviewed the evidence search and inspection captures at 1440, 834 and 390 px in `frontend/test-results/milestone-3.6-d/evidence/`. The source excerpt treatment follows the approved Intelligence Workspace evidence panel. The drawer keeps version labels, original text and the matching range readable in both themes. Live fixtures checked an astral Unicode character before the excerpt, historical-version inspection, and access after archival.

## Milestone 3.6-D3 observed checks

Compared the Planning Studio with the approved Concept B desktop and mobile renders saved during 3.6-A. The 1440 px paper layout uses the project masthead, workspace rail, primary planning column and side evidence panel. The 834 px graphite and 390 px paper layouts keep the draft and validation controls in reading order, with the evidence panel in the main column. All project tabs stay reachable at 390 px. Captures are in `frontend/test-results/milestone-3.6-d/planning/`.

The final 11 Chromium journeys used live disposable FastAPI and PostgreSQL fixtures for five cases and controlled browser responses for failure and boundary cases. The live planning journey covered saved input, exact evidence, a validated draft, blocker clarification and an unchanged official plan. Controlled responses covered provider failure, safe retry and manual drafting. Keyboard, focus and reduced-motion checks ran across the shell and engineering workflows. The Figma MCP account had reached its call limit, so the comparison used the saved approved renders.

## Milestone 3.6-E1 observed checks

The native comparison uses the saved Concept B review renders as references for the review inbox, before/proposed columns and teal source panel. Live Chromium captures cover desktop paper, tablet graphite and mobile paper in `frontend/test-results/milestone-3.6-e/`. The pinned evidence drawer opens from the keyboard, displays the original version and restores focus on Escape. The mobile comparison stacks the proposed values and keeps every project destination in the masthead.

## Milestone 3.6-E2 observed checks

The live Chromium walkthrough captured explicit approval confirmation, the confirmed version increment and the manager's expandable audit ledger. The audit captures cover desktop paper at 1440 px, tablet graphite at 834 px and mobile paper at 390 px. The comparison, evidence drawer and approval captures use disposable FastAPI and PostgreSQL data. The final responsive sweep checked keyboard activation, visible focus, reduced-motion behavior, wrapping of manager buttons and intact project navigation. The isolated final captures are in `frontend/test-results/verified-36e/test-results/milestone-3.6-e/`.

## Milestone 3.6-F verification and gallery

The [visual acceptance spec](../frontend/e2e/live-visual-qa.pw.ts) checks page overflow at 320, 390, 768, 834, 1024 and 1440 px in both paper and graphite. In Chromium, axe scans the paper desktop and graphite mobile screen states using its WCAG 2.0, 2.1 and 2.2 A and AA tags. It also scans the keyboard-opened task drawer and touch-opened navigation sheet. The report attaches items that need human review. Every browser project runs layout, keyboard, touch and reduced-motion assertions. The skip link has an explicit tab stop so it works in WebKit with its default link navigation settings. Hardware touch and dedicated assistive-technology testing are separate manual checks.

The Chromium gallery stores full-page captures under `frontend/test-results/gallery/desktop/` and `frontend/test-results/gallery/mobile/`. The **frontend-browser-verification** Actions artifact carries both directories and the HTML test report. Each directory contains:

| File | Screen |
|---|---|
| `01-sign-in.png` | Native authentication |
| `02-workspaces.png` | Authorized workspaces |
| `03-workspace-settings.png` | Administration and memberships |
| `04-projects.png` | Project directory |
| `05-project-overview.png` | Engineering dashboard |
| `06-tasks.png` | Committed task management |
| `07-dependencies.png` | Directed graph and task impact |
| `08-evidence.png` | Scoped keyword search and source versions |
| `09-planning.png` | Offline Planning Studio |
| `10-proposal-review.png` | Queue, frozen comparison and pinned evidence |
| `11-audit.png` | Manager activity and filters |

The first automated sweep identified mismatched visible and accessible names on directory and dashboard links, and graph attribution with insufficient text contrast. The updated components use their visible content for link names and the approved secondary text token for attribution. Saved Concept B desktop and mobile renders supplied the design reference because the authenticated Figma Starter account had reached its file-call limit.

Calculated contrast ratios for representative text pairs were 16.96:1 for paper body text, 7.42:1 for paper graph attribution and 5.79:1 for paper evidence. Graphite ratios were 15.48:1, 7.43:1 and 8.24:1 respectively. [WCAG Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) · [WCAG Label in Name](https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html)

The automated graph scans request manual contrast review where the canvas prevents background detection. Inspecting the rendered layout and checking the actual theme token pairs gives a minimum of 5.55:1 across the graph task, status and risk text samples. The React Flow library applies a label to its controls container without a group role. Zoom and fit controls have individual accessible names. The application-owned graph and planning control groups have explicit roles and labels.

The modal scans flag the hidden page behind the task drawer and navigation sheet for manual focus review. Browser assertions exercise entry, forward and reverse tab containment, Escape, and focus return. Dedicated assistive-technology testing remains outside this assessment.

Final local verification passed in Chromium, Firefox and WebKit. The 24 Chromium axe scans reported zero automatic violations. Four scans retained manual review entries for modal focus or graph contrast and control semantics. The 22 full-page screenshots were captured from the production build on disposable synthetic data and inspected as a desktop paper and mobile graphite gallery.
