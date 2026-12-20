# Contributing to Orchestrix AI

## 1. Introduction

Thank you for your interest in contributing to Orchestrix AI.

Orchestrix follows structured engineering practices that prioritize correctness, security, maintainability, explainability and responsible AI development.

These guidelines apply to human contributors and AI coding assistants.

Contributions require authorization from the project owner or an approved maintainer.

## 2. Current project status

Orchestrix is currently completing pre-development documentation.

Application implementation and repository operations must not begin until the project owner authorizes the corresponding development phase.

## 3. Before contributing

Review the relevant project documentation:

- [Agent Instructions](AGENTS.md)
- [Product Vision](docs/PRODUCT_VISION.md)
- [Product Requirements](docs/PRD.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Coding Standards](docs/CODING_STANDARDS.md)
- [Git Workflow](docs/GIT_WORKFLOW.md)
- [Testing Strategy](docs/TESTING_STRATEGY.md)
- [Security Requirements](docs/SECURITY.md)
- [Development Progress](docs/PROGRESS_TRACKER.md)

Understand the current development phase before proposing changes.

## 4. Contribution categories

Authorized contributions may include:

- New application features.
- Bug fixes.
- Documentation improvements.
- Automated testing.
- Security improvements.
- AI evaluation improvements.
- Performance optimization.
- UI/UX improvements.
- DevOps and infrastructure improvements.
- Code refactoring.

All contributions must remain consistent with the approved product requirements.

## 5. Proposing a feature

Before implementing a new feature, document:

- Problem being addressed.
- Proposed solution.
- Relevant PRD requirements.
- Expected user benefit.
- Impact on existing architecture.
- Security implications.
- Estimated implementation complexity.
- Acceptance criteria.

Features outside the approved scope require project owner approval.

Do not implement speculative features merely because they may be useful later.

## 6. Reporting a bug

Bug reports should include:

- Clear title.
- Environment and application version.
- Reproduction steps.
- Expected behavior.
- Actual behavior.
- Relevant safe error messages.
- Impact or severity.
- Supporting screenshots when appropriate.

Do not include credentials, access tokens, confidential documents or personal information.

## 7. Reporting security vulnerabilities

Report suspected security vulnerabilities privately to the project owner through an approved communication channel.

Provide:

- Description of the affected feature.
- Relevant security impact.
- Safe reproduction steps.
- Application version.
- Suggested mitigation if known.

Do not publicly disclose confidential data or exploit active systems.

Conduct security testing only on authorized environments and data.

A verified security reporting contact may be added after repository publication.

## 8. Development environment

Verified development setup instructions will be maintained in README.md after the application foundation is implemented.

Contributors must:

- Use approved language and dependency versions.
- Use isolated development environments.
- Keep local credentials outside Git.
- Use dedicated test databases.
- Avoid modifying shared or deployed infrastructure without permission.

Do not invent installation commands before the corresponding configuration exists.

## 9. Branching guidelines

Follow docs/GIT_WORKFLOW.md.

Example branch names:

```
feat/dependency-engine
fix/proposal-validation
docs/api-contract
test/workspace-isolation
ci/backend-testing
```

Create a branch for a logically related feature, fix or improvement.

Do not perform ordinary feature development directly on main.

## 10. Contribution workflow

1. Identify an approved task.
2. Review relevant documentation.
3. Verify the current repository state.
4. Create an appropriate feature branch.
5. Implement the smallest meaningful change.
6. Write relevant tests.
7. Run applicable quality checks.
8. Review the Git diff.
9. Update documentation and progress tracking.
10. Create a meaningful Conventional Commit.
11. Push the validated change to the authorized GitHub branch.
12. Submit a pull request when the feature is ready.
13. Address review feedback.
14. Obtain approval before merging.

The owner must explicitly authorize initial repository setup after the repository URL, visibility and author identity are confirmed. Standing commit and push permission applies only to explicitly approved tasks and destination branches. Approval to implement a task does not itself authorize Git operations.

## 11. Coding requirements

All contributions must:

- Follow documented architecture boundaries.
- Use consistent naming conventions.
- Maintain clear module responsibilities.
- Validate external inputs.
- Preserve authorization requirements.
- Handle errors appropriately.
- Include necessary documentation.
- Avoid unnecessary dependencies.
- Avoid unrelated changes.
- Preserve backward compatibility where required.

Refer to docs/CODING_STANDARDS.md for detailed requirements.

## 12. AI contribution requirements

Changes involving LLMs, RAG or agent workflows must:

- Validate structured AI outputs.
- Preserve source traceability.
- Enforce workspace permissions.
- Avoid fabricated references.
- Treat retrieved documents as untrusted information.
- Preserve deterministic dependency calculations.
- Maintain human approval for AI-proposed modifications.
- Include relevant evaluation cases.

AI-generated code is subject to the same review, security and testing requirements as manually written code.

Do not submit generated code without understanding or validating its behavior.

## 13. Database contribution requirements

Database changes must:

- Follow the approved schema design.
- Include reviewed Alembic migrations where required.
- Preserve data integrity.
- Respect workspace isolation.
- Validate relationship constraints.
- Preserve document and audit history.
- Maintain transaction consistency.
- Include migration and relevant integration testing.

Destructive schema changes require explicit review and authorization.

## 14. Testing requirements

Before submitting a contribution:

- Run relevant unit tests.
- Run affected integration tests.
- Run appropriate API tests.
- Run applicable frontend tests.
- Verify security-sensitive behavior.
- Add regression tests for bug fixes.
- Document actual executed checks and outcomes.

If tests cannot be executed, clearly report the limitation.

Do not claim successful tests without evidence.

## 15. Conventional Commits

Use the format:

```
<type>(<scope>): <description>
```

Examples:

```
feat(graph): implement downstream dependency traversal
fix(approval): reject stale project proposals
test(rbac): verify contributor permissions
docs(readme): document backend setup
refactor(api): separate project business logic
ci(github): add integration test workflow
```

Each commit must represent a meaningful, coherent change.

Avoid artificial commits, vague messages and unrelated modifications.

## 16. Pull request requirements

A pull request must include:

- Descriptive title.
- Purpose of the contribution.
- Summary of actual changes.
- Related requirements or milestone.
- Tests executed and observed results.
- Security implications.
- Database changes when applicable.
- Relevant UI screenshots when applicable.
- Known limitations.

Follow the pull request template defined in docs/GIT_WORKFLOW.md.

Keep pull requests focused and reviewable.

## 17. Code review

Reviewers should verify:

- Requirement alignment.
- Code readability.
- Architectural consistency.
- Security and authorization.
- Database integrity.
- Error handling.
- Test quality.
- AI output validation where applicable.
- Documentation accuracy.
- Actual implementation completeness.

Review comments should be constructive and focused on the code or design.

## 18. Merge policy

- Require applicable successful CI checks.
- Resolve critical review feedback.
- Obtain project-owner approval before merging into main unless explicitly delegated.
- Preserve meaningful development history.
- Do not force-push shared branches.
- Do not merge into main without permission.

Follow the approved merge strategy in docs/GIT_WORKFLOW.md.

## 19. Documentation updates

Update relevant documentation whenever a contribution changes:

- Product behavior.
- API contracts.
- Database schema.
- Architecture.
- Security requirements.
- AI workflows.
- Deployment procedures.
- User-facing interactions.

Update docs/PROGRESS_TRACKER.md with actual completion status.

Update CHANGELOG.md for meaningful release-facing changes according to the release policy.

## 20. Prohibited contributions

Do not submit:

- Hardcoded credentials.
- Private project information.
- Unauthorized external integrations.
- Unvalidated AI-generated operations.
- Features that bypass human approval.
- Unauthorized cross-workspace access.
- Fabricated benchmarks or test results.
- Artificial GitHub activity.
- Copied proprietary code without appropriate rights.
- Unnecessary dependencies.
- Destructive operations without approval.

## 21. Responsible AI-assisted contribution

When using Codex or another coding assistant:

- Provide relevant project context.
- Follow AGENTS.md.
- Verify generated code.
- Review dependencies and security implications.
- Run relevant tests.
- Keep the contributor responsible for the resulting changes.
- Preserve truthful commit history and attribution.

AI assistance must support engineering quality rather than replace engineering judgment.

## 22. Contributor conduct

- Communicate respectfully.
- Provide constructive feedback.
- Respect project decisions.
- Protect confidential information.
- Be transparent about incomplete work.
- Avoid misleading technical claims.
- Cooperate in resolving defects and review feedback.

## 23. Contribution acceptance criteria

A contribution is ready for acceptance when:

- It addresses an approved requirement.
- Implementation is complete for its stated scope.
- Code follows project standards.
- Relevant tests pass.
- Security and data integrity are preserved.
- Documentation reflects actual behavior.
- Commits follow Conventional Commits.
- Required review and merge approval are obtained.

## 24. Licensing

The project license has not yet been finalized.

These guidelines do not independently grant permission to redistribute, modify or publicly reuse the project.

Contributors must obtain appropriate authorization from the project owner and respect third-party intellectual property rights.

## 25. Final principle

Every contribution should make Orchestrix more reliable, understandable, secure or useful.

Quality and genuine engineering progress take priority over feature count, commit count and superficial complexity.

---
