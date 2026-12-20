# Orchestrix AI — Product Requirements Document

## 1. Product information

- Product name: Orchestrix AI
- Version: 1.0
- Product owner: Sujay V.
- Product category: AI-powered project orchestration and decision support
- Platform: Web application
- Release stage: MVP

## 2. Product objectives

- Convert natural language project briefs into structured project proposals.
- Identify task dependencies and potential downstream risks.
- Reduce manual project impact analysis.
- Generate evidence-backed AI recommendations.
- Require authorized human approval for AI-proposed project changes.
- Maintain secure and traceable project operations.

## 3. User roles

| Permission in an authorized workspace | Manager | Contributor | Viewer |
|---|---|---|---|
| View permitted projects, tasks and documents | Yes | Yes | Yes |
| Create, update or archive projects | Yes | No | No |
| Manage tasks and dependencies, report blockers and create proposals | Yes | Yes | No |
| Approve, reject or request changes to proposals | Yes | No | No |
| View project audit history in the MVP | Yes | No | No |
| Manage workspace settings, memberships and administrator grants | Only with active administrator grant | No | No |

Authenticated users may create a workspace. The server creates its first active manager membership and administrator grant for the creator atomically. The grant is separate from the product role. Active administrators can grant and revoke it for eligible managers. The last active administrator cannot be removed, demoted, deactivated or lose the grant. Project access is inherited from active membership in the owning workspace in the MVP. Document visibility follows project access. The backend checks current permissions on every protected operation.

Managers and contributors may make authorized manual task and dependency edits. AI-proposed mutations require manager approval. Assign tasks only to active, eligible manager or contributor members. On removal or demotion to an ineligible role, clear current assignments on non-archived tasks, preserve history, invalidate workspace access or reduced capabilities, and reauthorize pending or retried requests.

## 4. Functional requirements

### FR-01: Authentication and authorization

- Local email and password authentication with Argon2id and server-managed opaque browser sessions.
- Role-based access control.
- Protected API endpoints.
- Workspace-specific authorization.

Acceptance criteria: Unauthorized users cannot access protected resources or execute restricted actions.

### FR-02: Workspace management

- Create and manage workspaces.
- Associate users with workspace memberships.
- Assign workspace-specific roles.
- Isolate workspace data.

Acceptance criteria: Creation bootstraps one active administrator, unauthorized membership operations and last-administrator removal are rejected, and revoked members cannot retrieve workspace data or perform writes.

### FR-03: Project management

- Create, view, update and archive projects.
- Maintain project descriptions and status.
- Track project versions.

Acceptance criteria: Each committed official-state mutation increments the project plan version once. Manual writes and proposal application share the same concurrency boundary. Project metadata and lifecycle, task and assignment changes, dependencies and applied proposals increment the version. Reads, ordinary evidence ingestion, proposal drafts and rejections, and audit queries leave it unchanged.

### FR-04: Task management

- Create, update, view and archive tasks.
- Assign task owners.
- Maintain task status, priority, dates and duration estimates.
- Associate tasks with projects.

Acceptance criteria: Invalid task data and unauthorized modifications are rejected.

### FR-05: Dependency management

- Create directed relationships between tasks.
- Visualize task dependencies.
- Prevent self-dependencies and duplicate edges.
- Detect and reject circular dependencies.
- Prevent cross-project dependencies.

Acceptance criteria: A dependency cycle cannot be saved.

### FR-06: AI-assisted project planning

- Accept natural language project briefs.

Preserve the authorized original brief before calling the provider. The output is a proposal draft until submitted for manager review.
- Generate structured task and dependency proposals.
- Validate AI-generated tasks, relationships and references.
- Present proposed plans for manager review.

Acceptance criteria: AI-generated proposals cannot directly modify the approved project plan.

### FR-07: Blocker reporting

- Accept natural language blocker reports.
- Identify the affected task.
- Extract the reason and reported delay.

Preserve the original report and the delay value, unit and source when provided. Calendar days, working days and minutes are distinct.
- Request clarification when task identification is ambiguous.

Acceptance criteria: Ambiguous or unsupported task references do not produce automatic project changes.

### FR-08: Dependency impact analysis

- Identify all downstream tasks affected by a reported blocker.
- Return dependency paths explaining each risk.
- Avoid duplicate affected-task records.
- Distinguish potential risk from actual schedule delay.

Acceptance criteria: Given A → B → C and an independent task D, blocking A identifies B and C while leaving D unaffected.

### FR-09: Evidence and document management

- Store versioned project notes and documents.
- Associate recommendations with original source information.
- Retrieve supporting evidence from authorized sources.
- Reject fabricated or invalid source references.

Acceptance criteria: Evidence remains accessible only to appropriately authorized users.

### FR-10: Proposal and approval management

- Create structured change proposals.
- Display current and proposed project states.
- Support draft correction, submission, approval, rejection and manager-requested changes. Preserve the reviewed payload and create a linked, newly validated successor for a revision or stale refresh.
- Validate the project version before applying changes.
- Save approved changes atomically.

Acceptance criteria: Only authorized managers can approve valid proposals, and duplicate approval requests cannot apply the same change twice.

Approval is blocked when required evidence is unavailable or unauthorized. Material changes to required evidence require a linked successor and fresh review.

### FR-11: Audit logging

- Record project changes.
- Record approval and rejection decisions.
- Store actor identity, action, timestamp and associated proposal.
- Restrict project audit history to managers in the MVP. Record structured before-and-after changes, proposals and review decisions without promising full historical snapshot reconstruction.

Acceptance criteria: Every applied proposal creates a corresponding audit event.

### FR-12: Project dashboard

- Display project information and task statuses.
- Display dependency relationships.
- Highlight delayed and potentially affected tasks.
- Display pending proposals and supporting evidence.
- Provide role-appropriate actions.

Acceptance criteria: Dashboard information accurately reflects authorized, committed project data.

### FR-13: AI failure handling

- Handle AI provider timeouts and errors.
- Preserve original project inputs.
- Reject invalid AI output.
- Return the authorized original source reference on provider failure and provide retry and authorized manual planning or review alternatives.

Acceptance criteria: AI failure never silently modifies the approved project plan.

## 5. Feature prioritization

### P0 — MVP

- Authentication and authorization.
- Workspace isolation.
- Project and task management.
- Dependency graph and impact analysis.
- Project notes and evidence.
- AI-assisted planning.
- Human approval workflows.
- Audit logging.
- Core project dashboard.

### P1 — Enhanced release

- Semantic retrieval with pgvector, hybrid search and enhanced project Q&A. Permission-filtered keyword retrieval is the MVP baseline.
- Read-only GitHub integration.
- Evidence-backed project summaries.
- Advanced reporting.
- Improved schedule recommendations.

### P2 — Future releases

- Multi-agent orchestration.
- Meeting transcription.
- Calendar integration.
- Advanced resource allocation.
- Predictive project forecasting.
- Enterprise integrations.

## 6. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Security | Prevent unauthorized access and cross-workspace data leakage. |
| NFR-02 | Reliability | Prevent duplicate application of approved proposals. |
| NFR-03 | Performance | Measure API and retrieval latency under documented workloads. |
| NFR-04 | Scalability | Support incremental growth in projects, tasks and documents. |
| NFR-05 | Maintainability | Follow modular architecture and documented coding standards. |
| NFR-06 | Explainability | Provide dependency paths and supporting evidence for recommendations. |
| NFR-07 | Availability | Handle service failures gracefully. |
| NFR-08 | Accessibility | Provide readable, responsive and keyboard-accessible interfaces. |
| NFR-09 | Observability | Maintain structured logs, monitoring and error tracking. |
| NFR-10 | Recoverability | Support backup, restoration and deployment rollback. |
| NFR-11 | AI reliability | Validate model outputs and reject unsupported references. |

## 7. Primary user workflow

1. Authenticate and select an authorized workspace.
2. Create or open a project.
3. Submit a project brief.
4. Generate a structured AI-assisted plan.
5. Validate and review the proposed plan.
6. Approve or reject the proposal.
7. Display the official project and dependency graph.
8. Report a blocker or project update.
9. Calculate downstream impact.
10. Review evidence and proposed changes.
11. Obtain manager approval.
12. Apply approved changes and record an audit event.

## 8. Business rules

- AI cannot directly modify approved project data.
- Proposal approvals require appropriate permissions.
- Stale proposals cannot overwrite newer project versions.
- Dependencies must remain acyclic.
- All database queries and AI retrieval operations must respect authorization.
- Retrieved document text is untrusted input, not executable instructions.
- Missing evidence must be reported rather than fabricated.
- Rejected proposals must leave the official plan unchanged.
- Schedule changes require sufficient task estimates and available scheduling information.

## 9. Evaluation metrics

- Dependency analysis accuracy.
- False risk warnings.
- Missed dependencies.
- Retrieval Recall@5.
- AI response grounding rate.
- API and retrieval latency.
- AI generation latency and token consumption.
- Approval success rate.
- Duplicate application count.
- Unauthorized data leakage count.

## 10. Out of scope for MVP

- Autonomous project modifications.
- Automatic employee reassignment.
- GitHub write operations.
- Real-time meeting transcription.
- Enterprise billing.
- Complex multi-agent orchestration.
- Custom LLM training.
- Autonomous production deployment.

## 11. MVP acceptance criteria

The MVP is considered complete when:

- Authorized users can manage projects and tasks.
- Workspace isolation passes security tests.
- Dependency analysis produces correct results.
- Invalid dependency cycles are rejected.
- AI generates validated, evidence-backed proposals.
- Managers can approve or reject proposals.
- Concurrent and repeated approvals are handled safely.
- AI failures do not corrupt project data.
- Applied changes produce audit records.
- The primary workflow passes integration and end-to-end tests.

Coverage for all functional and non-functional requirements is planned in [Testing Strategy](TESTING_STRATEGY.md#27-testing-acceptance-criteria). Optional enhancements do not gate the MVP or its deployment.

## 12. Constraints and open decisions

- LLM and embedding provider selection.
- Hosting platform selection.
- Working-calendar and scheduling conventions.
- AI usage budget and document retention policies.
- Numerical performance targets based on benchmark conditions.

Record these decisions before implementing the relevant modules. Do not present untested performance targets as achieved results.

---
