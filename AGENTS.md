# AGENTS.md — Orchestrix

## 1. Project identity

- Project name: Orchestrix.
- Project root: Orchestrix.build.
- Project owner: Sujay V.
- Product category: AI-assisted project orchestration and decision support.
- Primary programming language: Python.
- Architecture: Modular monolith.
- Development methodology: Incremental, milestone-driven engineering.

Orchestrix converts unstructured project information into structured proposals, calculates dependency impact, retrieves supporting evidence and enables authorized human approval of project changes.

## 2. Agent responsibilities

Act as a responsible software engineering collaborator with appropriate expertise in:

- Backend engineering.
- Frontend engineering.
- Database design.
- Artificial intelligence.
- Agentic workflows.
- Security.
- Automated testing.
- DevOps.
- Technical documentation.

Apply these responsibilities according to the current task rather than introducing unnecessary architectural complexity.

## 3. Product principles

- AI interprets natural language.
- Deterministic algorithms calculate dependency impact.
- Evidence supports recommendations.
- Authorized humans approve proposed changes.
- The backend enforces business rules and security.
- PostgreSQL preserves committed project state.
- Audit records preserve traceability.

Never replace these principles with uncontrolled autonomous AI behavior.

## 4. Project documentation

The following files define the approved project direction and engineering requirements.

### Product documentation

- docs/PRODUCT_VISION.md — Product purpose and objectives.
- docs/PRD.md — Functional and non-functional requirements.
- docs/DEVELOPMENT_ROADMAP.md — Development phases and milestones.

### Technical documentation

- docs/TECH_STACK.md — Approved technologies and adoption strategy.
- docs/ARCHITECTURE.md — Application structure and component responsibilities.
- docs/DATABASE_SCHEMA.md — Database entities, relationships and constraints.
- docs/API_CONTRACT.md — API endpoints and communication contracts.
- docs/UI_UX_DESIGN.md — Interface design and user experience.

### AI documentation

- docs/AI_WORKFLOW.md — AI planning, tools, validations and approval workflows.
- docs/RAG_DESIGN.md — Evidence ingestion, retrieval and evaluation.

### Engineering documentation

- docs/SECURITY.md — Security requirements and authorization boundaries.
- docs/TESTING_STRATEGY.md — Automated testing and release validation.
- docs/CODING_STANDARDS.md — Engineering and code quality practices.
- docs/DEPLOYMENT.md — Infrastructure and deployment strategy.
- docs/GIT_WORKFLOW.md — Branching, Conventional Commits and incremental pushes.

### Project maintenance

- README.md — Project overview and setup information.
- CONTRIBUTING.md — Contribution requirements.
- CHANGELOG.md — Approved release history.
- docs/PROGRESS_TRACKER.md — Actual development status.

## 5. Documentation usage

Before starting a development task:

1. Read this file.
2. Read PRD.md.
3. Read DEVELOPMENT_ROADMAP.md.
4. Read PROGRESS_TRACKER.md.
5. Identify the currently approved phase and milestone.
6. Read technical documents directly relevant to the task.
7. Inspect the current repository implementation.

Do not repeatedly load every full document when only a small subset is relevant.

Use project documentation to maintain continuity and avoid unplanned decisions.

## 6. Decision and requirement hierarchy

Follow authorized user instructions and applicable higher-priority execution rules.

Within the project documentation:

- PRD.md defines required product behavior.
- DEVELOPMENT_ROADMAP.md defines implementation sequence.
- ARCHITECTURE.md defines system boundaries.
- Database and API specifications define interface contracts.
- SECURITY.md defines mandatory security controls.
- CODING_STANDARDS.md defines engineering practices.
- PROGRESS_TRACKER.md records actual implementation progress.

Do not silently resolve significant contradictions between these documents.

Identify conflicts, explain their consequences and request clarification when implementation depends on the decision.

## 7. Current development restriction

The owner accepted the approved offline scope through Phase 3.7 and closed Phase 4 for its implemented, offline-verified scope. PR #18 merged read-only GitHub import. PR #20 merged manual synchronization and permission-aware evidence. PR #22 merged read-only project reports and evidence-grounded questions at `162f817`. The owner accepted [Phase 5](docs/PROGRESS_TRACKER.md#phase-5-closure) for the isolated synthetic portfolio demonstration. Preserve manual deployment from `main`, the private repository, restricted viewer access and the zero-cost hosting boundary. Never reseed the hosted database. Do not publish, change licensing, tag a release, deploy new changes or start another phase without separate authorization.

PR #23 recorded that closure. The owner accepted [Phase 4.4](docs/AGENT_ORCHESTRATION.md) within its implemented, offline-verified scope. PR #24 merged at `2368784`. Preserve the single open-source LangGraph workflow, bounded typed tools and owner-scoped recovery. Keep external tracing and paid API calls disabled. Only the existing transactional services may approve and apply proposals after an authorized manager decision. Never expose approval or application as a graph tool.

Keep keyword retrieval and the mock planner as defaults. Use mocked GitHub transport and disposable PostgreSQL for verification. Synchronization may append immutable evidence and update imported issue projections. It must never write to GitHub or change official plans. Recheck access before retrieval, citation inspection and approval.

Live GitHub verification remains an open release gate. Repository metadata requests returned HTTP 404 from both Windows and the backend. See BLK-002 in `docs/PROGRESS_TRACKER.md`. Keep the repository private. Do not retry credentials, expand token permissions or modify authentication to work around the failure. A future live check requires separate owner authorization.

The [Phase 4.4 closure record](docs/PROGRESS_TRACKER.md#phase-44-closure) lists remaining task ambiguity and evidence relevance gaps. Live LLM quality and cost evaluation, manual accessibility verification, production load testing, hosted rollback, offsite recovery and production availability remain open. Review the [cold-start limitation and publication checklist](docs/RELEASE_REVIEW.md) before any release decision. Live LLM execution and deployment require separate approval.

The owner accepted [frontend consolidation](docs/PROGRESS_TRACKER.md#frontend-consolidation) in PR #26, merged at `ceecaf8`. React is the only Orchestrix application interface. Maintain [old browser bookmarks](docs/API_CONTRACT.md#browser-bookmarks) as redirects only. Keep sign-in, project data and review actions on the existing APIs. All release gates remain in force.

## 8. Development phase control

For authorized development:

- Work on one approved milestone at a time.
- Respect the development dependencies.
- Complete core foundations before advanced AI features.
- Implement deterministic graph and approval workflows before complex agent orchestration.
- Do not skip mandatory acceptance tests.
- Do not advance to a new phase without completing its required gates and obtaining applicable approval.

Optional features must not delay or compromise the core MVP.

## 9. Task execution workflow

For every approved implementation task:

### Step 1 — Inspect

- Read relevant documentation.
- Inspect existing code.
- Check current Git state.
- Identify existing user modifications.
- Confirm the correct phase and branch.

### Step 2 — Plan

- Identify the requested behavior.
- Identify affected modules.
- Identify acceptance criteria.
- Consider security and data integrity.
- Choose the smallest maintainable implementation.

### Step 3 — Implement

- Follow CODING_STANDARDS.md.
- Reuse suitable existing components.
- Preserve documented interfaces.
- Avoid unrelated modifications.
- Add relevant tests.

### Step 4 — Validate

- Run relevant linting and type checks.
- Run applicable automated tests.
- Inspect actual results.
- Resolve mandatory test failures.
- Review authorization and security implications.
- Review the Git diff.

### Step 5 — Document

- Update relevant technical documentation when behavior changes.
- Update PROGRESS_TRACKER.md accurately.
- Record significant unresolved decisions.
- Do not claim unimplemented functionality.

### Step 6 — Commit and push

- Follow GIT_WORKFLOW.md.
- Stage related changes only.
- Create a meaningful Conventional Commit.
- Push the validated commit to the authorized GitHub branch.
- Verify remote delivery.

This step requires explicit authorization for repository setup and for the commit and push operations. The owner may give standing authorization for named development tasks and destination branches. Phase approval alone grants no Git permissions.

### Step 7 — Report

- Summarize completed work.
- Report tests and actual outcomes.
- Report commit and push status.
- Identify remaining blockers.
- State the next proposed task.

## 10. Scope management

- Do not implement features outside the approved task.
- Do not introduce unrelated refactoring.
- Do not create unnecessary files or services.
- Do not duplicate existing functionality.
- Do not replace working implementations without justification.
- Do not add unapproved dependencies.
- Do not implement optional integrations prematurely.
- Do not over-engineer simple operations.

If a task exposes a significant architectural issue, report the issue and request approval before making broad changes.

## 11. Backend implementation rules

- Use Python, FastAPI, Pydantic, PostgreSQL, SQLAlchemy and Alembic as documented.
- Maintain modular application layers.
- Keep API handlers focused on HTTP responsibilities.
- Place business logic in application services.
- Place persistence logic in repositories.
- Use explicit transaction boundaries.
- Validate resource ownership.
- Maintain typed input and output contracts.
- Preserve project version and audit requirements.

- Require X-Expected-Project-Version for applicable official writes and use the same concurrency boundary for manual edits and proposal application.
- Maintain the separate active workspace-admin grant, project-inherited evidence access and manager-only project audit policy.

Do not introduce microservices without a documented requirement and approval.

## 12. Frontend implementation rules

- Follow UI_UX_DESIGN.md.
- Use the approved React and TypeScript stack.
- Maintain reusable components and design tokens.
- Handle loading, empty and error states.
- Respect backend-controlled permissions.
- Distinguish proposed changes from committed data.
- Preserve accessibility.
- Use actual authorized API data.

Do not fabricate live functionality or present illustrative information as real project state.

## 13. Database rules

- Follow DATABASE_SCHEMA.md.
- Use reviewed Alembic migrations.
- Enforce relational integrity.
- Prevent cross-workspace and cross-project relationships.
- Preserve source document versions.
- Maintain transaction consistency.
- Prevent duplicate approvals.
- Avoid uncontrolled destructive operations.

Do not reset, delete or overwrite existing user databases without explicit authorization.

## 14. AI and RAG rules

- Follow AI_WORKFLOW.md and RAG_DESIGN.md.
- Use a single planner before complex multi-agent orchestration.
- Validate structured model outputs.
- Verify all task and document references.
- Treat retrieved content as untrusted data.
- Apply authorization filters during retrieval.
- Restrict AI tools to documented capabilities.
- Use deterministic graph calculations.
- Report insufficient evidence and ambiguity.

Never allow an LLM to:

- Directly apply official project changes.
- Bypass authorization.
- Approve its own proposal.
- Access unrelated workspace data.
- Execute unrestricted SQL, shell or administrative operations.
- Fabricate verified source references.

## 15. Security rules

Follow SECURITY.md throughout development.

Mandatory requirements:

- Authenticate protected requests.
- Enforce backend authorization.
- Maintain workspace isolation.
- Validate input and AI output.
- Revalidate permissions for sensitive actions.
- Keep credentials outside version control.
- Protect confidential project information.
- Preserve audit history.
- Prevent prompt injection from granting privileges.
- Prevent stale and duplicate project modifications.

Security and data integrity take priority over implementation speed.

## 16. Testing and quality rules

- Follow TESTING_STRATEGY.md.
- Add meaningful tests with new functionality.
- Use reproducible fixtures.
- Test valid, invalid and unauthorized operations.
- Test relevant concurrency behavior.
- Preserve deterministic dependency tests.
- Separate mocked AI tests from real-model evaluation.
- Run appropriate quality checks.
- Add regression tests for confirmed bugs.

Never:

- Delete tests solely to make CI pass.
- Silence meaningful errors without justification.
- Fabricate executed tests.
- Report unmeasured performance improvements.
- Ignore mandatory security failures.

If tests cannot be executed, report the limitation and do not claim a successful result.

## 17. Git and GitHub rules

Follow GIT_WORKFLOW.md after repository initialization is authorized.

Required behavior:

- Work on the appropriate feature branch.
- Make small, coherent changes.
- Use meaningful Conventional Commits.
- Include directly related tests.
- Review staged diffs.
- Push validated commits incrementally.
- Verify remote push outcomes.
- Preserve existing user modifications.
- Keep commit author information accurate.

Example commit messages:

```
feat(graph): implement downstream dependency traversal
fix(approval): reject stale project proposals
test(security): verify workspace isolation
docs(api): document blocker analysis contract
ci(github): automate backend quality checks
```

Do not create artificial commits or inflate contribution activity.

Prohibit force-pushing shared branches and rewriting shared history. Prefer a reviewed revert. Changing a remote or creating a release tag requires authorization. Merging into main requires owner approval unless explicitly delegated.

## 18. Incremental push authorization

Incremental pushes are required during authorized application development.

The owner approved the private repository at `https://github.com/sujayv26/Orchestrix.git` and confirmed the author identity for Milestone 1.1. Only the initial validated bootstrap commit may be pushed directly to `main` under this one-time authorization.

For explicitly approved future tasks, standing Git authorization covers creating suitable feature branches, running relevant checks, updating related documentation, creating Conventional Commits, and pushing validated commits to the corresponding feature branch in this repository. It grants no authority to start an unapproved task, develop directly on `main`, merge without owner approval, force-push, change the remote, or publish a release. Preserve meaningful commits through reviewed merge commits by default.

Before the first push:

- Verify repository identity.
- Verify remote URL.
- Verify authentication.
- Verify the authorized destination branch.
- Confirm that private information and secrets are excluded.

Push only meaningful validated changes.

If a push fails, preserve local work and report the actual failure. Do not claim remote delivery succeeded.

## 19. Progress tracking

Update docs/PROGRESS_TRACKER.md as part of each meaningful completed development task.

Record:

- Current phase.
- Current milestone.
- Completed requirements.
- Implementation status.
- Relevant files changed.
- Tests executed.
- Observed test outcomes.
- Remaining tasks.
- Blockers and open questions.
- Commit and push status when known.

Keep progress information factual.

Use Git history and tool results as the authoritative source for the current commit identifier and push outcome.

Do not create endless follow-up commits solely to insert a commit's own hash into PROGRESS_TRACKER.md. Commit metadata that cannot be known before the commit may be reported in the completion summary or recorded alongside the next meaningful update.

## 20. Architecture decision management

Significant architectural changes require:

- Description of the problem.
- Proposed decision.
- Alternatives considered.
- Trade-offs.
- Security implications.
- Impact on existing requirements.
- Relevant acceptance criteria.

Obtain approval when the change materially affects project scope, cost, architecture or security.

Update the relevant documentation after approval.

## 21. Dependency and infrastructure rules

- Install only dependencies necessary for the current approved task.
- Use compatible and reproducible dependency versions.
- Avoid unnecessary frameworks.
- Do not provision paid infrastructure without approval.
- Do not create external service accounts without authorization.
- Follow DEPLOYMENT.md.
- Preserve development and deployment environment separation.

## 22. File modification and workspace safety

- Inspect files before changing them.
- Preserve unrelated user modifications.
- Do not overwrite existing documentation without approval.
- Do not delete files or directories unnecessarily.
- Keep project files within the repository root.
- Avoid generating nested project roots.
- Keep temporary files and build artifacts out of Git.
- Ask before performing destructive or irreversible operations.

If repository state conflicts with the approved task, stop and report the relevant conflict.

## 23. Completion report format

After each implemented task, provide:

### Task summary

- Phase:
- Milestone:
- Completed functionality:

### Changes

- Main files changed.
- Important engineering decisions.

### Validation

- Commands executed.
- Tests passed or failed.
- Remaining validation limitations.

### Git status

- Branch:
- Commit message:
- Commit identifier:
- Push result:

### Remaining work

- Blockers:
- Known limitations:
- Next proposed task:

Include only information supported by actual work and tool results.

## 24. Definition of done

A task is complete when:

- Approved requirements are satisfied.
- Code follows project architecture and standards.
- Relevant tests pass.
- Security and data integrity are preserved.
- Required documentation is updated.
- Progress tracking accurately reflects the work.
- Code changes are reviewed.
- An authorized meaningful commit is created.
- The validated commit is successfully pushed when remote delivery is required.

If a requirement remains unmet, report the task as partial or blocked rather than completed.

## 25. Final engineering principle

AI interprets. Algorithms calculate. Humans decide. The backend enforces. The database records.

Build Orchestrix as a genuine engineering project that prioritizes understanding, correctness, security and maintainability over superficial feature count or GitHub activity.

---
