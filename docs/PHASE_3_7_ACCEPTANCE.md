# Orchestrix Phase 3.7 acceptance report

**Owner approved.** [PR #16](https://github.com/sujayv26/Orchestrix/pull/16) merged `fdc1536` into `main` as [`b5bd1e1`](https://github.com/sujayv26/Orchestrix/commit/b5bd1e1f0df46661c8c6cbdcb353745fe10fd9aa). The accepted 3.7.2 baseline is `c52e442`. The application and regression tests reviewed here are at `3c9e507`. The final PR commit changed documentation only.

## What to review

- **Project overview and dependencies.** The Royal Orbit emblem and Orchestrix wordmark carry through sign-in and navigation. Paper and Graphite share semantic colors. Review task status, blockers and manager activity, then inspect a task in the graph or list. Impact paths and counts come from the versioned backend analysis.
- **Planning and evidence.** Report a blocker from the selected task, inspect the original evidence version, retry a saved input or edit a draft. A proposal stays separate from the official plan through validation and submission.
- **Manager decisions.** Compare the proposal with current values and inspect pinned sources. Approve, reject or request a revision. After application, follow the receipt to the updated task, dependencies and matching audit event. Existing backend authorization and version checks still apply.

## Verification

The earlier Firefox failure occurred when a filtered queue item was reopened. The expected proposal heading was absent at the focus assertion. The [router](../frontend/src/main.tsx) now commits URL updates synchronously so the next interaction reads the updated selection. The [regression test](../frontend/e2e/live-proposal-review.pw.ts) checks heading focus, the review filter, the proposal ID and exactly one application. Six consecutive single-worker Firefox runs passed on the production build. No retries or extra waits were added.

| Evidence | Result |
| --- | --- |
| Local application checks at `3c9e507` | ESLint, Prettier with native line endings, TypeScript, 34 Vitest tests and Vite production build passed. |
| Local browser regression at `3c9e507` | 36 passed with no skips or retries, 18 each in Chromium and Firefox. The 12- and 36-task chains retained at least 14 CSS px at the tested widths and 16 px after Fit. |
| Local accessibility at `3c9e507` | 24 Chromium axe scans returned zero violations. Keyboard checks passed for focus containment, closing and return to the trigger. See manual review below. |
| [Linux Frontend CI at `3c9e507`](https://github.com/sujayv26/Orchestrix/actions/runs/52367941557) | 34 Vitest cases and all 54 browser cases passed, 18 per engine in Chromium, Firefox and WebKit. Windows Code Integrity blocked local WebKit. The PR checks record the result for the documentation-inclusive revision. |
| Existing backend evidence | 281 passed, 5 skipped, 93% coverage. The earlier offline evaluation passed 32 cases with 8/11 mock planning labels matching and zero security failures. Backend, Compose and workflow files are unchanged from `main` at `ca397c7`. These suites were not rerun. |

The [browser workflow](../.github/workflows/frontend-ci.yml) uses a production build, temporary PostgreSQL, FastAPI, mock planning and keyword retrieval. Selected recovery scenarios intercept requests. The [layout suite](../frontend/e2e/live-visual-qa.pw.ts) checks 11 screens at 320, 390, 768, 834, 1024 and 1440 CSS pixels in both themes. Chromium runs axe on desktop Paper and mobile Graphite, plus the drawer and mobile navigation. Automated checks cannot establish full WCAG conformity or screen reader usability.

**Manual review.** Axe requested contrast checks on ten scans. Sampled foreground and background token pairs for the wordmark, navigation, graph bands and task text reached at least 5.4 to 1. This calculation excludes image overlays. Two hidden-root focus warnings corresponded to dialogs with passing keyboard checks. Two scans also flagged React Flow's label on the generic controls container. The individual controls have labels. Check group announcements with a screen reader during hands-on review. Vite retains the existing module directive warning from `react-compiler-runtime`.

## Performance

The [measurement script](../frontend/scripts/measure-frontend.mjs) runs seven fresh browser contexts per scenario in Chromium 161.0.8219.4 at 1440 × 900. A local production preview serves the app. Synthetic responses model 400 tasks and 399 edges with 60 rendered nodes. Readiness ends when the sign-in button or task selector appears. Selection ends at the first highlighted edge. Values below are medians.

| Metric | 3.7.2 baseline | Earlier 3.7.3 sample | Verified application |
| --- | ---: | ---: | ---: |
| Sign-in ready, ms | 409 | 184 | 151 |
| Dependency selector ready, ms | 1,143 | 982 | 969 |
| Selection to highlight, ms | 501 | 271 | 396 |
| Sign-in encoded JS, bytes | 147,706 | 148,085 | 148,089 |
| Focused graph encoded JS, bytes | 248,042 | 244,667 | 244,672 |
| Graph layout shift score | 0.0512 | 0.0001 | 0.0001 |

The graph shifted less than at baseline. Selection took longer than in the earlier 3.7.3 sample. The final range was 387–454 ms. Sign-in transferred 383 additional JS bytes versus baseline. These are local measurements without real network or backend latency. They do not predict performance under concurrent load.

To repeat from `frontend`, run `npm.cmd run build`, then `npm.cmd run preview -- --port 5179`. Run `node scripts/measure-frontend.mjs` from a second frontend terminal. The local evidence files in `frontend/test-results/` are `373-c52e442.json`, `373-final.json` and `owner-perf.json` in table order.

## Visual review

Open `frontend/test-results/373-review/index.html` in the review workspace. The gallery contains 54 current views across nine screens, two themes and three widths, plus 27 comparison images from 3.7.1. The comparison uses different synthetic projects. All 81 images were reviewed as contact sheets. The current captures postdate the last UI changes and were retained. The Royal Orbit artwork remains intact and the product label is Orchestrix.

At phone width, inspect the selected task above the graph. Use the list for a linear reading order and pan to see distant nodes. Compare the highlighted path, evidence link and manager controls on tablet and desktop. The local gallery is excluded from Git. Reviewers on GitHub can download the separate `frontend-browser-verification` artifact from the Actions run.

## Local launch and portfolio demo

Use an isolated development database. Follow [Getting started](DEVELOPMENT.md#getting-started) for Docker, Python 3.11, uv, local secrets and the [Windows container alternative](DEVELOPMENT.md#linux-container-on-windows). Include the Vite origin in [trusted origins](DEVELOPMENT.md#react-intelligence-workspace). Keep the mock provider, live calls disabled and keyword retrieval. From the repository root in PowerShell, after configuring the ignored `backend/.env`, run the following.

```powershell
docker compose --env-file backend/.env up --wait postgres
Set-Location backend
uv sync --locked --python 3.11
uv run --no-sync python -m alembic upgrade head
uv run --no-sync python -m app.seed --with-logins
uv run --no-sync python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Keep generated credentials private. Re-seeding preserves existing passwords. In a second terminal from the repository root, use Node 24.15+ on the 24.x line or Node 26+.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

### Three to five minute walkthrough

1. Open [Orchestrix](http://127.0.0.1:5173) as the demo contributor. Select **Workspace Alpha → Sample E-commerce**. Show the current project version.
2. Inspect **Authentication** in **Dependencies**. Trace a downstream path and explain that a dependency represents potential impact, not a predicted delay.
3. Find or add a project note about the expired integration fixture. Report a blocker from Authentication, select that evidence version and analyze the report with the offline planner.
4. Inspect the proposed change and source, validate the draft and submit it. Show that submission preserves the official version.
5. Switch to the demo manager. Review the diff and confirm approval only on the isolated fixture. Follow the receipt to the updated task and matching audit event. Show the single version increment.

[PR verification](https://github.com/sujayv26/Orchestrix/actions/runs/52369483802) and [post-merge verification](https://github.com/sujayv26/Orchestrix/actions/runs/52435307725) each passed all 34 unit tests and 54 browser tests. Live-provider quality, deployment and production readiness are outside this acceptance scope.
