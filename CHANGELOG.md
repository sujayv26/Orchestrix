# Changelog

All notable changes to Orchestrix will be documented in this file.

The changelog follows a Keep a Changelog-style structure, and approved application releases will use Semantic Versioning.

## [Unreleased]

### Added

- Packaged the React workspace and FastAPI in one non-root container. Added a private CI candidate, vulnerability scans, an inventory and an isolated PostgreSQL restore drill.
- Added authenticated service and workflow metrics, optional local Prometheus and Grafana, and a [synthetic portfolio setup](ops/README.md) with restricted viewer access.
- Added a [Render Blueprint](render.yaml) for the approved demo target. The [restricted demo](https://orchestrix-portfolio-6g4s.onrender.com) runs on Render Free and Neon. Production sign-off remains open.

- Added [Phase 4.4 orchestration](docs/AGENT_ORCHESTRATION.md) with a single local LangGraph workflow, typed service calls and measured execution details in Planning and Intelligence.
- Restricted planning recovery to the original actor and checked clarification versions and task candidates. Bounded retries, database waits and workflow duration. Added interruption and isolation tests.
- Improved offline recognition of conversational tasks, blocked work and potentially conflicting recovery notes. All official changes still require the existing authorized review workflow.

- Added the Intelligence workspace with a versioned project report, dependency paths, visible review counts and seven days of manager activity.
- Added read-only offline questions with permission-filtered note and issue citations, exact source inspection and separate deterministic evaluation scores.

- Added manual, read-only GitHub synchronization with transactional cursors, replayable receipts and immutable issue history.
- Added permission-filtered GitHub keyword search and exact version inspection in evidence, planning and proposal review. Required GitHub sources are rechecked before approval.

- Added locked frontend CI with lint, formatting, type checking, unit tests, and Chromium, Firefox and WebKit verification against disposable FastAPI and PostgreSQL.
- Added a cross-browser accessibility sweep, desktop and mobile screenshot captures, and Phase 3 acceptance evidence.
- Added the native proposal queue, structured draft forms, frozen comparisons and exact pinned-source inspection.
- Added native manager decisions with explicit confirmation, repeatable decision receipts and a filterable project audit ledger.
- Added the Intelligence Workspace dependency explorer with graph navigation, server-derived explanation paths, and versioned relationship editing.
- Added a native evidence workspace with immutable history, Unicode original-text highlighting, and capability-gated retrieval and indexing.
- Added an offline Planning Studio with saved briefs and blocker reports, task clarification, manual drafts, deterministic validation, and handoff to the existing proposal review interface.
- Added authorized evidence capability discovery and optional per-attempt planning retrieval selection with delivered-mode reporting.

- Added versioned offline planning and retrieval evaluations with scoped citation, safety and approval checks, JSON reporting and a deterministic CI profile.
- Added opt-in CPU BGE embeddings, scoped pgvector search and hybrid ranking with keyword fallback.
- Added an optional migration track for derived chunk vectors and a repeatable labelled retrieval comparison.
- Added paste-in project notes with immutable versions, archive controls and a scoped audit trail.
- Added indexed PostgreSQL keyword search with exact original-text excerpts in Alembic revision `20261222_0008`.
- Added retrieved evidence to the offline planner and exact-version links to the browser review workflow.
- Added mock-backed project briefs and blocker reports with authorized planning context, deterministic downstream impact, preserved inputs and validated proposal drafts.
- Added durable idempotency and retry receipts in Alembic revision `20261221_0007`.
- Added browser planning and editable draft operations to the existing review interface.

- Initial project documentation structure.
- Product vision and objectives.
- Product requirements and acceptance criteria.
- Development roadmap and milestone definitions.
- Technology stack specification.
- System architecture documentation.
- Database schema design.
- REST API contract specification.
- AI planning and agentic workflow design.
- Retrieval-Augmented Generation design.
- UI/UX design specification.
- Security architecture and access control requirements.
- Testing and quality assurance strategy.
- Coding standards.
- Deployment and DevOps strategy.
- Conventional Commits and Git workflow guidelines.
- AGENTS.md development instructions.
- Initial project README.
- Contribution guidelines.
- Initial changelog structure.
- Initialized FastAPI with validated environment settings, root liveness and readiness probes, and local OpenAPI documentation.
- Added structured request logs, server-generated correlation IDs and consistent, redacted API error responses.
- Added a local PostgreSQL Compose setup and scoped SQLAlchemy sessions.
- Added Alembic revision `20261220_0001` for users, workspaces, memberships, projects and tasks, with PostgreSQL integration tests for constraints and rollback.
- Added repeatable development fixtures for two workspaces, three credentialless identities and four e-commerce tasks.
- Added disposable PostgreSQL migration and integration checks to Backend CI.
- Added Argon2id credentials, opted-in local registration, opaque browser sessions, CSRF validation and authentication throttling.
- Added workspace administration, scoped role and ownership checks, and transactional membership revocation with versioned task assignment cleanup and workspace audit records.
- Added workspace-scoped project management, version preconditions, archival, deterministic project search and transactional manual project audit records.
- Added validated task management and assignment, scoped task search and pagination, basic task-count summaries, and manager-only project audit history.
- Added PostgreSQL-backed task dependencies, authorized dependency and graph endpoints, and synthetic dependency fixtures.
- Added transactional cycle validation and audit history for versioned dependency creation and removal.
- Added read-only downstream impact analysis with deterministic shortest paths, active task statuses, potential risk and a consistent project version.
- Added deterministic topological ordering and a same-unit delay and slack calculation.
- Added validated manual proposals, pinned synthetic evidence, deterministic comparisons, idempotent review submission, and linked draft refresh and revision.
- Added manager approval, rejection and requests for changes, with transactional application of validated tasks and dependencies.
- Added Alembic revision `20261221_0006` for persistent terminal decisions, frozen evidence snapshots and scoped project audit links.
- Added approval replay, stale refresh after project or material evidence changes, temporary task ID resolution, and PostgreSQL concurrency and rollback tests.
- Added authenticated server-rendered workspaces, project tasks, dependency impact, proposal review and manager-only audit history.
- Added browser approval confirmation, rejection, requested changes, linked revision and stale refresh through the existing REST APIs.
- Added optional synthetic demo sign-in accounts and available evidence provenance for proposal review.
- Added the typed model provider contract, deterministic offline mock, versioned synthetic prompt, structured output validation and bounded usage.
- Added an optional OpenAI Responses adapter with exact input-token preflight, explicit live activation, normalized errors and fully mocked SDK tests.

### Changed

- Retired Classic Review and its Jinja2 dependency. Sign-in, project navigation and review now stay in React. Existing [browser bookmarks](docs/API_CONTRACT.md#browser-bookmarks) redirect to the workspace. The underlying APIs and database schema are unchanged.

- Deferred the authenticated overview, task work list and workspace settings bundles until their routes need them.
- Scoped proposal search feedback to loaded pages and added authorized actor names to the audit filter.
- Kept the graph canvas footprint during loading and limited motion to the selected explanation path.
- Aligned the planning baseline with the approved audit corrections for workspace administration, project versioning, proposal revisions, evidence lifecycle, MVP scope, validation coverage and release governance.
- Extended application readiness to check PostgreSQL connectivity.
- Extended project audit filters with a scoped proposal identifier and legacy proposal-event support.

### Fixed

- Aligned directory and dashboard link names with visible text, named the graph and planning control groups, improved graph attribution contrast, and restored keyboard access to the skip link in WebKit.

### Security

- Security requirements documented.
- Approval tests verify live role and workspace scope, CSRF, membership changes during lock waits, and evidence access on approval and replay.
- Model calls use a per-session call and token allowance and redact request data, responses, credentials and provider errors from operational telemetry.

## Historical status at Milestone 3.2

- Current stage: Phase 3, Milestone 3.2 — AI Planning Engine.
- Application implementation: Backend and database foundations, workspace authorization, project planning and dependency analysis, transactional human approvals, and a basic authenticated browser review interface.
- Published application releases: None.
- Deployment status: Not deployed.
- Measured performance benchmarks: Not available.

---

## Changelog maintenance guidelines

### 1. Entry categories

Use the following categories where relevant:

- Added — New features or capabilities.
- Changed — Modifications to existing behavior.
- Deprecated — Features planned for removal.
- Removed — Removed features or functionality.
- Fixed — Bug fixes.
- Security — Security-related changes.

Omit empty categories when preparing a published release.

### 2. Unreleased changes

Record meaningful completed changes under the Unreleased section.

Do not list every individual commit.

Group related implementation changes into understandable product-level entries.

Planned features belong in DEVELOPMENT_ROADMAP.md or PROGRESS_TRACKER.md rather than being listed as implemented changes.

### 3. Release format

When an application release is completed and approved, use:

```
## [VERSION] - YYYY-MM-DD

### Added

- Description of an implemented feature.

### Changed

- Description of an important behavior change.

### Fixed

- Description of a verified correction.

### Security

- Description of an appropriate security improvement.
```

This is an illustrative format, not an existing release.

Whenever possible, place newer releases above older releases.

### 4. Semantic Versioning

Use the following versioning format:

```
MAJOR.MINOR.PATCH
```

- MAJOR — Incompatible public API or application contract changes.
- MINOR — Backward-compatible new functionality.
- PATCH — Backward-compatible bug fixes.

Before version 1.0.0, the application is considered under initial development. Clearly document evolving interfaces and incompatible changes.

### 5. Proposed release milestones

| Proposed version | Intended milestone | Current status |
|---|---|---|
| 0.1.0 | Backend and database foundation | Planned |
| 0.2.0 | Dependency engine and approval workflow | Planned |
| 0.3.0 | AI-assisted project planning | Planned |
| 0.4.0 | Enhanced retrieval or integrations | Planned |
| 1.0.0 | Approved complete MVP release | Planned |

These version identifiers represent proposed milestones. They do not indicate that releases or Git tags already exist.

Actual release versions may change based on implementation scope and compatibility requirements.

### 6. Conventional Commit relationship

Use meaningful Conventional Commits as supporting evidence for release notes.

| Commit type | Typical changelog category |
|---|---|
| feat | Added |
| fix | Fixed |
| perf | Changed |
| refactor | Changed, when relevant to users or maintainers |
| docs | Added or Changed, when significant |
| Security-related changes | Security |

Internal maintenance, formatting or routine testing commits do not necessarily require individual changelog entries.

### 7. Release publication process

Before publishing a release:

1. Verify approved release scope.
2. Confirm implemented functionality.
3. Run mandatory tests.
4. Review security and data integrity requirements.
5. Verify deployment compatibility.
6. Document actual limitations.
7. Review Unreleased entries.
8. Assign the approved version and actual release date.
9. Move completed entries into the release section.
10. Obtain authorization before creating a Git tag or publishing a release.

### 8. Accuracy requirements

- Only document actual completed changes.
- Never fabricate release dates.
- Never claim planned features are implemented.
- Never claim tests have passed without evidence.
- Never invent benchmark results.
- Never list unverified deployment URLs.
- Never disclose sensitive vulnerability details, credentials or private project information.
- Maintain consistency with README.md and PROGRESS_TRACKER.md.

### 9. Responsibility

The project owner and authorized contributors are responsible for maintaining accurate release history.

Codex must update the Unreleased section when completing significant release-facing changes.

Routine implementation details should remain in Git history and development progress records.

---
