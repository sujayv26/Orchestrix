# Project Intelligence · Milestone 4.3

**Review scope** — Read-only reports and bounded questions on a single active project. The demonstration uses disposable PostgreSQL, synthetic repository data and the offline mock. BLK-002 remains open. Do not provide a GitHub or OpenAI token.

![Project Intelligence with a blocked task and manager activity](intelligence/report.png)

## Try it locally

1. Follow the [disposable setup](GITHUB_IMPORT.md#local-demo-with-no-github-account) through the two PowerShell startup blocks. Use a fresh testing database, the seeded manager and the test-only `tests.github_demo:create_demo` factory. Keep the generated test password private.
2. Open [Orchestrix](http://127.0.0.1:5173). Choose **Workspace Alpha → Sample E-commerce → GitHub**. Confirm the synthetic label, verify access, connect and select **Sync issues**. Syncing directly on a fresh project makes #42 version 1. Importing before sync makes the OAuth revision version 2.
3. For fixture setup only, use **Tasks** to set **Authentication** to **Blocked**. Leave Checkout, Quality Assurance and Marketing in To do. The following steps only read the project.
4. Open **Intelligence**. Note the plan version, one blocker, three to-do tasks, two unique downstream tasks and the last successful sync. The weekly activity panel groups manager-visible changes by action. Compare it with **Audit** for individual events.
5. Ask **What happens if Authentication remains blocked?** Inspect the paths from Authentication to Checkout and through Checkout to Quality Assurance. Marketing is independent. Open the #42 citation, check the highlighted OAuth configuration text, press Escape and follow the dependency link.
6. Return to Intelligence. Ask **Why is Marketing potentially affected?** Expect insufficient evidence. Ask **What depends on it?** Expect a request for clarification. Check the original plan version and graph again. There should be no edits or new proposals from any question.
7. For a role check, open the same project as the seeded viewer. Audit activity and review counts must be unavailable. For cleanup, follow the disposable setup's stop instructions. No live account is needed.

## Reading the answers

| Question | Source of the answer |
|---|---|
| Which tasks are blocked? | Official task statuses and a bounded list of blocker titles |
| What depends on Authentication? | Reachability and shortest paths in the active dependency graph |
| Why is Checkout potentially affected? | A shortest path from a currently blocked task, when present |
| Which GitHub issues support this assessment? | Permitted saved issue excerpts mentioning current blocker titles |
| What evidence supports Authentication? | Permitted manual notes and GitHub issue matches |
| What proposals require review? | Visible count in review at the current version, with navigation to proposals |
| What changed this week? | Seven rolling days of permitted project events for managers |

The offline mock classifies a single question. It cannot infer follow-up context. Use an exact, unique active task title. A graph answer can be valid even when no matching source is available. A matching excerpt alone does not establish the reason for a blocker. A potential impact is not a scheduling forecast. The report does not predict completion dates or percentages.

**Boundaries** — Reports use the current plan plus seven days of activity. They cannot reconstruct an earlier plan or unseen GitHub revisions. Review counts, evidence and issue freshness can change without a plan version increment. Refresh for a new snapshot. The report previews up to 20 blockers and 20 dependency paths within a 2,000-entry path budget. Keyword retrieval may miss paraphrases and limits results to five citations. Open a citation for the stored version. Its external link may show a later revision.

## Visual review

| View | Paper | Graphite |
|---|---|---|
| Desktop, 1440 px | [Answer](intelligence/desktop-paper.png) | [Answer](intelligence/desktop-graphite.png) |
| Tablet, 820 px | [Answer](intelligence/tablet-paper.png) | [Answer](intelligence/tablet-graphite.png) |
| Mobile, 390 px | [Answer](intelligence/mobile-paper.png) | [Answer](intelligence/mobile-graphite.png) |

[Mobile citation inspection](intelligence/citation.png) · [API contract](API_CONTRACT.md#read-only-project-intelligence-43) · [Progress and verification](PROGRESS_TRACKER.md#milestone-43-evidence-grounded-reporting-and-project-qa)
