# Orchestrix — Technology Stack

## 1. Technology selection principles

- Prioritize Python as the primary programming language.
- Start with a modular monolithic architecture.
- Minimize unnecessary infrastructure and dependencies.
- Prioritize security, maintainability and testability.
- Introduce advanced technologies only when justified by product requirements.
- Pin compatible dependency versions during implementation.
- Record significant technology decisions and alternatives.

## 2. Frontend stack

| Technology | Purpose |
|---|---|
| React | Component-based user interface |
| TypeScript | Type-safe frontend development |
| Vite | Frontend development and build tooling |
| Tailwind CSS | Responsive styling |
| React Router | Client-side navigation |
| TanStack Query | API data fetching and server-state management |
| React Flow | Interactive task dependency visualization |

React is the sole application frontend. FastAPI provides JSON APIs and redirects for [old bookmarks](API_CONTRACT.md#browser-bookmarks). The Milestone 2.5 Jinja2 renderer has been retired.

## 3. Backend stack

| Technology | Purpose |
|---|---|
| Python 3.11 | Primary application programming language |
| FastAPI | REST API development |
| Pydantic | Request, response and AI output validation |
| Uvicorn | ASGI application server |
| SQLAlchemy | Object-relational mapping |
| Alembic | Database schema migrations |
| Psycopg | PostgreSQL connectivity |
| HTTPX | External HTTP requests and API testing |

Organize the backend into API routes, schemas, models, repositories, services, security and AI modules.

## 4. Database stack

### PostgreSQL

Primary relational database for:

- Users and workspaces.
- Memberships and permissions.
- Projects and tasks.
- Task dependencies.
- Project documents.
- Change proposals.
- Audit events.
- Project version tracking.

PostgreSQL is selected because it supports relational constraints, transactions, structured data and reliable persistence.

### pgvector

Introduce pgvector only in a separately approved semantic retrieval extension for:

- Embedding storage.
- Semantic similarity search.
- Evidence retrieval.
- Hybrid retrieval experiments.

Start with keyword retrieval and introduce vector retrieval after establishing a measurable baseline.

Do not require the pgvector extension, vector columns or indexing in core MVP migrations.

Milestone 3.4 uses the optional `semantic` dependency extra with ONNX Runtime `1.32.0`, Tokenizers `0.23.3`, NumPy `2.4.6`, and pgvector Python `0.5.1` from the lockfile. The optional Compose profile pins PostgreSQL 17 with pgvector `1.0.0`. The standard install and migration track require neither the extra nor pgvector. [Semantic runtime decision](RAG_DESIGN.md#28-milestone-34-technical-decision)

## 5. AI and LLM stack

| Component | Purpose |
|---|---|
| LLM provider SDK | Natural language interpretation and plan generation |
| Pydantic schemas | Structured AI output validation |
| Embedding model | Document vector representation |
| pgvector | Semantic evidence retrieval |
| Prompt templates | Reproducible AI instructions |
| Python evaluation scripts | AI quality and performance measurement |
| LangGraph | Resumable and human-in-the-loop agent workflows |

The LLM and embedding providers will be finalized during the relevant development phase based on structured-output support, cost, quality, privacy and availability.

Maintain a provider abstraction to avoid unnecessary dependence on a single model provider.

Milestone 3.1 locks the official OpenAI Python SDK at `3.74.1` for Python 3.11. The SDK implements the optional Responses adapter and supplies HTTPX2 `2.18.1`. The test group declares HTTPX2 explicitly so tests can intercept SDK requests at its transport boundary. The existing HTTPX dependency still serves the FastAPI integration tests. Pydantic validates the application response type. The deterministic mock remains the default while the paid provider, model and usage budget await approval. [OpenAI SDK 3.74.1](https://github.com/openai/openai-python/releases/tag/v3.74.1) · [HTTPX2 transport guide](https://github.com/openai/openai-python/blob/main/httpx2.md)

Phase 4.4 pins LangGraph 1.3.6 for Python 3.11. One orchestrator handles typed routing, clarification and safe recovery across existing services. Tracing is disabled. No remote graph service, live model or extra database is required.

## 6. Graph and scheduling technologies

Use Python data structures and algorithms for the initial dependency engine:

- Adjacency lists.
- Breadth-first search.
- Depth-first search where appropriate.
- Cycle detection.
- Topological sorting.
- Dependency path reconstruction.
- Slack-based schedule impact calculations.

The graph engine must remain deterministic, testable and independent of the LLM.

A specialized graph database is not required for the MVP.

## 7. Authentication and security

- Use established authentication and password-hashing libraries.
- Use local email and passwords with Argon2id and server-managed opaque sessions.
- Enforce role-based access control in the backend.
- Apply workspace-scoped database queries.
- Validate API and AI inputs with Pydantic.
- Store secrets in environment variables or approved secret-management services.
- Use HTTPS in deployed environments.

Milestone 1.4 uses argon2-cffi 25.1.0 for password hashing and PostgreSQL for revocable opaque sessions and workspace memberships. External identity fields allow a future provider integration.

## 8. Background processing and caching

| Technology | Purpose | Adoption |
|---|---|---|
| Redis | Caching and job broker | When required |
| Celery | Asynchronous background jobs | When required |

Potential use cases include document ingestion, GitHub imports, report generation and long-running AI workflows.

Do not introduce Redis or Celery before synchronous processing becomes a measured limitation.

## 9. Testing stack

| Technology | Purpose |
|---|---|
| pytest | Python unit and integration testing |
| HTTPX | FastAPI endpoint testing |
| pytest-cov | Test coverage measurement |
| Vitest | Frontend unit testing |
| React Testing Library | Frontend component testing |
| Playwright | End-to-end browser testing |
| Python evaluation scripts | AI and RAG evaluation |

Use a dedicated test database with reproducible fixtures.

## 10. Code quality and development tools

| Technology | Purpose |
|---|---|
| Ruff | Python linting and formatting |
| mypy | Python static type checking |
| ESLint | Frontend linting |
| Prettier | Frontend code formatting |
| Git | Version control |
| GitHub | Repository hosting and collaboration |
| Conventional Commits | Structured commit history |
| VS Code | Development environment |
| Codex | AI-assisted development |

All generated code must be reviewed and validated regardless of whether it is written manually or with AI assistance.

## 11. DevOps and deployment stack

| Technology | Purpose |
|---|---|
| Docker | Application containerization |
| Docker Compose | Local multi-service environments |
| GitHub Actions | Continuous integration and delivery |
| Structured Python logging | Application observability |
| Health-check endpoints | Service availability monitoring |

Select the hosting platform during deployment planning.

Advanced monitoring technologies such as Prometheus, Grafana and OpenTelemetry may be introduced when justified.

## 12. Technology adoption matrix

| Technology | Phase |
|---|---|
| Python, FastAPI, Pydantic | Phase 1 |
| PostgreSQL, SQLAlchemy, Alembic | Phase 1 |
| Git, GitHub, pytest, Ruff | Phase 1 |
| Python graph algorithms | Phase 2 |
| Basic review interface | Phase 2 |
| LLM provider and structured outputs | Phase 3 |
| Embeddings and pgvector | Optional extension after the Phase 3 keyword baseline, with separate scope approval |
| React, TypeScript and frontend tooling | Phase 3 |
| GitHub API integration | Phase 4 |
| LangGraph | Phase 4.4, local execution |
| Redis and Celery | As required |
| Backend CI and disposable PostgreSQL tests | Phase 1 |
| Frontend CI | When the Phase 3 frontend exists |
| Local Docker containers | Incrementally when needed |
| Final artifacts, hosted deployment, recovery and monitoring | Phase 5, from a validated core MVP |

## 13. Technologies excluded from the initial MVP

- Kubernetes.
- Dedicated graph databases.
- Distributed microservices.
- Apache Kafka.
- Custom LLM training.
- Custom embedding model training.
- Complex multi-agent frameworks without a demonstrated need.

These exclusions reduce operational complexity and allow focus on the core product.

## 14. Dependency management

- Use isolated Python virtual environments.
- Maintain reproducible backend dependency versions.
- Maintain frontend dependency lockfiles.
- Review dependency compatibility before installation.
- Avoid duplicate libraries serving the same purpose.
- Perform dependency security checks.
- Document significant dependency upgrades.

## 15. Open technology decisions

- LLM provider and model.
- Embedding provider and model.
- Cloud hosting platform.
- Document storage and retention strategy.
- Production monitoring tools.

Finalize these decisions before implementing their respective modules.

---
