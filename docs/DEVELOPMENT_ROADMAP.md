# Orchestrix — Development Roadmap

## 1. Development methodology

Orchestrix will follow incremental, milestone-driven development with clearly defined requirements, automated testing, meaningful Git commits and acceptance criteria.

Each phase must pass its completion criteria before progressing to dependent phases.

The estimated development duration is 11 weeks, excluding pre-development planning. The timeline may change depending on implementation complexity and test results.

## 2. Phase 0 — Pre-development planning

### Objectives

Establish a complete product and technical blueprint before implementation.

### Tasks

- Create all 20 Markdown documentation files.
- Finalize product vision and PRD.
- Finalize development roadmap.
- Select technology stack.
- Design system architecture.
- Define database schemas.
- Prepare API contracts.
- Define AI workflows and RAG architecture.
- Design frontend screens and interactions.
- Establish security and testing requirements.
- Establish coding standards and Git workflow.
- Define deployment strategy.
- Finalize AGENTS.md.
- Review all documentation for consistency.

### Acceptance criteria

- All 20 documentation files are reviewed and approved.
- MVP scope is clearly defined.
- Technical decisions and unresolved questions are documented.
- Development instructions are ready for Codex.

### Status

In progress.

## 3. Phase 1 — Backend foundation

### Timeline

Weeks 1–2.

### Milestone 1.1 — Repository initialization

- Initialize Git repository.
- Configure authorized GitHub remote.
- Establish branch and Conventional Commit policies.
- Create .gitignore and environment configuration templates.
- Initialize backend project structure.

### Milestone 1.2 — Backend setup

- Configure Python virtual environment.
- Install approved dependencies.
- Initialize FastAPI.
- Configure application settings.
- Implement health-check endpoint.
- Establish structured logging and error handling.
- Introduce database-free backend lint, type and test CI. Add PostgreSQL CI services and migration validation during Milestone 1.3.

### Milestone 1.3 — Database foundation

- Configure PostgreSQL.
- Configure SQLAlchemy and Alembic.
- Create users, workspaces, memberships, projects and tasks.
- Implement database constraints.
- Create and verify migrations.
- Add reproducible seed data.
- Check PostgreSQL in `/ready` and run real PostgreSQL integration tests in CI.

### Milestone 1.4 — Authentication and authorization

- Implement local email and password authentication with Argon2id and opaque server-managed browser sessions.
- Implement role-based access control.
- Enforce workspace isolation.
- Bootstrap the first administrator on workspace creation. Implement separate administrator grants, membership management, safe revocation and last-administrator protection.
- Persist workspace administration history and membership-driven task assignment changes. Phase 2 adds proposal decisions and the project audit workflow.
- Protect API endpoints.
- Write authorization tests.

### Milestone 1.5 — Project and task management

- Implement project CRUD operations.
- Implement task CRUD operations.
- Implement input validation.
- Establish project plan version tracking and shared mutation concurrency using X-Expected-Project-Version. Verify manual edits, archive and assignment changes.
- Write API integration tests.

### Acceptance criteria

- Backend starts successfully.
- Database migrations work on a fresh database.
- Authorized users can manage projects and tasks.
- Unauthorized and cross-workspace operations are rejected.
- Relevant automated tests pass.

### Example commits

- chore(repo): initialize project structure
- feat(api): initialize FastAPI application
- feat(db): configure PostgreSQL and migrations
- feat(auth): implement authentication
- feat(rbac): enforce workspace access control
- feat(tasks): implement task management endpoints
- test(security): verify workspace isolation

## 4. Phase 2 — Dependency engine and approval workflows

### Timeline

Weeks 3–4.

### Milestone 2.1 — Dependency management

- Create dependency models and APIs.
- Validate directed task relationships.
- Reject duplicate and cross-project dependencies.
- Prevent circular dependencies.

### Milestone 2.2 — Dependency analysis engine

- Implement breadth-first search.
- Identify downstream affected tasks.
- Implement dependency path tracking.
- Implement topological sorting where required.
- Distinguish potential risk from actual schedule impact.
- Handle missing scheduling estimates.

### Milestone 2.3 — Proposal system

- Define structured proposal schemas.
- Create manual or fixed test proposals.
- Implement proposal state transitions.
- Store proposed changes and source references.
- Display differences between current and proposed states.

### Milestone 2.4 — Human approval

- Implement manager approval, rejection and requests for changes. Define draft validation and submission, linked revision and stale refresh, and immutable reviewed payloads.
- Validate project versions.
- Prevent stale proposals from overwriting current data.
- Implement transactional change application.
- Prevent duplicate approval execution.

### Milestone 2.5 — Audit and review interface

- Create audit event records.
- Implement basic task and dependency visualization.
- Create proposal review interface.
- Display affected tasks and supporting evidence from reproducible fixtures. Real project evidence is delivered in Phase 3.

### Acceptance criteria

- Blocking A in A → B → C identifies B and C.
- Independent task D remains unaffected.
- Circular dependencies are rejected.
- Manager approval is required before proposed changes are applied.
- Duplicate approvals produce one committed change.
- Stale proposals return a conflict.
- Applied changes generate audit events.

### Example commits

- feat(graph): implement downstream dependency traversal
- feat(graph): prevent circular dependencies
- feat(proposals): implement structured change proposals
- feat(approval): enforce version-controlled approvals
- feat(audit): record project change history
- test(approval): verify concurrent approval safety

## 5. Phase 3 — AI planning, keyword retrieval and frontend

### Timeline

Weeks 5–7.

### Milestone 3.1 — AI integration

- Select and configure the approved LLM provider.
- Implement provider abstraction.
- Design structured output schemas.
- Implement prompt templates.
- Configure timeouts and controlled error handling.

### Milestone 3.2 — AI planner

- Convert project briefs into structured task proposals.
- Interpret natural language blocker reports.
- Resolve task references.
- Request clarification for ambiguous inputs.
- Validate generated tasks, dates, owners and dependency edges.

### Milestone 3.3 — Evidence management

- Store versioned project notes.
- Associate proposals with source documents.
- Implement permission-filtered keyword search.
- Preserve source identifiers and excerpts.

### Milestone 3.4 — Optional semantic and hybrid retrieval

- Implement document chunking.
- Generate embeddings.
- Configure pgvector.
- Implement permission-filtered semantic retrieval.
- Compare keyword and semantic retrieval.
- Introduce hybrid retrieval if evaluation justifies it.

This extension requires separate scope approval. Its embeddings and pgvector migrations are outside the required MVP path.

### Milestone 3.5 — AI evaluation

- Create synthetic project notes and labelled questions.
- Measure retrieval Recall@5.
- Measure grounding and unsupported claims.
- Test hallucinated references.
- Test malicious document instructions.
- Test provider failures and manual fallback.
- Record actual latency, token usage and cost measurements.

### Milestone 3.6 — Frontend enhancement

- Implement React-based interface if approved.
- Connect project and task functionality.
- Build dependency graph visualization.
- Build AI planning and blocker reporting forms.
- Build the project dashboard and evidence-backed proposal review screens.
- Add frontend CI and verify accessibility and the primary end-to-end workflow.
- Expose authorized manual fallback and retry using preserved original inputs.

### Acceptance criteria

- AI produces validated structured proposals.
- Unknown task and source references are rejected.
- Ambiguous requests trigger clarification.
- Recommendations include supporting evidence.
- Unauthorized documents are excluded from retrieval and AI context.
- AI failure does not corrupt approved project data.
- Core MVP workflow passes integration, end-to-end, security and applicable accessibility checks using permission-filtered keyword retrieval.

### Example commits

- feat(ai): integrate structured LLM responses
- feat(planner): generate project task proposals
- feat(rag): implement permission-filtered document retrieval
- feat(ui): build proposal review dashboard
- test(ai): evaluate grounding and invalid references
- test(rag): verify cross-workspace retrieval isolation

### Consolidated Phase 3.7 — Frontend experience and dependency intelligence

The accepted offline MVP on main remains the functional baseline. The owner approved the 3.7.1 audit and Royal Orbit design review. The owner accepted 3.7.2 and authorized 3.7.3 as the final refinement on `feat/frontend-experience`.

1. A — Royal Orbit branding, role-aware navigation and an engineering dashboard using authorized project reads.
2. B — Readable React Flow graph, connected groups, search, filters, accessible alternatives and directional navigation.
3. C — Task inspection, version-aligned impact paths and responsive selection. Validate on disposable data and submit for hands-on review.

Keep the existing backend contracts, mock planner and keyword retrieval. 3.7.3 covers identity and workspace consistency, connected planning and review, then integrated QA and an open PR. Stop for owner acceptance before merging, later phases or deployment.

## 6. Phase 4 — Integrations and reporting

### Timeline

Weeks 8–9.

### Priority

Optional extension. The owner accepted Milestones 4.1–4.3 within their implemented, offline-verified scope. See [Phase 4 closure](PROGRESS_TRACKER.md#phase-4-closure) for the verification results and outstanding release gates. See [Phase 5 closure](PROGRESS_TRACKER.md#phase-5-closure) for the later portfolio approval.

### Milestone 4.1 — GitHub integration and read-only issue import

- Configure read-only GitHub integration.
- Import authorized repository issues.
- Keep imports in project-scoped issue records. No automatic task conversion or GitHub writes.
- Prevent duplicate imports.
- Handle integration errors.

### Milestone 4.2 — Synchronization and permission-aware retrieval

- Let authorized managers synchronize bounded batches of new, edited, closed and reopened issues. Keep immutable versions and advance the cursor only with a committed batch.
- Check project and repository access before ranking evidence, inspecting citations or applying a proposal. Preserve the original version and require fresh review for changed required evidence.
- Verify the issue-to-proposal path with synthetic GitHub responses and disposable PostgreSQL. Live GitHub access remains a separate release gate (BLK-002).

### Milestone 4.3 — Evidence-grounded reporting and project Q&A

- Generate evidence-backed project summaries.
- Generate a current report on demand with a rolling seven-day activity summary for managers.
- Summarize applied proposals and official edits by event type. Explain potential dependency impact using current blocker paths.
- Respect workspace roles and current source grants.
- Answer project questions with authorized evidence and explicit gaps. [Offline review scenario](PROJECT_INTELLIGENCE.md)

### Acceptance criteria

- GitHub imports are read-only and repeatable without duplicate records.
- Reports use authorized project information.
- Generated summaries are evidence-backed.
- Retrieval and answers preserve existing security and approval requirements.

### Example commits

- feat(integrations): implement read-only GitHub issue import
- feat(reporting): generate evidence-backed project summaries
- feat(retrieval): scope synchronized sources to permitted projects

### Milestone 4.4 — Agentic orchestration (closed)

The owner accepted this extension within its implemented, offline-verified scope. [PR #24](https://github.com/sujayv26/Orchestrix/pull/24) merged at `2368784`. See the [gap review and design](AGENT_ORCHESTRATION.md) and [closure evidence](PROGRESS_TRACKER.md#phase-44-closure).

1. Verified the accepted baseline and classified engineering gaps.
2. Routed planning, blockers, questions and reports through one local LangGraph workflow using scoped PostgreSQL receipts, deterministic services and manager review.
3. Exposed measured tool activity, clarification and recovery in Planning and Intelligence.
4. Ran the unchanged offline benchmark and separate held-out tests. Verified isolation, recovery, migration parity, automated browser accessibility checks and hosted CI.

Task ambiguity and evidence relevance remain known limitations. BLK-002, live LLM quality and cost evaluation, manual accessibility verification, production load testing and production recovery remain open.

### Frontend consolidation (closed)

Following Phase 4.4, the owner accepted [PR #26](https://github.com/sujayv26/Orchestrix/pull/26). React now handles the full review workflow. Classic Review bookmarks redirect to React, and the existing FastAPI services continue to enforce permissions and manager approval. See the [parity and verification record](PROGRESS_TRACKER.md#frontend-consolidation). The release gates above remain open.

## 7. Phase 5 — DevOps, testing and deployment

**Closed for the synthetic portfolio demonstration.** The owner accepted the hosted offline-provider scope in [PR #28](https://github.com/sujayv26/Orchestrix/pull/28). [PR #29](https://github.com/sujayv26/Orchestrix/pull/29) aligned the existing manual service with `main`. The original plan below includes broader release criteria. Staging, production recovery, a release tag and public visibility remain outside this acceptance. See [verification and limitations](RELEASE_REVIEW.md).

### Timeline

Weeks 10–11.

### Milestone 5.1 — Containerization

- Finalize Docker configuration introduced incrementally during development.
- Configure local development services.
- Establish environment-specific configuration.
- Prevent secrets from being included in container images.

### Milestone 5.2 — CI/CD

- Extend existing GitHub Actions checks into the approved release pipeline.
- Automate linting and testing.
- Validate database migrations.
- Build container images after successful checks.
- Configure approved deployment workflow.

### Milestone 5.3 — Security and performance validation

- Execute complete security test suite.
- Conduct controlled API load testing.
- Measure retrieval latency.
- Test concurrent approvals.
- Test AI provider failure recovery.
- Verify backup and restoration procedures.

### Milestone 5.4 — Deployment

- Deploy to approved staging environment.
- Configure HTTPS and secure database connectivity.
- Configure runtime secrets.
- Establish monitoring and structured logs.
- Verify smoke tests and rollback procedures.

### Milestone 5.5 — Portfolio release

- Prepare reproducible project setup instructions.
- Finalize README and CHANGELOG.
- Create architecture diagrams.
- Record project demonstration.
- Document actual benchmark results.
- Document known limitations.
- Create an approved release tag.

### Acceptance criteria

- Application runs successfully in the deployment environment.
- All mandatory release tests pass.
- No known critical security or data-integrity failures remain.
- Backup and recovery procedures are verified.
- A fresh deployment reproduces the complete demonstration.

### Example commits

- build(docker): containerize application services
- ci(github): automate tests and image builds
- feat(observability): add structured application monitoring
- test(e2e): validate complete approval workflow
- docs(release): document MVP deployment and limitations

### Phase 6 - Controlled SaaS candidate

The owner authorized 6-A public walkthrough, 6-B verified onboarding, 6-C tenant safeguards, 6-D integration readiness, 6-E analytics and 6-F operational review on the feature branch. [Acceptance evidence](PROGRESS_TRACKER.md#phase-6-recovery-ledger) and the [pilot protocol](SAAS_BETA.md) distinguish implementation from live verification. Keep activation, merge, external configuration, spending and deployment behind separate approval.

## 8. Development dependencies

| Phase | Depends on |
|---|---|
| Phase 0 | Approved product concept |
| Phase 1 | Completed documentation |
| Phase 2 | Backend and database foundation |
| Phase 3 | Working dependency and approval engine |
| Phase 4 | Validated core MVP |
| Phase 5 | Stable and tested core MVP release candidate |

Phase 5 may proceed directly from a validated Phase 3 core MVP. Phase 4 and separately approved retrieval extensions are not prerequisites.

## 9. Definition of done

A development task is complete only when:

- Implementation satisfies its acceptance criteria.
- Relevant automated tests pass.
- Security and authorization implications are reviewed.
- Documentation is updated where necessary.
- Git diff is reviewed.
- A meaningful Conventional Commit is created.
- The validated commit is pushed to the authorized branch.
- PROGRESS_TRACKER.md reflects the current status.

## 10. Development control rules

- Implement only the currently approved phase.
- Do not skip foundational modules.
- Do not introduce technologies without a documented requirement.
- Do not implement optional features before core requirements pass.
- Do not claim performance improvements without measurements.
- Do not commit secrets or unrelated changes.
- Prohibit force-pushing shared branches. Require project-owner approval before merging into main unless explicitly delegated.
- Maintain incremental, meaningful GitHub commits throughout implementation.
- Record architectural decisions and deviations.
- Stop at each phase completion gate for review.

## 11. Final release criteria

Orchestrix MVP is ready for release when the mandatory PRD requirements, security checks, dependency analysis tests, approval workflows and deployment validation have passed.

Enhanced features are not required for the MVP release.

---
