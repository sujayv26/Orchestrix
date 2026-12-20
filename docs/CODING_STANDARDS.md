# Orchestrix AI — Coding Standards

## 1. Purpose

Establish consistent engineering practices for developing, reviewing, testing and maintaining Orchestrix AI.

These standards apply to both human-written and AI-generated code.

## 2. Engineering principles

- Follow SOLID principles where appropriate.
- Follow DRY without introducing unnecessary abstractions.
- Follow KISS and YAGNI.
- Maintain separation of concerns.
- Prioritize readable and maintainable implementations.
- Prefer explicit behavior over hidden side effects.
- Design for testability.
- Enforce security by design.
- Optimize based on measurements.
- Avoid premature distributed architecture.

## 3. Python standards

- Use the approved Python version.
- Follow PEP 8 naming and style conventions.
- Use Ruff for linting and formatting.
- Use mypy for relevant static type checking.
- Add type hints to public functions and service interfaces.
- Prefer descriptive variable and function names.
- Avoid unnecessary global mutable state.
- Use context managers for managed resources.
- Avoid mutable default arguments.
- Avoid wildcard imports.
- Use timezone-aware datetime values.
- Keep functions focused on a clear responsibility.

## 4. Naming conventions

| Entity | Convention | Example |
|---|---|---|
| Python files | snake_case | dependency_service.py |
| Python functions | snake_case | find_affected_tasks |
| Python variables | snake_case | project_version |
| Python classes | PascalCase | ProposalService |
| Python constants | UPPER_SNAKE_CASE | MAX_RETRIES |
| TypeScript variables | camelCase | projectVersion |
| TypeScript functions | camelCase | fetchProjectTasks |
| React components | PascalCase | ProposalReview |
| Custom React hooks | usePrefix | useProjectTasks |
| Database tables | snake_case plural | task_dependencies |
| Database columns | snake_case | workspace_id |
| API JSON properties | snake_case | proposal_id |
| Git branches | type/descriptive-name | feat/dependency-engine |

Use clear domain terminology consistently.

Avoid vague names such as data1, temp2, manager2 or process_stuff.

## 5. Python import organization

Organize imports into:
1. Python standard library.
2. Third-party libraries.
3. Local application imports.

Avoid circular imports and unnecessary import dependencies.

Use project-consistent absolute package imports where appropriate.

## 6. Backend architecture standards

Maintain clearly defined responsibilities:

| Layer | Responsibility |
|---|---|
| API routes | HTTP communication and request validation |
| Schemas | Typed input and output contracts |
| Models | Database entity definitions |
| Repositories | Data access and persistence |
| Services | Business logic |
| Core | Configuration, security and shared infrastructure |
| AI modules | Model integration and structured AI workflows |
| Integrations | External service communication |

Use dependency injection for appropriate infrastructure and provider interfaces.

Avoid placing complex business logic directly inside API route handlers.

## 7. Function and class design

- Use small, focused functions.
- Avoid unnecessary class inheritance.
- Prefer composition when appropriate.
- Keep side effects explicit.
- Use early returns where they improve readability.
- Avoid deeply nested logic.
- Extract reusable logic when meaningful duplication appears.
- Avoid generic abstractions without a demonstrated requirement.

Function and file sizes should be evaluated based on complexity and responsibility rather than rigid line-count limits.

## 8. API development standards

- Follow API_CONTRACT.md.
- Use typed Pydantic request and response schemas.
- Validate authentication and authorization.
- Use appropriate HTTP status codes.
- Maintain consistent error formats.
- Avoid exposing raw ORM entities without response validation.
- Separate API logic from business rules.
- Enforce project version checks where required.
- Apply pagination to potentially large query results.

Document any contract changes before implementing incompatible behavior.

## 9. Database coding standards

- Follow DATABASE_SCHEMA.md.
- Use SQLAlchemy for standard data access.
- Use parameterized queries.
- Apply explicit transaction boundaries.
- Avoid uncontrolled commits inside individual repository methods.
- Coordinate transactional operations at the service or unit-of-work boundary.
- Validate workspace and project ownership.
- Avoid unnecessary database queries.
- Identify and resolve significant N+1 query patterns.
- Preserve historical document and audit data.
- Use Alembic migrations for schema changes.

Do not modify deployed database schemas through uncontrolled application startup logic.

## 10. Graph algorithm standards

- Keep dependency algorithms deterministic.
- Separate graph computation from model interpretation.
- Validate task identifiers and edge relationships.
- Track visited nodes during traversal.
- Reject cycles.
- Return explainable dependency paths.
- Avoid duplicate affected-task results.
- Document algorithmic complexity where relevant.
- Test edge cases independently.

Do not ask an LLM to replace deterministic graph traversal or authoritative scheduling calculations.

## 11. AI development standards

- Use provider-independent interfaces.
- Keep prompt templates organized and versioned.
- Validate structured model output.
- Treat AI responses as untrusted.
- Validate every generated resource reference.
- Associate recommendations with supporting evidence.
- Use controlled retries and timeouts.
- Make assumptions and uncertainty explicit.
- Avoid inventing missing information.
- Restrict AI tools to authorized operations.
- Preserve human approval for proposed changes.

Never allow an AI component to directly execute unrestricted database writes or project approvals.

## 12. RAG development standards

- Preserve document source identifiers and versions.
- Apply authorization filters during retrieval.
- Maintain consistent embedding configuration.
- Preserve source offsets during chunking.
- Avoid duplicate indexing.
- Validate citations against stored source versions.
- Separate retrieval logic from answer generation.
- Evaluate retrieval configurations before replacing established baselines.
- Bound model context and retrieved content.
- Handle insufficient evidence explicitly.

## 13. TypeScript standards

- Enable appropriate strict TypeScript checks.
- Use descriptive interfaces and types.
- Avoid unrestricted use of any.
- Use unknown for untrusted data where appropriate.
- Validate API responses at necessary trust boundaries.
- Maintain reusable domain types.
- Avoid unsafe type assertions.
- Keep frontend types aligned with documented API schemas.

Do not assume compile-time types validate external runtime data.

## 14. React coding standards

- Use functional components and hooks.
- Organize code by reusable components and product features.
- Use custom hooks for reusable stateful logic.
- Keep components focused.
- Separate data fetching from presentation where appropriate.
- Use stable identifiers for rendered list keys.
- Avoid unnecessary derived state.
- Handle loading, error and empty states.
- Clean up external subscriptions.
- Avoid premature memoization.
- Follow accessibility requirements.

Use TanStack Query for appropriate server-state management.

The backend remains the source of truth for committed project information.

## 15. UI styling standards

- Follow UI_UX_DESIGN.md.
- Use shared design tokens.
- Maintain consistent spacing and typography.
- Use reusable UI components.
- Avoid repetitive inline styling.
- Support approved light and dark themes.
- Maintain responsive layouts.
- Communicate status using text and icons alongside color.
- Avoid excessive decorative UI.

Use Tailwind CSS consistently rather than introducing multiple competing styling systems.

## 16. Error handling

- Use specific exception types.
- Catch exceptions at appropriate boundaries.
- Preserve underlying error context where useful.
- Avoid silently ignoring failures.
- Avoid broad exception handling without a justified reason.
- Return safe, structured API errors.
- Avoid exposing private information through error messages.
- Use explicit rollback behavior for failed transactions.
- Apply bounded retries only to appropriate operations.

Do not automatically retry unsafe mutations without idempotency protection.

## 17. Logging standards

Use structured logging.

Suggested log information:

- Timestamp.
- Severity.
- Correlation identifier.
- Operation name.
- Authorized actor identifier where appropriate.
- Project or proposal identifier where appropriate.
- Execution duration.
- Safe error information.

Never log:

- Passwords.
- Access tokens.
- API keys.
- Database credentials.
- Unrestricted project documents.
- Sensitive model prompts.
- Private authorization information.

Use appropriate logging levels:

- DEBUG for controlled development diagnostics.
- INFO for significant operational events.
- WARNING for recoverable unusual conditions.
- ERROR for failed operations.
- CRITICAL for severe application failures.

## 18. Configuration standards

- Separate application configuration from implementation.
- Use validated environment-based settings.
- Maintain .env.example with placeholder values.
- Keep actual secrets outside Git.
- Separate local, testing and deployment configurations.
- Validate required configuration at startup.
- Avoid hardcoded API credentials, production URLs and model identifiers.

## 19. Comments and documentation

- Explain non-obvious decisions.
- Explain security-sensitive invariants.
- Document algorithmic complexity where relevant.
- Document public interfaces and significant business rules.
- Use clear docstrings for important functions and classes.
- Maintain API documentation alongside implementation.
- Update affected Markdown documents when behavior changes.

Avoid comments that merely restate obvious code.

## 20. Testing standards

- Follow TESTING_STRATEGY.md.
- Write tests alongside meaningful functionality.
- Use descriptive test names.
- Prefer Arrange, Act, Assert organization where applicable.
- Test valid and invalid behavior.
- Use deterministic fixtures.
- Mock external providers in ordinary automated tests.
- Separate live AI evaluations from conventional tests.
- Add regression tests for confirmed bugs.
- Avoid meaningless tests created only to increase coverage.

Example test name:

test_blocking_authentication_flags_checkout_and_qa

## 21. Performance standards

- Measure before optimizing.
- Avoid unnecessary network calls.
- Avoid repeated database queries.
- Use appropriate database indexes.
- Bound expensive AI operations.
- Avoid loading unlimited records.
- Use pagination.
- Introduce caching only with safe invalidation.
- Introduce background jobs for measured long-running workloads.

Document significant performance measurements and their test conditions.

## 22. Dependency management

- Install only required dependencies.
- Use approved package sources.
- Pin compatible versions.
- Maintain reproducible dependency lockfiles.
- Avoid duplicate libraries serving the same purpose.
- Review package security and maintenance.
- Document significant dependency upgrades.
- Avoid unnecessary frameworks and abstractions.

## 23. AI-assisted development rules

When Codex implements a task:

1. Read AGENTS.md and relevant documentation.
2. Inspect existing code before creating new modules.
3. Identify the current approved development task.
4. Implement the smallest complete, maintainable solution.
5. Reuse appropriate existing components.
6. Avoid unrelated modifications.
7. Validate security and data integrity.
8. Run relevant quality checks and tests.
9. Review the resulting diff.
10. Update affected documentation and progress tracking.
11. Follow the approved Git workflow.

Codex must not:

- Generate unnecessary duplicate files.
- Introduce unapproved architectural changes.
- Replace working functionality without justification.
- Remove required security checks.
- Hide failing tests.
- Fabricate results.
- Add unrelated features.
- Commit credentials.
- Leave core functionality falsely marked complete.

When a significant unresolved decision prevents safe implementation, document the issue and request clarification.

## 24. Code review checklist

Before marking a change complete, verify:

- The implementation satisfies the requirement.
- Naming and structure are consistent.
- Code is readable and appropriately typed.
- Business logic is located in the correct layer.
- Authorization is enforced.
- Inputs and AI outputs are validated.
- Database changes preserve integrity.
- Relevant exceptions are handled.
- No private information or secrets are exposed.
- Tests cover meaningful behavior.
- Documentation matches implementation.
- No unrelated modifications are included.

## 25. Automated code quality checks

During implementation, configure appropriate checks for:

- Ruff linting.
- Ruff formatting validation.
- mypy type checking.
- pytest automated tests.
- ESLint.
- Prettier formatting validation.
- TypeScript type checking.
- Frontend tests.
- Dependency and secret scanning where practical.

Proposed Python line length: 100 characters.

Linter exceptions and type-checking exclusions must be narrowly scoped and justified.

## 26. Git-related coding standards

Follow GIT_WORKFLOW.md when finalized.

Requirements:

- Use small, atomic changes.
- Review staged changes.
- Use meaningful Conventional Commits.
- Commit relevant tests with the feature or fix.
- Avoid unrelated formatting changes.
- Create commits and push validated changes only under explicit authorization. Standing authorization can cover named approved tasks and destination branches.
- Never force-push shared history.
- Require owner approval before merging into main unless explicitly delegated. Preserve meaningful commits through reviewed merge commits by default. Prefer reviewed reverts for recovery.

## 27. Definition of done

A development task is complete when:

- Functional requirements are satisfied.
- Code follows documented standards.
- Relevant tests pass.
- Security requirements are preserved.
- Required documentation is updated.
- Code changes are reviewed.
- A meaningful commit is created when authorized.
- The validated commit reaches the authorized GitHub branch when remote delivery is required and approved.
- PROGRESS_TRACKER.md accurately reflects the outcome.

---
