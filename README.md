<p align="center">
  <img src="docs/brand/royal-orbit.svg" width="100%" alt="Orchestrix — Trace the impact of a blocker. Review the evidence before plans change.">
</p>

<p align="center">
  <a href="https://orchestrix-portfolio-6g4s.onrender.com"><strong>Open the live demo</strong></a> ·
  <a href="#getting-started">Run locally</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="docs/SAAS_BETA.md">SaaS walkthrough</a> ·
  <a href="docs/README.md">Engineering guide</a>
</p>
<p align="center">
  <a href="#technology-stack"><img src="docs/brand/fastapi.svg" width="130" alt="FastAPI"></a>
  <a href="#technology-stack"><img src="docs/brand/langgraph.svg" width="130" alt="LangGraph"></a>
  <a href="https://github.com/sujayv26/Orchestrix/actions/runs/53160224820"><img src="docs/brand/backend-ci.svg" width="130" alt="Accepted backend CI run passed"></a>
  <a href="https://github.com/sujayv26/Orchestrix/actions/runs/53160224894"><img src="docs/brand/browser-ci.svg" width="130" alt="Accepted frontend and browser CI run passed"></a>
</p>

**Orchestrix helps engineering teams decide what to do when a task slips.** A developer reports a blocker, a lead traces the affected work, and a manager reviews a proposed change alongside the evidence. The project plan changes only after an authorized decision.

In the **Checkout reliability** demo, Authentication blocks five downstream tasks. Follow the arrows to Release checklist. The separate Marketing branch can continue.

[![Interactive dependency workspace with Authentication blocked, two dependent branches and separate unaffected work](docs/portfolio/graph.png)](docs/portfolio/graph.png)

**Live access** · The hosted portfolio uses synthetic projects and private viewer access. Ask Sujay for a viewer account. Render Free can take a minute to wake. If the first visit returns 502, wait a minute and retry.

**SaaS candidate** · The [merged implementation](https://github.com/sujayv26/Orchestrix/pull/31) adds verified email onboarding, invitations, workspace roles, quotas and private analytics. Deployment, real email and public registration are on hold. All screenshots below use synthetic data. Select an image to inspect it at full size.

## Inside the application

| Project dashboard | Dependency graph and task inspector |
| --- | --- |
| [![Project progress, task list and blockers](docs/beta/project.png)](docs/beta/project.png) | [![Selected task with its status and linked work](docs/beta/dependencies.png)](docs/beta/dependencies.png) |
| **Evidence-backed Intelligence** | **Approval studio** |
| [![An answer cites an issue version and shows completed workflow steps](docs/portfolio/answer.png)](docs/portfolio/answer.png) | [![Manager reviews the proposed changes and supporting sources](docs/portfolio/studio.png)](docs/portfolio/studio.png) |

<details>
<summary><strong>Follow a LangGraph execution</strong> · inspect the tools, cited evidence and outcome</summary>

The graph runs bounded tools against authorized project state. The offline planner supplies the model response in this example. A manager must still review any proposed changes.

[![Intelligence answer and step-by-step execution trace](docs/beta/execution.png)](docs/beta/execution.png)

[View a resumable plan](docs/agents/resume.png) · [Inspect a citation](docs/intelligence/citation.png) · [Mobile Intelligence](docs/portfolio/mobile.png)

</details>

<details>
<summary><strong>Explore the SaaS candidate</strong> · onboarding, workspaces and analytics</summary>

| Create an account | Create a workspace |
| --- | --- |
| [![Registration form](docs/beta/register.png)](docs/beta/register.png) | [![First workspace creation](docs/beta/workspace.png)](docs/beta/workspace.png) |

[Email verification](docs/beta/verification.png) used a private test mailbox. The workspace view below shows rehearsal activity. Platform analytics require a separate grant and a reviewed cohort. The [opt-in timing study](docs/SAAS_BETA.md) compares matched tasks and records correctness and corrections. No real adoption or productivity gains have been measured.

[![Workspace analytics with a synthetic activity series](docs/beta/analytics.png)](docs/beta/analytics.png)

</details>

## Architecture

One Docker web service serves React and FastAPI from the same origin. PostgreSQL holds project state, versioned evidence, workflow checkpoints and approval receipts.

[![React sends authenticated requests to the FastAPI modular monolith backed by PostgreSQL](docs/diagrams/architecture.svg)](docs/diagrams/architecture.svg)

| Decision | How Orchestrix handles it |
| --- | --- |
| [What did the engineer ask?](docs/diagrams/workflow.svg) | One LangGraph workflow routes planning, questions and reports. Typed tools validate inputs. Ambiguity can stop execution for clarification. |
| [What will the blocker affect?](docs/diagrams/impact.svg) | Breadth-first traversal counts each reachable task once and returns a shortest dependency path. Missing schedule data stays unknown. |
| [Can the reviewer inspect the source?](docs/diagrams/evidence.svg) | Retrieval filters by current access before ranking. Citations pin the source version and excerpt offsets. The backend rechecks permission on inspection. |
| [Who can change the plan?](docs/diagrams/approval.svg) | Approval sits outside the agent. A database transaction locks the project, checks the manager, version and evidence, then commits the decision, changes and audit together. |
| [What reaches the live service?](docs/diagrams/delivery.svg) | GitHub Actions verifies changes. Render builds an approved Git revision manually. The live demonstration uses Neon Free over verified TLS. |

<details>
<summary>View all five supporting diagrams</summary>

![Bounded LangGraph execution](docs/diagrams/workflow.svg)
![Downstream impact and unaffected work](docs/diagrams/impact.svg)
![Retrieval and citation checks](docs/diagrams/evidence.svg)
![Manager review and atomic approval](docs/diagrams/approval.svg)
![CI, manual delivery and hosted topology](docs/diagrams/delivery.svg)

</details>

## Engineering evidence

Results from the [accepted Phase 6 implementation](docs/RELEASE_REVIEW.md#engineering-acceptance-on-1-january-2027). The two CI badges above link to those runs.

| Verification | Result |
| --- | --- |
| [Backend and PostgreSQL](https://github.com/sujayv26/Orchestrix/actions/runs/53160224820) | **353 passed**, 5 optional skips, **93%** line coverage |
| [Frontend and browsers](https://github.com/sujayv26/Orchestrix/actions/runs/53160224894) | **47** Vitest passes and **72** Playwright passes across Chromium, Firefox and WebKit, including 6 dedicated SaaS cases |
| [Offline AI evaluation](docs/DEVELOPMENT.md#run-the-offline-ai-evaluation) | **40** cases passed. The mock planner matched **11/11** expected planning labels. |
| [Retrieval experiment](docs/RAG_DESIGN.md#reproducible-comparison) | Recall@5 on 20 answerable synthetic queries was 77.5% for keyword search and 90% for optional hybrid search. |
| [Recovery rehearsal](docs/RELEASE_REVIEW.md#neon-rehearsal-on-2-january-2027) | Two isolated restores matched 21 table counts and 263 validated constraints. Upgrades passed on blank and populated PostgreSQL 18 databases. |

Offline fixtures measure reproducible behavior. Live model quality, cost and hosted beta capacity remain unmeasured.

## Technology stack

| Layer | Implementation |
| --- | --- |
| ![React](docs/brand/react.svg) | **Frontend** · TypeScript, Vite and React Flow with paper and graphite themes |
| ![FastAPI](docs/brand/fastapi.svg) | **Backend** · Python, Pydantic, role checks, server sessions and CSRF protection |
| ![LangGraph](docs/brand/langgraph.svg) | **Agentic AI** · Typed tools, recovery, retrieval-augmented generation and optional local embeddings |
| ![PostgreSQL](docs/brand/postgresql.svg) | **Data** · SQLAlchemy, psycopg, Alembic, Neon and optional pgvector |
| ![Playwright](docs/brand/playwright.svg) | **Testing** · Pytest, Vitest, cross-browser journeys and offline evaluation |
| ![Docker](docs/brand/docker.svg) | **DevOps** · GitHub Actions, Trivy, Render and optional local Prometheus and Grafana |

## Getting started

**Hosted walkthrough** · [Sign in as an authorized viewer](https://orchestrix-portfolio-6g4s.onrender.com), open **Checkout reliability**, then select **Authentication** under **Dependencies**. In **Intelligence**, ask *What evidence supports Authentication?* Open a citation and compare its version with the answer.

**Local walkthrough** · With Docker Compose and PowerShell, run these commands from the repository root against a fresh disposable demo. Keep the generated values local.

```powershell
$env:ORCHESTRIX_DATABASE_PASSWORD = [guid]::NewGuid().ToString("N")
$demo = @("compose", "-p", "orbit-lab", "-f", "compose.demo.yaml")
docker build -t orchestrix:p5 .
docker @demo up --wait
$env:DEMO_OWNER_PASSWORD = [guid]::NewGuid().ToString("N")
$env:DEMO_VIEWER_PASSWORD = [guid]::NewGuid().ToString("N")
Get-Content ops/portfolio.py -Raw | docker @demo exec -T -e DEMO_OWNER_PASSWORD -e DEMO_VIEWER_PASSWORD web python -
```

Open [localhost](http://127.0.0.1:18055) with the synthetic identity `viewer@orchestrix.invalid` and the generated viewer password. [Demo lifecycle and teardown](ops/README.md#seed-and-review) · [Development setup](docs/DEVELOPMENT.md) · [API reference](docs/API_CONTRACT.md)

## Engineering ownership

**Sujay V.** owns product direction, architecture decisions, milestone planning, implementation review and release acceptance. The work includes designing tenant permissions and approval transactions, evaluating retrieval, testing failure recovery and managing the restricted deployment. AI tools assisted with implementation, tests, debugging and documentation.

## Current limits

- The demo uses keyword retrieval, simulated issue data and a mock planner. Ambiguous task references and weak evidence matches still need review. Live LLM evaluation and [GitHub App verification](docs/GITHUB_IMPORT.md) remain open.
- The free service has intermittent cold-start failures. Backup custody, image distribution, outstanding package advisories, hosted rollback, load testing, privacy and manual accessibility checks remain [release gates](docs/DEPLOYMENT.md#isolated-deployment-gates).
- The repository is public. The owner has not selected a redistribution license.

[Engineering index](docs/README.md) · [Architecture](docs/ARCHITECTURE.md) · [LangGraph](docs/AGENT_ORCHESTRATION.md) · [Security](docs/SECURITY.md) · [Release review](docs/RELEASE_REVIEW.md) · [Progress](docs/PROGRESS_TRACKER.md)
