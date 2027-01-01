<p align="center"><img src="frontend/public/orchestrix.svg" width="80" alt="Royal Orbit"></p>
<h1 align="center">Orchestrix</h1>
<p align="center"><strong>Trace a blocker from the first report to an approved project change.</strong></p>
<p align="center"><a href="https://orchestrix-portfolio-6g4s.onrender.com">Open live demo</a> · <a href="ops/README.md">Run locally</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="docs/AGENT_ORCHESTRATION.md">LangGraph</a> · <a href="docs/README.md">Engineering guide</a></p>

An engineer reports that authentication is blocked. Which release tasks depend on it? What evidence supports the report? Who can change the plan?

Orchestrix helps engineering teams answer those questions. It turns a brief or blocker into a reviewable proposal, traces dependencies and shows the exact source excerpts. A manager reviews the diff before PostgreSQL records the change and its audit history.

**Viewer access** · Ask Sujay for private viewer access. The free service can take a minute to wake. If you see a 502, wait and refresh. Open **Checkout reliability**, select **Authentication** under Dependencies, then ask Intelligence **What evidence supports Authentication?**

The demo uses synthetic issues, keyword retrieval and an offline mock model. LangGraph, permissions, graph traversal and approval transactions run against Neon PostgreSQL. Only a manager can apply changes.

![Dependency workspace showing one blocked task, two branches and independent work](docs/portfolio/graph.png)

*Hosted walkthrough · Authentication reaches five downstream tasks. Marketing and payment instrumentation stay outside the impact set.*

**SaaS candidate** / [Review the verified-account journey, team invitations and private analytics](docs/SAAS_BETA.md). The [merged candidate](https://github.com/sujayv26/Orchestrix/pull/31) has a separate operating mode. The hosted demo stays restricted. Public registration and external mail remain off. All pilot examples are synthetic.

## How a decision moves through the system

![React, FastAPI services and PostgreSQL in the single-origin build](docs/diagrams/architecture.svg)

1. **Interpret.** One bounded LangGraph workflow routes planning, questions and reports. Typed tools return a draft, an answer or a request for clarification. An interrupted plan can resume only for the original actor.
2. **Calculate.** Python traverses the directed task graph breadth-first, counts each reachable task once and returns a shortest path. It rejects cycles and leaves dates unestimated when schedule data is missing.
3. **Verify.** Permission-aware retrieval filters sources before ranking and rechecks immutable versions and excerpt offsets. A matching phrase is a lead for the reviewer.
4. **Decide.** Approval lives outside the graph. The backend locks the project, rechecks the manager, version and required evidence, then commits the decision, changes and audit record together.

![LangGraph tool paths for planning, question answering and reports](docs/diagrams/workflow.svg)

<details>
<summary>Inspect the running application · cited answer, tablet review queue and mobile layout</summary>

![Question with issue 42 version 2 and measured workflow steps](docs/portfolio/answer.png)

[Manager review and evidence](docs/portfolio/studio.png) · [Tablet review queue](docs/portfolio/review.png) · [Mobile Intelligence](docs/portfolio/mobile.png) · [Approval transaction](docs/diagrams/approval.svg) · [Retrieval path](docs/diagrams/evidence.svg)

</details>

## Engineering evidence

| Check | Observed result |
|---|---|
| [Hosted verification](docs/RELEASE_REVIEW.md#database-and-hosting) | A restricted viewer traced five downstream tasks and inspected a pinned citation. A separate synthetic project passed approval and audit checks. |
| [Backend and PostgreSQL](https://github.com/sujayv26/Orchestrix/actions/runs/53160224820) | 353 passed, 5 optional skips, 93% line coverage |
| [React and browser CI](https://github.com/sujayv26/Orchestrix/actions/runs/53160224894) | 47 Vitest tests and 72 Playwright passes across two configurations on Chromium, Firefox and WebKit |
| [Offline evaluation](docs/DEVELOPMENT.md#run-the-offline-ai-evaluation) | 40 cases passed, zero recorded security failures. Question intent, facts and grounding each scored 6/6. |
| [Mock planning](https://github.com/sujayv26/Orchestrix/actions/runs/53160224820) | All 11 planning labels matched on the offline fixture set. Ambiguous real-world references still need human review. |
| [Retrieval comparison](docs/RAG_DESIGN.md#reproducible-comparison) | Recall@5 on 20 answerable synthetic queries was 77.5% for keyword search and 90% for optional hybrid search. |
| [Local container](docs/PROGRESS_TRACKER.md#10-phase-5--devops-and-release) | p95 for 20 calls per route was 34.8 ms for graph reads, 56.1 ms for search and 96.7 ms for reports. A backup restored into a separate database. |

These small fixtures measure offline behavior. They establish no live LLM accuracy or production capacity.

## Run locally

With Docker Compose and PowerShell, start a disposable database and the single-origin image from the repository root.

```powershell
$env:ORCHESTRIX_DATABASE_PASSWORD = [guid]::NewGuid().ToString("N")
$demo = @("compose", "-p", "orbit-lab", "-f", "compose.demo.yaml")
docker build -t orchestrix:p5 .
docker @demo up --wait
$env:DEMO_OWNER_PASSWORD = [guid]::NewGuid().ToString("N")
$env:DEMO_VIEWER_PASSWORD = [guid]::NewGuid().ToString("N")
Get-Content ops/portfolio.py -Raw | docker @demo exec -T -e DEMO_OWNER_PASSWORD -e DEMO_VIEWER_PASSWORD web python -
```

Open [Orchestrix locally](http://127.0.0.1:18055) and sign in as `viewer@orchestrix.invalid` using the generated viewer password. Try **What evidence supports Authentication?** in Intelligence. [Demo and teardown](ops/README.md#seed-and-review) · [Development setup](docs/DEVELOPMENT.md) · [API reference](docs/API_CONTRACT.md)

## Engineering ownership

**Sujay V.** owns the product direction, architecture decisions, milestone reviews and acceptance criteria. Development used AI assistance for implementation, testing, debugging and documentation. Key decisions include keeping one modular monolith, separating model interpretation from graph algorithms and requiring transactional human approval.

| Area | Tools and skills |
|---|---|
| Backend and data | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, concurrency control |
| AI and retrieval | LangGraph, structured outputs, grounded Q&A, evaluation design, optional local embeddings and pgvector |
| Interface | React, TypeScript, Vite, React Flow, accessible keyboard workflows |
| Delivery | Docker, GitHub Actions, Trivy, Render, Neon, Pytest, Playwright, Prometheus and Grafana |

**Release limits.** Ambiguous task references and weak source matches remain possible. Live GitHub access (BLK-002), live model quality and cost, full accessibility review, production load and operational recovery remain open. See [deployment policy](docs/DEPLOYMENT.md) and [release review](docs/RELEASE_REVIEW.md). The owner has not selected a redistribution license.
