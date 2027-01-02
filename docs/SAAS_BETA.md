# Phase 6 review guide

The candidate merged into main in [PR #31](https://github.com/sujayv26/Orchestrix/pull/31). The hosted service still runs the earlier restricted portfolio version. No live pilot or open sign-up has been authorized. The landing capture uses the signed-out test fixture. Authenticated captures use disposable accounts, the real local API, a private test mailbox and offline orchestration. The pilot numbers exercise the calculator only.

[Landing](beta/landing-1440.png) / [Registration](beta/register.png) / [Verification](beta/verification.png) / [Workspace](beta/workspace.png) / [Project](beta/project.png) / [Dependency graph](beta/dependencies.png) / [Execution](beta/execution.png) / [Workspace analytics](beta/analytics.png) / [Mobile](beta/mobile-analytics.png) / [Comparison form](beta/pilot.png) / [Synthetic calculation](beta/pilot-results.png)

**Deployment hold, 2 January 2027.** The [Neon restore rehearsal](RELEASE_REVIEW.md#neon-rehearsal-on-2-january-2027) used isolated local databases. The owner has paused image publication and deployment pending [backup custody and image delivery decisions](DEPLOYMENT.md#isolated-deployment-gates). Keep the adoption cohort empty and defer invitations, real mail and registration. No hosted pilot size has been established.

## Google Sign-In feasibility

The owner supplied an existing Google web client for private loopback testing. Google sign-in defaults off and is forbidden on the hosted portfolio. See [local validation](DEVELOPMENT.md#local-google-sign-in) and [identity safeguards](SECURITY.md#google-sign-in). No hosted callback or public enrollment is approved.

Before any hosted trial, review the [Google OAuth policies](https://developers.google.com/identity/protocols/oauth2/policies), domain ownership, consent screen, audience, privacy, support, secure ingress, email delivery and recovery. Confirm live provider behavior for fresh authentication. All infrastructure and release gates remain in force.

## Three-minute review

1. Follow the [development guide](DEVELOPMENT.md) for PostgreSQL and the [Ubuntu browser workflow](../.github/workflows/frontend-ci.yml) for the private inbox. Use only a disposable database named `orchestrix_test`. Apply Alembic through `20270101_0014`. Start the test factory with `ORCHESTRIX_SAAS_ENABLED=true`. Keep the test inbox out of the runtime image. The second browser pass runs `npm --prefix frontend run test:e2e -- onboarding.pw.ts` with the SaaS flag. The first pass retains the original restricted-mode coverage.
2. Select Get started. Verify the address and create an account. Sign in and create a workspace. Choose New project and skip the optional sample. Create Authentication, Checkout and Quality Assurance, then connect them in that order. Mark Authentication blocked. Inspect the two affected tasks.
3. Add a note documenting the blocker. Ask Intelligence what depends on Authentication. Inspect the source version, execution log and affected tasks. Check the proposal diff before a manager decision. A match can be genuine and still fail to explain the blocker.
4. Under Workspace settings invite a second address as a viewer. Share the app URL separately. After verification that person can accept the in-app invitation in Workspaces. Verify the graph is readable and edits are denied. Promote or revoke through the member controls. Additional workspace administrators must first be managers.
5. From Projects, record a pilot comparison. A workspace administrator can open Workspace analytics. Only separately configured platform administrators see Platform administration in Workspaces. An empty chart means there are no qualifying observations in that window.

## Measurement dictionary v1

Dates are UTC. Windows of 7, 30 and 90 calendar days include today. The last day is partial. Activity is persisted in PostgreSQL, with no third-party tracker. Production uses an explicit cohort of verified UUIDs in `ORCHESTRIX_ADOPTION_ACCOUNTS`. Leave this list empty until accounts are reviewed. Exclude test identities, automation, load drivers, staff rehearsals and all synthetic owners. `ORCHESTRIX_EXCLUDED_ACCOUNTS` and platform grants always override cohort membership. Never add the demo database. Local and test reports are labelled rehearsals. Sample projects have separate markers and contribute no project events. Changes to membership, grants, exclusion or deletion can restate historical totals.

| Measure | Computation |
| --- | --- |
| Registered and verified | Current verified cohort. Registration and proof commit together. Daily additions use the verification date. The workspace view intersects current, unrevoked members. |
| Active today, week, month | Distinct eligible actors with an audit event or recorded non-replay activity in 1, 7 or 30 UTC days. Sign-in alone does not count. Repeat reads can add operations but never additional users. |
| Activation and onboarding | Unique creators or invitation acceptors, and unique non-sample project creators, respectively. Conversion counts new registrations doing both in the selected window divided by new registrations. |
| Retention | Of registrations in the window whose entire seventh subsequent UTC day has elapsed, count those active on that day. Empty denominators have no rate. |
| Workspaces and projects | Current open spaces with one or several eligible active members. Growth counts creation audit rows by day. Tasks count task audit events including edits. Dependencies count creates and removals. |
| Impact, searches and runs | Successful impact and evidence-search requests, plus workflow reservations classified by route. A blocker run is an update analysis. Report and question runs are included. Retries can use budget. Recorded replays are excluded from analytics. Completion divides completed runs by reservations excluding replays. Started, failed and clarification outcomes remain distinct. |
| Reviews | Submission and decision events by day. Applied decisions are approvals. Turnaround is the median seconds from submission to decision when both occur within the window. Workflow runtime is median milliseconds for completed runs. |
| Feedback | Median self-reported helpfulness from 1 to 5 per pilot task. No testimonials, visitor counts or implicit claims about productivity. |

One snapshot reads at most 1,000 eligible identities, 5,000 workspaces and 25,000 records from each event stream. Overflow returns an explicit error instead of partial totals. An interrupted run can remain started. Timing data excludes unobserved work outside the workflow. Small groups can be identifiable even from totals. Use only consenting teams.

## Invitation process after activation approval

1. Confirm the [activation checklist](RELEASE_REVIEW.md#before-activating-a-beta) with the owner. No invitations have been sent. Start with a supervised pair from a student engineering team or XOps. Use only non-sensitive project materials. Do not infer a hosted user limit from the local workload.
2. Share the approved beta URL privately. Participants verify their own addresses and choose whether to join the study. A workspace administrator can issue a seven-day in-app invitation at the agreed role. Reissue or cancel using the same address. Never forward a password, session or code.
3. Document explicit cohort consent separately. Have the operator review UUIDs and exclude automation, staff, test users and sample projects. One authorized administrator checks the aggregate before and after a verified participant creates a project. Confirm repeated visits do not inflate active-user counts, and an unrelated member cannot view the report. Suspend measurement if exclusions or access checks fail.
4. Keep participation optional. Show the privacy information and explain what closure retains. Agree on a withdrawal contact and how to remove pilot responses before inviting anyone. Record the date, task version and order separately from identity. Report medians only with sample sizes, correct-pair counts and limitations.

**Invitation draft for owner review**

> We are inviting volunteers to try Orchestrix with a small engineering project. You can use the workspace without taking part in the timing study. The optional study compares two similar tasks using manual and assisted methods. We record elapsed seconds, correctness, corrections and a helpfulness rating. Use sample material and keep private project details out of the exercise. We will explain retention and withdrawal before you decide. Participation has no effect on grades or team membership.

## Student team and XOps pilot

Recruit volunteers, obtain consent and assign two similar unfamiliar tasks per comparison. Prepare a fixed answer key before testing. Alternate which method goes first across participants. Use separate projects with equally complex graphs and equivalent evidence. Keep the device, reviewer, task difficulty and time limit constant. Avoid real customer data. Do not mix staff rehearsals with the admitted cohort.

Start a stopwatch at handoff. Stop when the participant submits a final answer. Include corrections in elapsed time and record their count. For dependency analysis check all affected tasks and paths. For blocker assessment check source and impact. For resolution stop at verified removal of the blocker. For proposal preparation stop at a reviewable draft. For review stop at a documented decision. Record each type separately. A second reviewer checks correctness. Enter the two observed positive whole-second durations, correctness, corrections and helpfulness in Record pilot. Submit each pair once. Retries using the same key are deduplicated.

Report all pair counts and correct counts. Only pairs correct under both methods contribute to time medians and median paired savings. Compute each percentage as `100 * (manual - assisted) / manual`. Preserve negative savings. Record participant counts independently of pair counts. Self-selection, rehearsal effects, small samples, order and unequal tasks limit generalization. Publish no claim until the cohort and method are reviewed.

## Live evaluation v1

Freeze the Git SHA, model identifier, provider, prompt versions, dataset revision, token prices and maximum total spend. Require separate approval before enabling live access. HTTP always uses offline interpretation. The internal `EvaluationGrant` is restricted to a project and actor. Only the planner generation node accepts the grant via trusted runtime context. Use a separate evaluation database, approved synthetic prompts and the versioned [evaluation set](../backend/tests/fixtures/ai_evaluation_v1.json). Leave tracing disabled. Never forward customer material for model testing.

Run the mock first. For each approved model, record schema acceptance, exact plan operations and paths, task disambiguation, refusal, recovery, unauthorized references, excerpt correctness and whether the excerpt actually supports the claim. Have two reviewers mark disputed relevance. Include duplicate titles, sign-in aliases, recovery statements, conflicting versions, access revocation and malicious text. Log only case ID, result, token usage, elapsed time and costs. Report counts, denominators, p50 and p95 latency, error rate and actual invoice reconciliation separately. Require zero unauthorized disclosures and zero unapproved writes. Stop on any boundary violation or exhausted allowance. No live accuracy or cost has been established.
