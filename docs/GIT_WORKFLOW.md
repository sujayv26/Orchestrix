# Orchestrix AI — Git Workflow and Conventional Commits

## 1. Version control objectives

- Maintain a professional and traceable repository history.
- Document the actual evolution of the application.
- Make individual changes easy to review and troubleshoot.
- Preserve stable project milestones.
- Support collaborative development.
- Integrate automated quality checks.
- Maintain meaningful incremental GitHub contributions.
- Prevent destructive or unauthorized repository operations.

## 2. Version control tools

- Git for distributed version control.
- GitHub for remote repository hosting.
- GitHub pull requests for code review.
- GitHub Actions for automated checks.
- Conventional Commits for structured commit messages.
- Semantic Versioning for approved application releases.

## 3. Repository initialization

Initialize the Git repository only after all pre-development documentation has been completed, reviewed and approved.

Before initialization:

- Inspect the existing directory.
- Confirm whether Git is already initialized.
- Verify the intended repository root.
- Review existing files.
- Configure appropriate ignore rules.
- Confirm the authorized GitHub repository URL and visibility.
- Obtain explicit owner approval for initial setup.
- Verify the intended commit author identity.
- Ensure credentials and secrets are excluded.

Do not create nested Git repositories.

Do not overwrite existing Git configuration without authorization.

Do not impersonate another contributor or fabricate author information.

## 4. Branching strategy

Use a lightweight GitHub Flow approach.

### Main branch

The main branch represents the stable, reviewed application state.

Requirements:

- Avoid direct feature development on main.
- Merge through reviewed pull requests.
- Require applicable automated checks.
- Protect the branch against unauthorized and destructive changes.
- Require approval before merging.

### Feature branches

Create short-lived branches for logically related work.

Naming examples:

```
feat/backend-foundation
feat/workspace-rbac
feat/dependency-engine
feat/ai-planner
feat/proposal-approval
fix/concurrent-approval
docs/database-schema
ci/backend-testing
```

Do not create unnecessary branches for individual lines of code or trivial intermediate work.

## 5. Conventional Commits specification

Use the following format:

```
<type>(<scope>): <description>
```

For significant changes:

```
<type>(<scope>): <description>

<commit body>

<footer>
```

Example:

```
feat(approval): enforce project version checks

Reject stale proposals before applying project mutations.
Coordinate the approval decision and audit event within
the same database transaction.
```

Use Conventional Commit markers and footers for breaking changes where applicable.

Example:

```
feat(api)!: rename approval response version field

BREAKING CHANGE: The response replaces project_version with committed_plan_version.
Clients that read project_version must change before upgrading. This example
is illustrative; the planned API retains project_version.
```

Only use a breaking-change marker when an actual incompatible contract change exists.

## 6. Allowed commit types

| Type | Purpose |
|---|---|
| feat | Introduce application functionality |
| fix | Correct existing behavior |
| docs | Add or update documentation |
| refactor | Restructure code without intended behavior changes |
| test | Add or improve tests |
| chore | Perform repository maintenance |
| ci | Change continuous integration or deployment workflows |
| build | Change build systems or dependencies |
| perf | Improve measured performance |
| style | Change formatting without altering behavior |
| revert | Revert an existing commit |

Select the type that most accurately represents the primary change.

## 7. Approved commit scopes

Suggested scopes:

- repo
- docs
- prd
- architecture
- api
- auth
- rbac
- workspace
- projects
- tasks
- graph
- scheduler
- db
- migrations
- documents
- planner
- ai
- rag
- proposals
- approval
- audit
- security
- ui
- testing
- integrations
- reporting
- docker
- github
- deployment
- config
- observability
- product
- database
- workflow
- readme
- e2e
- release

Use consistent scopes across related commits.

Introduce new scopes only when they represent a meaningful project area.

## 8. Commit message rules

Every commit message must:

- Follow Conventional Commits.
- Use an appropriate type and scope.
- Use imperative wording.
- Describe the actual change.
- Be concise and specific.
- Avoid misleading completion claims.
- Avoid unnecessary punctuation.
- Include additional context in the body when useful.

Proposed subject-line preference: approximately 72 characters or fewer where practical.

Good examples:

```
feat(tasks): implement project-scoped task creation
fix(graph): reject circular dependency edges
test(approval): verify concurrent approval safety
docs(security): define workspace isolation requirements
```

Bad examples:

```
update
changes
fixed bugs
final code
working now
project completed
```

Do not use vague descriptions that prevent understanding of the repository history.

## 9. Atomic commit policy

A commit should represent one logical, coherent change.

Examples:

- One complete API capability.
- One database migration and its related model changes.
- One dependency algorithm and its relevant tests.
- One security correction and regression test.
- One meaningful documentation milestone.
- One CI or deployment improvement.

Include directly related tests and documentation in the same logical commit when appropriate.

Do not:

- Commit unrelated features together.
- Commit unfinished code merely to increase commit count.
- Artificially split a trivial change into many commits.
- Generate empty commits.
- Manufacture contribution activity.
- Backdate commits or falsify author metadata.
- Create meaningless formatting changes for GitHub statistics.

Commit history must reflect genuine engineering progress.

## 10. Development workflow

For every approved development task:

1. Read AGENTS.md and relevant documentation.
2. Verify the current development phase.
3. Inspect the repository state.
4. Confirm the correct branch.
5. Create or switch to the appropriate feature branch.
6. Implement one logical change.
7. Run relevant tests and quality checks.
8. Review modified files and Git diff.
9. Update affected documentation.
10. Update PROGRESS_TRACKER.md with actual progress.
11. Stage only related files.
12. Create a meaningful Conventional Commit.
13. Push the validated commit to the authorized remote branch.
14. Verify the push result.
15. Continue with the next approved task.

If a required test fails, fix the failure before considering the task complete.

Do not mark work as completed solely because code was generated.

## 11. Incremental GitHub push policy

After every completed, tested and meaningful logical change:

- Create a Conventional Commit.
- Push the commit to the corresponding authorized GitHub branch.
- Verify the remote operation succeeds.
- Record actual commit and push status.

Do not wait until the entire application is finished before pushing accumulated work.

Do not push every individual file edit or unvalidated intermediate change.

If remote access is unavailable:

- Preserve the validated local commit.
- Report that it has not been pushed.
- Identify the authentication or connectivity issue.
- Do not repeatedly retry failed unauthorized operations.
- Do not expose credentials.

The owner may grant standing authorization for incremental commits and pushes on explicitly approved tasks and destination branches. Confirm the repository identity, URL, visibility and author identity before initialization. Confirm delivery after every authorized push. Repository or implementation approval alone does not grant Git permissions.

## 12. Git command guidelines

Use standard Git commands to inspect state:

```bash
git status
git diff
git diff --staged
git branch --show-current
git remote -v
git log --oneline
```

Example feature branch workflow:

```bash
git switch -c feat/dependency-engine
git add <related-files>
git commit -m "feat(graph): implement downstream dependency traversal"
git push -u origin feat/dependency-engine
```

These commands are illustrative and must not be executed during documentation preparation.

Stage specific related files rather than indiscriminately staging every workspace change.

Inspect existing user modifications and avoid including unrelated work.

## 13. Pre-commit verification

Before committing:

- Verify the correct branch.
- Review the implementation.
- Run applicable tests.
- Run relevant linting and formatting checks.
- Review staged changes.
- Check for credentials and private information.
- Verify documentation consistency.
- Verify that the commit represents genuine completed work.
- Confirm the commit message follows Conventional Commits.

Pre-commit automation may be introduced during implementation.

Potential tools include pre-commit hooks and Commitlint, subject to justified dependency requirements.

## 14. Pull request workflow

Create a pull request when a logical feature or approved development milestone is ready for review.

A pull request should include:

- Clear title.
- Purpose and scope.
- Summary of actual changes.
- Relevant requirement identifiers.
- Testing performed.
- Security considerations.
- Database migration information where applicable.
- Known limitations.
- Screenshots for relevant UI changes.
- Related documentation updates.

Do not mark unexecuted tests as successful.

## 15. Pull request template

Use the following structure:

### Title

Meaningful feature or fix description.

### Summary

Describe what changed and why.

### Related requirements

List applicable PRD or development roadmap identifiers.

### Changes

List the actual implementation changes.

### Testing

Document executed tests and observed results.

### Security considerations

Describe authorization, privacy and data-integrity implications.

### Database changes

List migrations and compatibility considerations, if any.

### Checklist

- [ ] Requirements satisfied.
- [ ] Relevant tests passed.
- [ ] Code quality checks passed.
- [ ] Security requirements preserved.
- [ ] Documentation updated.
- [ ] No credentials committed.
- [ ] Known limitations documented.

## 16. Merge strategy

Use reviewed merge commits by default to preserve individual meaningful commits. Pull request review can proceed while CI runs. Mandatory checks must pass before merge.

Requirements:

- Preserve useful development history.
- Require applicable successful CI checks.
- Require project-owner approval before merging into main unless explicitly delegated.
- Resolve conflicts carefully.
- Do not merge failing or unreviewed critical changes.

Avoid squash merging by default when it would discard the individual meaningful Conventional Commits that the project owner wants to preserve.

Use an alternative merge strategy only when explicitly approved.

## 17. GitHub branch protection

Configure applicable repository protection rules after repository setup:

- Protect main.
- Require pull requests where supported.
- Require appropriate CI checks.
- Restrict force pushes.
- Restrict unauthorized branch deletion.
- Prevent unreviewed direct changes where practical.

Repository protection capabilities may depend on repository settings and account features.

Verify available protection options before claiming enforcement.

## 18. Commit examples by development phase

### Phase 0 — Documentation

```
docs(product): define Orchestrix product vision
docs(prd): establish MVP requirements and acceptance criteria
docs(architecture): document application architecture
docs(database): define relational schema and constraints
docs(workflow): establish engineering development policies
```

For the initial repository history, group completed documentation into genuine logical milestones rather than fabricating separate historical commits.

### Phase 1 — Backend foundation

```
chore(repo): initialize repository configuration
feat(api): initialize FastAPI application
feat(db): configure PostgreSQL persistence
feat(auth): implement user authentication
feat(rbac): enforce workspace-scoped permissions
feat(projects): implement project management endpoints
feat(tasks): implement task management operations
```

### Phase 2 — Dependency engine and approvals

```
feat(graph): implement downstream dependency traversal
feat(graph): reject circular task dependencies
feat(proposals): implement structured project proposals
feat(approval): apply reviewed changes transactionally
feat(audit): record project approval history
test(approval): verify duplicate and concurrent requests
```

### Phase 3 — AI and retrieval

```
feat(ai): introduce configurable model provider
feat(planner): generate structured task proposals
feat(rag): implement permission-filtered keyword retrieval
feat(rag): introduce semantic evidence retrieval
test(ai): evaluate structured outputs and invalid references
feat(ui): implement evidence-backed proposal review
```

### Phase 4 — Integrations and reporting

```
feat(integrations): import GitHub issues with read-only access
feat(reporting): generate evidence-backed project summaries
feat(ai): add resumable workflow checkpoints
```

### Phase 5 — Deployment

```
build(docker): containerize application components
ci(github): automate application quality checks
feat(observability): introduce structured operational monitoring
test(e2e): verify complete project approval workflow
docs(release): document deployment and known limitations
```

These messages are examples only. Create commits only when the corresponding work is genuinely implemented and validated.

## 19. Release and versioning policy

Use an appropriate semantic versioning strategy for approved releases.

- MAJOR: incompatible public contract changes.
- MINOR: backward-compatible new functionality.
- PATCH: backward-compatible corrections.

Before 1.0.0, clearly document evolving contracts and release expectations.

Use CHANGELOG.md to document significant release changes.

Create release tags only when:

- Release scope is approved.
- Mandatory tests pass.
- Known limitations are documented.
- Release artifacts are verified.
- Tag creation is authorized.

Do not automatically publish releases for every development commit.

## 20. Conflict resolution

When merge conflicts occur:

- Inspect the conflicting changes.
- Understand the purpose of both versions.
- Preserve approved requirements.
- Avoid deleting unrelated user changes.
- Resolve conflicts deliberately.
- Run affected tests.
- Verify the resulting diff.

Ask for clarification when competing changes represent incompatible product or architecture decisions.

## 21. Reverts and recovery

Prefer non-destructive recovery on shared branches.

Use a reviewed revert commit when an applied change must be undone.

Force-pushing shared branches and rewriting shared history are prohibited under the baseline policy. Prefer reviewed reverts. Destructive resets of local work require explicit approval.

Do not delete remote branches without authorization.

Database and deployment rollback requirements must follow DEPLOYMENT.md rather than assuming Git history operations will restore persisted application data.

## 22. Repository security

Never commit:

- .env files containing real credentials.
- API keys.
- Database passwords.
- Authentication secrets.
- Private project documents.
- Personal evaluation data.
- Access tokens.
- Virtual environments.
- node_modules.
- Local database dumps.
- Unnecessary build artifacts.

Commit appropriate dependency lockfiles and reviewed configuration templates.

Scan staged changes for secrets.

## 23. Codex-specific Git rules

Codex must:

- Inspect Git status before modifying files.
- Preserve existing user changes.
- Work within the approved branch and development phase.
- Complete one logical task at a time.
- Run relevant tests before committing.
- Create descriptive Conventional Commits.
- Push validated commits incrementally to the authorized GitHub branch.
- Report actual commit identifiers and push outcomes.
- Keep PROGRESS_TRACKER.md accurate.
- Follow repository protection and review policies.

Codex must not:

- Create artificial commits.
- Commit unfinished features as complete.
- Fabricate GitHub activity.
- Modify commit ownership dishonestly.
- Change the Git remote without approval.
- Force-push shared branches.
- Merge into main without approval.
- Expose credentials.
- Automatically publish unapproved releases.

## 24. Development task completion report

After each meaningful committed task, report:

- Development phase and milestone.
- Task completed.
- Main files changed.
- Tests executed.
- Actual test results.
- Conventional Commit message.
- Commit identifier.
- Current branch.
- GitHub push status.
- Known limitations or blockers.
- Next proposed task.

Distinguish local completion from successful remote delivery.

## 25. Git workflow acceptance criteria

- All development commits follow Conventional Commits.
- Commits represent meaningful logical changes.
- Relevant tests accompany implementation.
- Commit history reflects genuine project progress.
- Validated changes are pushed incrementally.
- Shared history is protected.
- No credentials are committed.
- Pull requests and merges follow approval policies.
- Releases remain traceable to validated code.
- Repository activity and progress reports are accurate.

## 26. Open Git decisions

- Final GitHub repository URL.
- Repository visibility.
- Approved Git author identity.
- Available main branch protection settings.
- Final merge strategy.
- Commit validation tooling.
- Release automation requirements.

Resolve these decisions during approved repository initialization.

---
