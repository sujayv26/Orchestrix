# Orchestrix — System Architecture

## 1. Architecture overview

Orchestrix will initially follow a modular monolithic architecture consisting of a frontend application, a modular FastAPI backend, PostgreSQL database and external AI provider.

Backend modules will have clearly defined responsibilities and interfaces while remaining within one deployable application.

This architecture reduces operational complexity while supporting future extraction of independently scalable services.

## 2. Architecture principles

- Separation of concerns.
- Single source of truth for approved project data.
- Deterministic dependency and scheduling calculations.
- AI-generated proposals rather than autonomous project modifications.
- Human-in-the-loop approval.
- Transactional data consistency.
- Workspace isolation.
- Evidence-backed recommendations.
- Modular and incremental scalability.

## 3. High-level system diagram

Solid arrows show the initial application. Dashed arrows show optional extensions. The services inside FastAPI are modules of one application.

```mermaid
flowchart TB
    Users[Users] --> UI[React frontend]
    UI -->|REST over HTTPS| API
    subgraph Backend["FastAPI modular monolith"]
        API[FastAPI API boundary] --> Auth[Authentication and authorization]
        Auth -->|Authorized operations| Projects[Project and task service]
        Auth -->|Brief or blocker| Planner[AI planner]
        Auth -->|Review| Proposals[Proposal service]
        Auth -->|Manager decision| Approval[Approval service]
        Projects --> Graph[Dependency graph service]
        Graph --> Schedule[Scheduling service]
        Planner --> Evidence[Evidence retrieval service]
        Planner -->|Structured output| Validator[Proposal validator]
        Validator -->|Check edges and impact| Graph
        Validator -->|Validated proposal| Proposals
        Approval -->|Revalidate under transaction| Checks[Approval validation]
        Approval -->|Approved changes| Projects
        Approval --> Audit[Audit service]
        Projects --> Repo[Workspace-scoped repositories]
        Evidence -->|Keyword search| Repo
        Proposals --> Repo
        Approval -->|Transaction| Repo
        Audit --> Repo
    end
    Planner <-->|Permitted context and model output| LLM[External LLM provider]
    Repo --> DB[(PostgreSQL)]
    subgraph Extensions["Optional extensions"]
        Worker[Background worker]
        Integrations[External integrations]
        Vector[pgvector extension]
    end
    Auth -.->|Authorized jobs| Worker
    Worker -.->|Scoped ingestion| Integrations
    Worker -.->|Recheck permissions| Auth
    Evidence -.->|Semantic search via repositories| Repo
    DB -.->|Optional extension| Vector
```

## 4. Presentation layer

The frontend is responsible for:

- Login and workspace selection.
- Project dashboard.
- Task management.
- Dependency graph visualization.
- Project brief submission.
- Blocker reporting.
- Proposal review.
- Evidence visualization.
- Audit history.
- Role-appropriate controls.

The frontend communicates with the backend through REST APIs.

Frontend permission checks improve usability but must never replace backend authorization.

Milestone 2.5 mounts a server-rendered review interface under `/app`. FastAPI pages reuse the session dependency and the same read services as the REST endpoints. Proposal detail, frozen comparison, evidence and the permitted decision are read in one PostgreSQL snapshot. The reviewer and project-authorized proposal owner can see review feedback. Only managers can query project-wide audit history. Jinja escapes HTML content, and the client renders API feedback with text operations. The server sends a same-origin content policy and disables caching of authenticated pages.

Browser mutations call the existing `/api/v1` JSON endpoints with the session-bound CSRF token. Manager decisions preserve the existing project-version checks and transaction boundary. This presentation layer uses the existing database revision `20261221_0006`.

## 5. API layer

The FastAPI API layer is responsible for:

- Receiving HTTP requests.
- Authenticating users.
- Resolving workspace and project context.
- Validating request schemas.
- Enforcing authorization.
- Calling appropriate application services.
- Returning structured responses and errors.

API routes must not contain complex business logic or directly orchestrate uncontrolled AI database writes.

## 6. Application service layer

### 6.1 Authentication service

- Authenticate local users by normalized email and an Argon2id password hash.
- Manage revocable opaque sessions server-side and send the session identifier in a secure browser cookie.
- Resolve current user identity.

Milestone 1.4 implements local credentials and sessions. Each protected request validates its session and looks up current user activity. Workspace authorization reads current membership, role, grant and scope from PostgreSQL.

### 6.2 Authorization service

- Verify workspace membership.
- Enforce role-based permissions.
- Verify resource ownership and access.

### 6.3 Workspace service

- Manage workspaces.
- Manage authorized memberships.
- Enforce tenant boundaries.

### 6.4 Project service

- Manage project lifecycle.
- Maintain project metadata.
- Coordinate project version tracking.

### 6.5 Task service

- Manage task lifecycle.
- Validate task information.
- Enforce project ownership.
- Maintain valid task statuses.

### 6.6 Dependency graph service

- Manage task dependency relationships.
- Detect circular dependencies.
- Calculate downstream impact.
- Reconstruct dependency paths.
- Prevent duplicate affected-task results.

### 6.7 Scheduling service

- Evaluate task duration and prerequisite finish dates.
- Calculate available slack.
- Propose schedule adjustments when information is sufficient.
- Flag missing estimates and scheduling uncertainty.

### 6.8 Document service

- Store versioned project notes and documents.
- Preserve source identity and provenance.
- Manage permitted document access.

`app.evidence.service` stores paste-in notes in the existing `documents` and `document_versions` tables. Notes inherit project visibility. Document writes acquire the workspace and project locks used by proposal decisions. A version append or archival and its audit event commit in the same transaction. The official project plan version advances only for authorized plan mutations.

### 6.9 Retrieval service

- Retrieve relevant project evidence.
- Apply current workspace and project authorization. Documents inherit project access in the MVP.
- Use permission-filtered keyword retrieval for the MVP. Semantic and hybrid retrieval are optional extensions.
- Return source identifiers and excerpts.

`app.evidence.search` uses PostgreSQL full-text search with a GIN index, scoped to active notes and their current versions. It builds exact excerpts from the immutable original content and provides bounded matches to the search API and planning context builder. The planner returns source version IDs and the backend resolves original offsets before staging the draft. The server-rendered Evidence pages inspect original versions using the same access-checked services.

Milestone 3.4 adds a local embedding provider behind optional settings and dependencies. `app.evidence.embeddings` owns one inference slot per process. `app.evidence.semantic` reuses project authorization around inference and publication. `app.evidence.semantic_store` applies exact cosine search in the derived pgvector schema. Hybrid search combines scoped keyword and vector ranks before the planner receives bounded versioned excerpts. The note editor can index the current version, and both readers and planners can fall back to the core keyword path.

### 6.10 AI planning service

- Interpret natural language inputs.
- Generate structured project proposals.
- Resolve task references or request clarification.
- Generate evidence-backed explanations.

The AI planner must not directly modify approved task records.

### 6.11 Validation service

- Validate AI output schemas.
- Verify task references and source identifiers.
- Reject invalid dates and unauthorized resources.
- Validate dependency relationships.
- Detect unsupported or fabricated references.

### 6.12 Proposal service

- Create and store validated proposals.
- Associate proposals with project versions.
- Maintain proposal state.
- Present differences between current and proposed plans.

### 6.13 Approval service

- Verify manager authorization.
- Verify proposal eligibility.
- Validate the current project version.
- Apply approved changes transactionally.
- Prevent duplicate execution.
- Record audit events.

### 6.14 Audit service

- Record important project operations.
- Record approval and rejection decisions.
- Store actor identity, timestamps and correlation identifiers.
- Provide authorized access to decision history.

## 7. Data access layer

The repository layer provides controlled access to PostgreSQL.

Responsibilities:

- Execute workspace-scoped database operations.
- Manage entity persistence and retrieval.
- Apply relevant database constraints.
- Participate in application-controlled transactions.
- Prevent unauthorized cross-workspace queries.

Use SQLAlchemy for persistence and Alembic for schema migrations.

Application services define business rules. Repositories handle persistence rather than owning business decisions.

Milestone 1.3 uses synchronous SQLAlchemy and Psycopg for request sessions, migrations and seeding. This keeps transaction ownership explicit in ordinary Python context managers and uses the same driver in development and CI. Use synchronous handlers or dependencies for future blocking database operations. The asynchronous readiness endpoint dispatches its synchronous probe to a worker thread and bounds its wait.

The FastAPI lifespan owns the engines and disposes them during shutdown. Request dependencies close each session and roll back uncommitted work. Application services define write boundaries with `session.begin()`. Repositories may flush changes and leave commits to the service transaction.

## 8. AI architecture

Milestone 3.1 implements the provider boundary and a standalone synthetic smoke command. Application code defines the request, versioned prompt and Pydantic response schema. The adapter performs the model exchange and returns normalized text, usage or a safe failure. The provider service has no database session, API routes or tools. Milestone 3.2 connects that boundary to an authorized planning workflow with the offline mock and existing proposal lifecycle. Keyword retrieval belongs to Milestone 3.3.

The initial AI subsystem contains:

- LLM provider abstraction.
- Prompt templates.
- Structured output schemas.
- Evidence retrieval.
- Output validation.
- Planning and explanation logic.
- Evaluation scripts.

AI execution flow:

1. Receive an authorized user input.
2. Identify relevant project context.
3. Retrieve permitted evidence.
4. Construct the model request.
5. Generate structured output.
6. Validate output and source references.
7. Execute deterministic dependency analysis.
8. Persist a draft with the original source version and exact evidence references.
9. Validate and submit the draft for human review as a separate authorized action.

Treat retrieved document content as untrusted data rather than executable instructions.

Do not grant the model unrestricted database credentials or project modification tools.

## 9. Dependency graph architecture

Represent each project as a directed acyclic graph.

- Nodes represent project tasks.
- Edges represent prerequisite-to-dependent relationships.
- Graph traversal identifies downstream affected tasks.
- Cycle detection prevents invalid dependencies.
- Visited-node tracking prevents duplicate results.
- Dependency paths provide explainable risk analysis.

For initial development, use PostgreSQL to store dependency relationships and Python to perform graph algorithms.

Milestone 2.1 stores prerequisite-to-dependent edges in `task_dependencies`. For a proposed edge from U to V, the service uses an iterative depth-first search starting at V. Reaching U would close a cycle. The visited set prevents repeated traversal of shared nodes. A project with V nodes and E edges takes up to O(V + E) work to validate, including building the adjacency list.

The service acquires the workspace and project locks before verifying the version, validating tasks and reading the stored graph. It changes the edge, updates the project version and records audit history in one transaction. Archival preserves dependency rows. Active graph retrieval filters archived nodes and their incident edges and uses one PostgreSQL snapshot for the nodes, edges and version.

The analysis engine builds an adjacency list from the active snapshot. Iterative breadth-first search visits each reachable task once and records its predecessor and distance. Visiting outgoing neighbors in UUID order breaks ties between equally short paths. Traversal takes O(V + E) time and O(V) auxiliary space after graph loading and neighbor ordering. Building and sorting adjacency costs O(V + E + Σ d log d), where d is each node's outgoing degree. Reconstructing one path takes time proportional to its length.

Kahn's algorithm tracks incoming edge counts and takes the lowest eligible UUID from a min-heap. It includes independent nodes and rejects a cycle if it cannot order all nodes. This takes O(E + V log V) time and O(V) auxiliary space given the adjacency list. Transactional write-time cycle validation still uses depth-first search.

The impact endpoint uses the same authorized `REPEATABLE READ` snapshot as graph retrieval. Membership, project version, starting task, nodes and edges are read in that snapshot. The service runs Kahn's cycle check and BFS in memory after the snapshot is loaded. It returns structural reachability and marks downstream `todo` and `in_progress` work as potential risk. All paths together can grow quadratically on long chains, so the API checks the path-label count before reconstructing them. The graph and response limits apply to complete results.

The slack helper uses explicit durations with matching units. It computes `max(0, delay - slack)`, preserves minutes, working days or calendar days, and reports insufficient information if either duration is missing. Calendar-based dates and propagation require approved calendar and scheduling inputs.

## 10. Project planning workflow

The `app.planning` module owns interpretation, context construction and durable request outcomes. `app.plans` supplies the consistent graph snapshot and deterministic impact engine. `app.proposals` evaluates operations and persists a validated draft inside the planner's final transaction. The API and existing Jinja review pages provide the user entry points.

Milestone 3.5 adds an offline evaluation entry point under `backend/tests/evaluation/`. It loads versioned expected outcomes, exercises the same FastAPI routes and database fixtures as integration tests, records mock responses before application validation and summarizes the scenario observations in JSON. The evaluator is invoked locally or in CI. Optional retrieval measurements reuse the existing pgvector profile and pinned local model. [Evaluation setup](../README.md#run-the-offline-ai-evaluation)

The first short transaction authorizes the actor, reserves the key, saves the original document version and reads a bounded snapshot. After commit, the planner invokes the provider using detached typed data. A second transaction reauthorizes the actor, checks project and evidence versions, validates operations and saves the outcome with the draft. Both transactions acquire workspace and project locks in the existing order. Provider execution runs outside those transactions. An abandoned reservation expires after two minutes, rejects late publication and permits an explicit retry with a fresh key.

```mermaid
sequenceDiagram
    actor C as Contributor
    participant API as Authenticated API
    participant P as Planner
    participant R as Scoped repositories
    actor M as Manager
    participant A as Approval service
    C->>API: Submit brief and selected source version identifiers
    API->>API: Authorize caller and reserve operation key
    API->>R: Preserve original brief before provider execution
    API->>P: Plan with permitted evidence and current project version
    P-->>API: Structured proposed changes
    API->>R: Validate and save draft with pinned evidence
    API-->>C: Return draft and preserved source reference
    C->>API: Validate and submit draft
    API->>R: Recheck draft and freeze reviewed payload
    M->>API: Open proposal with current authorization
    API-->>M: Return permitted differences and evidence
    alt Approve
        M->>API: Approve with project version header
        API->>A: Reauthorize and apply using project write boundary
        A->>R: Commit changes, version, decision and audit together
    else Reject or request changes
        M->>API: Record decision and reason where required
        API->>R: Commit decision and audit without changing project plan
    end
```

Provider failure returns the authorized saved input reference for retry or manual planning. Material evidence changes or a stale project version require fresh review. Insufficient or restricted required evidence blocks approval.

## 11. Blocker analysis workflow

Example:

Authentication → Checkout → QA.

Marketing is an independent task.

When authentication is delayed:

1. Receive and preserve the original blocker report.
2. Identify the referenced authentication task.
3. Ask for clarification if multiple tasks match.
4. Traverse downstream dependencies.
5. Identify checkout and QA as potentially affected.
6. Exclude marketing from the affected-task list.
7. Evaluate scheduling estimates and slack.
8. Generate an evidence-backed proposal.
9. Present the proposed changes for manager review.

Do not automatically change official deadlines merely because a task is reachable in the dependency graph.

## 12. Proposal lifecycle

```mermaid
stateDiagram-v2
    state "In review" as InReview
    state "Changes requested" as ChangesRequested
    [*] --> Draft
    Draft --> Invalid: Validation fails
    Invalid --> Draft: Correct a pre-review payload
    Draft --> Validated: Validation succeeds
    Validated --> Draft: Edit before submission
    Validated --> InReview: Submit and freeze payload
    InReview --> Applied: Manager approves and application commits
    InReview --> Rejected: Manager rejects
    InReview --> ChangesRequested: Manager records requested changes
    Draft --> Stale: Project base version changes
    Validated --> Stale: Project base version changes
    InReview --> Stale: Project base changes or required evidence materially changes
    InReview --> Invalid: Controlled update after failed revalidation
    Applied --> [*]
    Rejected --> [*]
    ChangesRequested --> [*]
    Stale --> [*]
```

Authorized managers and contributors may correct drafts, validate and submit. Managers alone approve, reject or request changes. A changes request records a nonblank reason and an audit event. Once submitted, the original payload and evidence are immutable even if a later revalidation marks it invalid. Editable invalid drafts are limited to revisions that have never entered review; store the review entry timestamp to distinguish them.

A correction after review, revision of a changes-requested proposal or refresh of a stale proposal creates a new draft ID linked to the original proposal. Revalidate and require an explicit new submission and fresh manager review. Applied, rejected, stale and changes-requested proposals are terminal for that ID. Authorized equivalent retries return the same decision or successor; incompatible decisions and illegal transitions return explicit conflicts. Required evidence that is unavailable or forbidden blocks approval. A material change requires a successor with updated evidence and fresh review. An immaterial source update does not automatically invalidate an otherwise eligible proposal.

Milestone 2.3 supports draft creation, correction, validation, review submission and linked drafts. Each proposal write takes the workspace and project locks before the proposal row lock. Validation uses the locked plan version and simulates task changes, dependency removals, then dependency additions. The combined graph includes retained edges so an archived intermediary cannot hide a proposed cycle. Proposal writes update proposal data and lifecycle audit history. Review submission revalidates the current plan and pins the comparison and source links in the same transaction as the review entry timestamp.

Detail, list and diff reads use a consistent snapshot. A pending proposal based on an older project version appears stale. Stale and reviewed proposals use their saved historical comparison. Refresh creates a draft with a same-project predecessor and the live base version, checks the carried operations and latest permitted sources, and requires explicit validation and submission. Managers can approve, reject or request changes from a current review. Rejecting or requesting changes commits a decision and audit event at the existing plan version.

## 13. Transaction and concurrency architecture

Authorize workspace membership and resource access from live backend state. Within a shared write boundary, synchronize with membership changes and lock affected project records in stable order before proposal records. After the locks, recheck workspace permissions, assignment eligibility, proposal state, current required evidence and version. Versioned manual writes and approval require X-Expected-Project-Version. Repeat cycle validation in the transaction against the locked project graph.

Workspace writes lock the workspace row before reading the actor's grant and the target membership. Revocation and demotion to viewer then lock affected projects by UUID and the corresponding tasks. The same transaction clears current assignments, increments each affected project once and persists audit records. Manual plan writes use the same workspace-to-project-to-task lock order and recheck the actor's membership, assignee eligibility and plan version within the transaction.

For an existing applied decision, check current authorization and evidence before replay. An identical authorized approval retry returns the original applied outcome before comparing its historical request version against the current version. A pending stale proposal returns STALE_PROPOSAL; a mismatched manual precondition returns VERSION_CONFLICT.

Use the same project lock for mutations to evidence versions or availability that could race final approval. Ordinary evidence writes leave the plan counter unchanged.

Apply official project changes, increment the positive monotonic counter once, and persist the applied state, decision and audit event in one transaction. Roll back the complete attempt on failure. After rollback, an authorized separate operation may record invalid or stale state only when the current state still permits that transition. Rejection, requested changes, drafting and ordinary evidence writes do not increment the project version. See DATABASE_SCHEMA.md §9 and API_CONTRACT.md §22.

The approval service reuses the task and dependency write functions inside the caller's project transaction. These functions stage changes and return their audit values. The service creates tasks and resolves temporary references before adding dependencies, and removes edges before adding replacements. It stores the applied ID mapping, ordered operation indexes and official before-and-after values in the single applied audit event. The approval decision and audit record act as the durable outcome for equivalent retries.

Project-version staleness, changed evidence and invalid operations can persist a lifecycle state and its audit event under the same locks during preflight. Preflight performs these transitions before staging official writes. An unexpected failure during application leaves the review in its prior state.

## 14. Security architecture

Enforce security at every boundary:

- User authentication.
- Workspace membership validation.
- Role-based authorization.
- Project-scoped resource access.
- Permission-filtered document retrieval.
- AI input and output validation.
- Manager approval before AI-proposed writes.
- Database integrity constraints.
- Secret management.
- Audit logging.

Prevent information leakage through AI context, API responses, logs, caching and external integrations.

### Agentic orchestration (4.4)

The API adapter passes an authenticated typed command and request-scoped services to [one in-process graph](AGENT_ORCHESTRATION.md#execution-contract). The graph selects existing service operations. Business transactions, permission checks, idempotency and evidence validation remain in the owning modules. Resumption reconstructs context from an immutable source and its PostgreSQL receipt. No new persistent graph state or worker is required.

### Read-only project intelligence (4.3)

The project routes in `app/api/intelligence_routes.py` use the shared session, CSRF and GitHub authorization dependencies. For questions the service first checks project membership, releases the transaction and passes only the bounded question to the offline intent adapter. It then rechecks the session, verifies applicable repository access outside the snapshot and reads current state. No external calls run inside the reporting transaction.

`app/intelligence/service.py` opens a repeatable-read snapshot before resolving the project and role. The existing active graph, counts, latest saved issues, source versions, visible review queue and permitted audit aggregates share that snapshot. Multi-source breadth-first traversal starts from every blocked task and visits each other reachable task once. Sorted UUIDs break equal-distance ties. Counts cover the full bounded graph even when the response shows only a preview.

The plan version identifies the official graph. The snapshot time and source versions matter separately because evidence and proposal activity can change without a plan edit. Reports and answers are generated on demand. They create no database rows, jobs, exports, proposals or approval decisions.

### Manual GitHub import and synchronization (4.1–4.2)

The project GitHub route calls `app/api/github_routes.py`. The service in `app/github` resolves a project-specific operator grant and current membership, then releases the database session's transaction before bounded REST reads. The provider accepts a typed grant rather than a caller-selected URL. After I/O the service revalidates the session and scope. Import writes use the workspace and project locks and persist the snapshot, receipt and audit together. Issue inspection rechecks provider access. Sync uses the same boundary. It reads all issue states in ascending update order, then checks the last committed run under lock before saving the new cursor, receipt, version history and current projection together.

The evidence layer uses a request-local repository access check and a correlated database filter before ranking. Planning can attach authorized immutable versions. Proposal inspection and approval recheck them independently. Neither import nor synchronization invokes planning, changes tasks or writes to GitHub. There is no background worker or webhook. See [data flow and limits](GITHUB_IMPORT.md).

## 15. Deployment architecture

### Local development

- Frontend development server.
- FastAPI backend.
- PostgreSQL container.
- Optional external LLM connection.
- Dedicated test database.

### Staging and production-style demo

- HTTPS entry point.
- Built frontend.
- Containerized FastAPI application.
- Private PostgreSQL database connectivity.
- Runtime-injected secrets.
- Health and readiness checks.
- Structured logs.
- Optional background worker.

```mermaid
flowchart TB
    subgraph Local["Local development"]
        Dev[Developer browser] --> Web[Frontend development server]
        Web -->|API proxy| App[Local FastAPI backend]
        App --> LocalDB[(PostgreSQL container)]
        Tests[Test runner] --> TestApp[Isolated FastAPI test instance]
        TestApp --> TestDB[(Dedicated test database)]
    end
    subgraph Stage["Staging and production-style demo"]
        Browser[User browser] -->|HTTPS| Entry[HTTPS entry point]
        Entry -->|Static assets| Front[Built frontend]
        Entry -->|REST requests| Server[FastAPI container]
        Secrets[Runtime secrets] --> Server
        Server -->|Private connection| PrivateDB[(PostgreSQL)]
        Health[Health and readiness probes] --> Server
        Server --> Logs[Structured logs]
        Server -.->|Optional jobs| Jobs[Optional background worker]
        Secrets -.-> Jobs
        Jobs -.->|Scoped private access| PrivateDB
        Jobs -.-> Logs
    end
    App -.->|Optional HTTPS| Provider[External LLM provider]
    Server -->|HTTPS| Provider
```

The hosting provider remains an open decision.

## 16. Failure handling

| Failure | System response |
|---|---|
| AI provider timeout | Preserve input and allow retry or manual planning |
| Invalid AI output | Reject the output without modifying official data |
| Database transaction failure | Roll back the complete operation |
| Unauthorized request | Deny access without leaking protected information |
| Stale proposal | Return conflict and require fresh review |
| Duplicate approval | Return previously applied outcome |
| Missing scheduling information | Flag uncertainty rather than invent dates |
| Retrieval failure | Report unavailable evidence and preserve existing data |

## 17. Scalability strategy

- Optimize database indexes based on measured queries.
- Measure retrieval and model latency independently.
- Introduce background processing for expensive ingestion.
- Introduce caching only where invalidation can be handled safely.
- Evaluate additional durable workflow storage only if the existing planning receipts cease to meet recovery requirements.
- Extract individual services only when independent scaling or operational requirements justify separation.

Do not claim production scalability without reproducible benchmark results.

## 18. Proposed application directory structure

Document the following planned structure without creating application files:

```
Orchestrix.build/
├── AGENTS.md
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── docs/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── ai/
│   │   ├── prompts/
│   │   └── integrations/
│   ├── migrations/
│   └── tests/
├── frontend/
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── features/
│       ├── hooks/
│       ├── services/
│       └── types/
├── evaluation/
│   ├── datasets/
│   ├── scripts/
│   └── results/
├── scripts/
├── infra/
└── .github/
    └── workflows/
```

Create actual directories incrementally during their approved development phases.

## 19. Architecture decisions

- Modular monolith instead of initial microservices.
- PostgreSQL instead of a separate graph database.
- Deterministic graph traversal instead of LLM-generated dependency calculations.
- Structured proposals instead of autonomous AI modifications.
- Version-controlled transactional approvals.
- Keyword retrieval before semantic retrieval.
- Single planner before multi-agent orchestration.
- Background processing only when justified.

Record alternatives and trade-offs for significant decisions.

## 20. Architecture acceptance criteria

- Every core module has a clearly defined responsibility.
- Data flow is documented from user input through approval.
- Workspace boundaries are explicit.
- AI cannot directly apply project changes.
- Approved changes are atomic and auditable.
- Failure handling preserves data integrity.
- Architecture remains consistent with product requirements and development phases.

---
