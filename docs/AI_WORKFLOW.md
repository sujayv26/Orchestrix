# Orchestrix — Artificial Intelligence and Agentic Workflow

## 1. AI system overview

[Phase 4.4](AGENT_ORCHESTRATION.md) runs a single compiled graph in FastAPI. The endpoint defines the capability boundary. The mock interprets briefs, blocker reports and bounded questions. Reports bypass the provider. The graph terminates at a read-only result, a reviewable draft, clarification or recovery. Official application belongs to the manager approval service.

Orchestrix uses large language models to understand unstructured project information and generate structured, evidence-backed project proposals.

The system combines probabilistic AI interpretation with deterministic business logic, secure data retrieval and human approval.

AI is a decision-support component, not the authoritative source of project state.

### Project questions (4.3)

The question mock uses a versioned, finite set of read-only intents and the existing typed provider service. Only the question enters the provider. Its output is an intent and optional copied task name. Unexpected fields or an interpretation inconsistent with the offline rules are rejected. This route cannot select a live provider. The existing timeout, call and token budgets apply.

The service matches one normalized active title, computes paths and risk classifications from the authorized graph, and describes the result with fixed text. It never asks the model for facts or references. Unsupported language and ambiguous titles request clarification. Missing support produces an explicit gap. A report or answer never invokes a write tool. Changes still require the existing proposal and manager workflow.

### GitHub evidence in blocker analysis (4.2)

An authorized contributor can request a blocker analysis using a saved issue as supporting evidence. The backend resolves the project task and calculates downstream impact from the official graph. The offline planner produces an editable proposal. Imported text is untrusted and cannot authorize an operation.

The draft carries the exact document version and excerpt offsets into review. Reopening a draft preserves those references. A reviewer follows the saved citation to inspect the version used, even if the external link has changed. Unavailable required evidence blocks application. Material changes require a linked refresh and fresh review. Only a manager decision under the existing project version and transaction checks can change the plan.

## 2. AI design principles

- AI interprets natural language.
- Application algorithms calculate dependency impact.
- Evidence supports recommendations.
- Validators enforce business rules.
- Authorized humans approve critical changes.
- The backend executes approved operations.
- PostgreSQL preserves official project state and audit history.
- Retrieved content is treated as untrusted data.
- Missing information is reported instead of fabricated.

## 3. AI capabilities

### MVP capabilities

- Natural language project brief interpretation.
- Structured task proposal generation.
- Dependency proposal generation.
- Blocker identification.
- Task reference resolution.
- Clarification of ambiguous inputs.
- Evidence-backed explanations.
- Structured change proposals.

### Enhanced capabilities

- Semantic retrieval and project Q&A.
- Project summary generation.
- Advanced schedule recommendations.
- Specialized reporting agents.
- Resumable LangGraph workflows.

### Future capabilities

- Multi-agent planning coordination.
- Meeting action-item extraction.
- Advanced project risk forecasting.
- Resource allocation recommendations.

## 4. AI architecture

The initial AI subsystem contains:

- Provider abstraction.
- Prompt management.
- Context builder.
- Planner service.
- Structured output schemas.
- Validation service.
- Read-only application tools.
- Evidence retrieval.
- Deterministic graph and scheduling services.
- Proposal persistence interface.
- Evaluation and monitoring.

Start with one planner service. Do not create multiple agents merely to increase architectural complexity.

```mermaid
flowchart TB
    User[Project member] --> API
    subgraph Backend["FastAPI backend"]
        API[Authenticate and authorize request] -->|Workspace and project scope| Context[Context builder]
        Tools[Read-only application tools] -->|Permitted tasks and metadata| Context
        Evidence[Permission-filtered evidence retrieval] -->|Source versions and excerpts| Context
        API -->|Authorized scope| Tools
        API -->|Authorized scope| Evidence
        Context --> Planner[Single planner service]
        Prompts[Versioned prompt templates] --> Planner
        Schemas[Structured output schemas] --> Planner
        Planner -->|Minimum required context| Adapter[Provider abstraction]
        Adapter -->|Untrusted model output| Validate[Validation service]
        Schemas --> Validate
        Validate -->|Valid references and operations| Graph[Deterministic graph analysis]
        Graph --> Schedule[Scheduling service]
        Schedule -->|Impact or uncertainty| Build[Backend proposal builder]
        Build -->|Validated proposal and evidence| Save[Proposal persistence interface]
        Validate -->|Invalid or ambiguous| Stop[Reject or request clarification]
        Adapter -.->|Usage and latency| Metrics[Evaluation and monitoring]
        Validate -.->|Redacted outcomes| Metrics
    end
    Adapter <-->|Request and response| Model[External LLM provider]
    DB[(PostgreSQL)] -->|Scoped reads| Tools
    DB -->|Authorized sources| Evidence
    Save -->|Proposal only| DB
```

## 5. LLM provider abstraction

Define a provider-independent interface supporting:

- Structured response generation.
- Model configuration.
- Request timeout.
- Token usage tracking.
- Error normalization.
- Controlled retries.
- Provider-specific adapters.

The model provider and model identifier must be configurable.

Provider selection criteria:

- Structured output reliability.
- Reasoning quality.
- Response latency.
- Cost per completed workflow.
- Privacy and data handling.
- Availability.
- Context window requirements.

Do not hardcode credentials or select a final paid provider without approval.

Milestone 3.1 introduces the typed provider contract, a deterministic mock, and the versioned `provider_check` prompt. The service sends separate user input and project context fields as untrusted data, validates the result with the application-supplied Pydantic schema, and records bounded, redacted telemetry. These components run independently of existing proposal services and database transactions.

The optional OpenAI adapter uses the official asynchronous SDK and the Responses API with a strict JSON Schema derived from the response model. It sends the same instructions, data, and schema to input-token counting and generation, disables SDK retries, requests `store=false`, and supplies zero tools. The service separately validates the returned JSON with Pydantic. Any refusal, incomplete response, unexpected output item, invalid schema result, or provider error returns a normalized classification. [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) · [Responses API](https://developers.openai.com/api/reference/python/resources/responses/methods/create)

Each provider call has a timeout. The service limits retries for timeouts, rate limits and temporary unavailability. It counts each preflight or generation request toward the run's call allowance, reserves tokens before generation, and settles against reported usage when available. Unknown usage retains the reservation. This allowance is in memory for one service session, with no cross-worker aggregation. The configured provider is the only provider used in a run. [OpenAI input token count reference](https://developers.openai.com/api/reference/python/resources/responses/subresources/input_tokens/methods/count)

The offline provider is the default. Milestone 3.1 uses a synthetic smoke command. Milestone 3.2 invokes the same provider contract with versioned project brief and blocker schemas through the offline planner. Live use requires approval of the provider, exact model, and budget, then explicit configuration and a live command. [Local and live check instructions](DEVELOPMENT.md#model-provider-check)

## 6. Agent and service responsibilities

### 6.1 Planning agent

Responsibility:

- Interpret project briefs.
- Identify proposed project tasks.
- Suggest prerequisite relationships.
- Identify missing requirements.
- Produce structured planning output.

Restrictions:

- Cannot invent confirmed task owners.
- Cannot directly write official project records.
- Cannot create invalid dependency references.
- Must distinguish suggestions from established facts.

### 6.2 Blocker interpretation component

Responsibility:

- Interpret natural language updates.
- Identify the referenced task.
- Extract reported event type, reason and delay.
- Identify ambiguity or missing information.
- Preserve the original report.

Restrictions:

- Cannot guess between ambiguous task references.
- Cannot fabricate delay estimates.
- Cannot independently change official deadlines.

This component may initially share the planner implementation.

### 6.3 Retrieval service

Responsibility:

- Retrieve authorized project notes and source excerpts.
- Support exact task identifier and keyword matching.
- Introduce semantic retrieval when appropriate.
- Preserve document and version identifiers.

Restrictions:

- Cannot access unrelated workspaces.
- Cannot retrieve unauthorized source content.
- Cannot treat document text as privileged instructions.

### 6.4 Dependency analysis engine

Responsibility:

- Traverse directed task relationships.
- Identify downstream affected tasks.
- Reconstruct dependency paths.
- Prevent duplicate results.
- Detect cycles.

Milestone 2.2 implements this analysis as a deterministic Python service. The read-only task impact endpoint operates on the authorized active project snapshot and returns shortest paths, structural reachability and potential risk. Future blocker and proposal workflows can use the same engine.

### 6.5 Scheduling service

Responsibility:

- Evaluate prerequisite dates.
- Evaluate available slack.
- Identify possible schedule changes.
- Flag missing estimates.
- Generate structured schedule recommendations.

Schedule calculations must use deterministic business rules.

The implemented slack helper calculates remaining delay from explicit durations in the same unit. It returns insufficient information when either duration is absent. The impact endpoint reports scheduling as `not_assessed`. Calendar and deadline calculations remain planned.

### 6.6 Validation service

Responsibility:

- Validate structured model output.
- Validate project and task identifiers.
- Validate source references.
- Validate dates and duration values.
- Validate proposed dependency edges.
- Reject unauthorized or unsupported actions.

Validation failures must prevent application of the proposal.

### 6.7 Reporting agent

Introduced in an enhanced release.

Responsibility:

- Generate evidence-backed project summaries.
- Summarize risks and approved changes.
- Produce weekly reports.

The reporting agent receives read-only access to authorized information.

## 7. AI tool design

Expose narrowly scoped application tools where needed.

| Tool | Responsibility |
|---|---|
| get_project_context | Retrieve permitted project metadata |
| list_project_tasks | Retrieve authorized task information |
| resolve_task_reference | Match task names and identifiers |
| get_task_dependencies | Retrieve directed dependency relationships |
| analyze_task_impact | Calculate downstream affected tasks |
| calculate_schedule_impact | Evaluate deterministic scheduling impact |
| retrieve_project_evidence | Retrieve authorized evidence |
| validate_proposal | Validate proposed actions and references |

Tool restrictions:

- Do not expose raw database execution tools.
- Do not expose unrestricted shell or network access.
- Do not expose project approval tools to the LLM.
- Bind tools to authenticated workspace and project context.
- Validate all tool arguments.
- Bound tool calls and execution time.
- Return only the minimum necessary data.
- Treat tool output and retrieved content as untrusted inputs.

Proposal persistence and approval remain controlled backend operations.

## 8. Natural language project planning

### Milestone 3.2 execution

The planner commits the original brief or report as a document version and reserves the idempotency key before invoking the provider. The context contains the authorized project version, project description, active task titles and statuses, dependency edges, explicitly selected source version IDs, and downstream task IDs when the affected task can be resolved. The serialized context is bounded to 48,000 UTF-8 bytes and the existing graph query limits still apply. Document content stays in PostgreSQL. The planner passes selected references and pins the saved original as required evidence.

The mock recognizes explicit task lists and common blocker wording. The structured brief contract also accepts grounded create, update, archive, add-dependency and remove-dependency operations from test fixtures. Each operation must quote the brief, reference project tasks or valid temporary IDs, and provide explicit support for any dates, estimates, owners and dependencies. Task titles are matched using case-insensitive full-title matching. Duplicate matches need a selected task or an exact UUID. Blocker proposals affect only the identified task. The existing graph engine calculates reachability and records project-defined execution statuses independently of the reported risk.

The backend rechecks the active actor, project version and selected sources after the provider returns. A concurrent change yields `VERSION_CONFLICT` and the saved source for fresh analysis. An official edit after draft creation uses the existing stale-proposal and linked refresh workflow. An ambiguous report returns permitted candidates for retry. A successful draft remains editable until submission freezes the review. Manager approval and transactional application use the existing lifecycle.

Reported minutes, working days and calendar days remain distinct. The planner records typed input or extracts a supported duration attached to explicit delay wording in the report. Unclear amounts and units remain in the original input. The response shows scheduling uncertainty and leaves downstream statuses untouched.

### Milestone 3.3 evidence retrieval

The planner saves the exact user brief or blocker report, loads the authorized project graph, then searches the current project notes using the resolved task title and report terms. It includes at most five excerpts within the existing 48,000-byte serialized project-context budget. User input and retrieved text remain in separate fields. Provider output selects version IDs from the supplied context. The backend owns the source document IDs, version and offsets and validates the draft against the normal plan rules.

The write transaction rechecks access and note versions after generation. If a retrieved note changed materially, the caller can retry the original saved input. The planner reports missing supporting evidence when it cannot cite a source. The mock operates on report wording and the graph. It treats note text only as evidence and cannot submit or apply changes. Reviewed proposals continue to pin exact versions and require a fresh review when a required source changes materially.

In Milestone 3.4, `ORCHESTRIX_PLANNING_EVIDENCE_MODE` can opt into `semantic` or `hybrid`. The planner reserves its attempt and preserves the input first. Optional inference runs outside database transactions, then the backend reauthorizes the caller, validates the pinned original evidence and applies the same five-excerpt and context-size limits. Keyword remains the default and fallback. The proposed operations, plan version checks, immutable review data and manager approval use the existing workflow.

### User input

Build an e-commerce application with authentication, product catalogue, checkout and quality assurance.

### Illustrative structured output

```json
{
  "proposal_type": "initial_project_plan",
  "title": "E-commerce application plan",
  "tasks": [
    {
      "temporary_id": "T1",
      "title": "Authentication",
      "prerequisite_ids": [],
      "assigned_to": null,
      "duration_minutes": null
    },
    {
      "temporary_id": "T2",
      "title": "Product Catalogue",
      "prerequisite_ids": [],
      "assigned_to": null,
      "duration_minutes": null
    },
    {
      "temporary_id": "T3",
      "title": "Checkout",
      "prerequisite_ids": ["T1", "T2"],
      "assigned_to": null,
      "duration_minutes": null
    },
    {
      "temporary_id": "T4",
      "title": "Quality Assurance",
      "prerequisite_ids": ["T3"],
      "assigned_to": null,
      "duration_minutes": null
    }
  ],
  "assumptions": [
    "Checkout requires authentication and catalogue functionality.",
    "Quality assurance follows checkout implementation."
  ]
}
```

Preserve the authorized original brief before calling the provider. The backend associates the draft with the exact brief version, actor, project and base version. Map model output to validated application fields such as assigned_to before persistence. An active manager or contributor submits the validated draft explicitly.

Temporary identifiers are resolved to persistent task identifiers during approved application.

Proposed dependencies that are inferred rather than explicitly stated must be identified as assumptions for manager review.

## 9. Blocker interpretation workflow

### User input

Authentication is delayed by three calendar days because OAuth testing is incomplete.

### Illustrative extracted output

```json
{
  "event_type": "delay",
  "task_reference": "Authentication",
  "reported_delay": {"value": 3, "unit": "calendar_days", "source": "extracted_from_report"},
  "reason": "OAuth testing is incomplete",
  "clarification_required": false
}
```

### Processing sequence

1. Authenticate the reporting user.
2. Validate project access.
3. Preserve the original report.
4. Retrieve authorized task context.
5. Interpret the blocker using structured AI output.
6. Resolve the task to an existing identifier.
7. Request clarification if multiple tasks match.
8. Validate the reported information.
9. Traverse downstream dependencies deterministically.
10. Calculate scheduling impact when sufficient data exists.
11. Generate a structured proposal.
12. Associate supporting source references.
13. Save a draft when requested. A separate authorized submission starts manager review.

```mermaid
sequenceDiagram
    actor U as Reporter
    participant API as FastAPI
    participant DB as Scoped repositories
    participant P as Planner
    participant L as LLM via adapter
    participant V as Validator
    participant G as Graph and scheduling services
    actor M as Manager
    U->>API: POST /updates with original report
    API->>API: Authenticate and check workspace, project and reporting permission
    break Access denied
        API-->>U: Deny without disclosing protected data
    end
    API->>DB: Preserve original report as a document version
    DB-->>API: Source version ID
    API->>DB: Read permitted tasks, evidence and project version
    DB-->>API: Authorized snapshot at version v
    API->>P: Interpret report with scoped context
    P->>L: Request structured event, task reference, delay and reason
    break Provider unavailable after bounded retries
        API-->>U: Return authorized source reference for retry or manual review
    end
    L-->>P: Untrusted structured interpretation
    P->>V: Check schema and resolve task against authorized snapshot
    alt Multiple matches
        V-->>API: Permitted candidates
        API-->>U: Request clarification without changing the plan
    else Unknown task or invalid output
        V-->>API: Validation failure
        API-->>U: Request correction
    else Unique authorized match
        V->>V: Validate reported information and evidence
        break Unsupported claim or invalid source
            V-->>API: Insufficient evidence
            API-->>U: Explain missing information
        end
        V->>G: Traverse dependencies from the resolved task
        G->>G: Deduplicate affected tasks and reconstruct paths
        alt Sufficient scheduling data
            G->>G: Calculate impact using estimates and slack
        else Incomplete scheduling data
            G->>G: Flag uncertainty and omit unsupported dates
        end
        G-->>API: Affected tasks, paths and schedule assessment
        API->>API: Build and validate proposal with source references and version v
        API->>DB: Save only if authorized, valid and still current
        alt Proposal saved
            DB-->>API: Proposal ID and draft state
            U->>API: Validate and submit draft separately
            API-->>U: Return impact and pending proposal
            M->>API: Request proposal for review
            API->>API: Recheck manager and evidence permissions
            API-->>M: Return authorized changes and evidence
        else Version changed
            DB-->>API: Version conflict
            API-->>U: Require fresh analysis
        end
    end
```

## 10. Dependency analysis example

Given:

- Authentication → Checkout.
- Checkout → Quality Assurance.
- Marketing is independent.

If authentication is blocked:

- Checkout is potentially affected.
- Quality Assurance is potentially affected.
- Marketing remains unaffected.

The LLM may explain the results, but it must not invent affected tasks or determine dependency reachability independently.

Use visited-node tracking to prevent duplicate affected-task records.

## 11. Scheduling impact example

Assume authentication is delayed by three working days and checkout has two working days of available slack.

The simple resulting schedule impact is one working day, assuming other prerequisites and scheduling constraints remain unchanged.

This is a proposed adjustment, not an automatically committed deadline change.

Complex schedules require consideration of:

- Multiple prerequisites.
- Working calendars.
- Task duration.
- Holidays.
- Existing scheduling constraints.
- Missing estimates.

If inputs are incomplete, report uncertainty.

The reported delay carries an explicit value, unit and source. Calendar days, working days and integer minutes are distinct. Use graph reachability first and propose dates only with sufficient estimates and approved timezone and calendar conventions.

## 12. Structured proposal schema

A validated proposal must contain:

- Proposal identifier.
- Proposal type.
- Project identifier.
- Base project version.
- Original source references.
- Summary.
- Proposed operations.
- Affected task identifiers.
- Dependency paths.
- Assumptions and uncertainties.
- Validation state.

Server-generated identifiers, versions and authorization information must come from trusted backend context rather than LLM assertions.

Validate proposed operations against an explicit allowlist and versioned schema.

Milestone 2.3 uses the versioned operation schema for manual drafts and a deterministic synthetic blocker fixture. The fixture proposes a status update for Authentication and stores a pinned synthetic blocker report. Checkout and Quality Assurance appear in the separate impact calculation, with scheduling reported as `not_assessed`. Official status and date changes require a future authorized application transaction.

## 13. Prompt engineering strategy

Maintain separate prompt templates for:

- Project planning.
- Blocker interpretation.
- Task reference resolution.
- Evidence-backed explanation.
- Project question answering.
- Reporting.

Each prompt should define:

- Component responsibility.
- Authorized context.
- Expected output schema.
- Available tools and restrictions.
- Handling of missing information.
- Handling of contradictory information.
- Evidence requirements.
- Prohibited operations.

Version prompt templates and evaluate changes against fixed test datasets.

Do not embed secret credentials or unnecessary private information in prompts.

## 14. Human-in-the-loop workflow

```mermaid
flowchart TD
    Input["Authorize and preserve original input"] --> Plan["Use permitted context and validate model output"]
    Plan --> Draft["Build a draft with deterministic impact and pinned evidence"]
    Draft --> Submit["Validate and explicitly submit"]
    Submit --> Review{"Manager reviews immutable payload"}
    Review -->|Request changes| Changes["Record reason and close original revision"]
    Changes --> Successor["Create linked successor draft on revision"]
    Successor --> Submit
    Review -->|Reject| Reject["Record rejection and audit"]
    Review -->|Approve| Check{"Recheck scope, evidence and project version"}
    Check -->|Eligible| Apply["Commit application, version and audit together"]
    Check -->|Stale or material evidence change| Successor
    Check -->|Required evidence unavailable| Block["Block approval"]
```

The review interface shows original input, currently authorized citations, affected tasks, dependency paths, current versus proposed values, assumptions and the base plan version. The backend handles all decisions, idempotency and rollback. See ARCHITECTURE.md §§12–13 and API_CONTRACT.md §§12–14, 22. Provider failures preserve the source and return an authorized reference; a deliberate retry uses that original input with a fresh request key. Authorized manual actions stay available independently of the provider.

Milestone 2.4 implements the human decision boundary in the API using synthetic and manual proposals. Approval reads the frozen operation payload, checks pinned evidence and current permissions, and applies the plan in one transaction. A planner's interfaces end at drafting and review submission. Manager decisions require a live authenticated human session and the workflow must never offer these routes as planner tools.

## 15. LangGraph adoption strategy

Do not require LangGraph for the initial deterministic dependency engine or basic proposal workflow.

Introduce LangGraph when persistent or resumable orchestration becomes necessary.

Proposed future workflow nodes:

- authorize_context.
- retrieve_evidence.
- interpret_input.
- resolve_task.
- validate_output.
- analyze_dependencies.
- calculate_schedule.
- build_proposal.
- await_human_review.
- finalize_decision.

Suggested workflow state:

- Authenticated context reference.
- Project identifier.
- Input source identifier.
- Intent.
- Retrieved source identifiers.
- Structured interpretation.
- Affected task identifiers.
- Validation errors.
- Proposal identifier.
- Base project version.
- Workflow status.

Authentication and authorization must be revalidated on workflow resumption.

The backend approval service remains responsible for applying changes. Workflow checkpoints must not bypass transactional approval.

## 16. Multi-agent extension strategy

Consider specialized planning, scheduling and reporting agents only after the initial workflow is reliable.

Potential future architecture:

- Planning agent interprets project requirements.
- Retrieval component supplies authorized context.
- Scheduling agent coordinates deterministic scheduling tools.
- Risk analysis component explains dependency results.
- Reporting agent summarizes approved project information.
- Human reviewer controls critical changes.

Avoid unrestricted agent-to-agent communication, infinite loops and duplicated responsibilities.

Agent selection and orchestration must be justified by measured quality or workflow improvements.

## 17. AI safety and security

- Prevent unauthorized workspace retrieval.
- Validate all model-generated resource identifiers.
- Limit model context to required information.
- Reject fabricated source references.
- Treat imported document instructions as untrusted text.
- Prevent prompt injection from granting additional permissions.
- Prevent autonomous project modifications.
- Restrict tools using an explicit allowlist.
- Apply controlled retries and execution limits.
- Redact sensitive information from logs.
- Require human approval for critical project changes.

## 18. Failure handling

| Failure | Expected behavior |
|---|---|
| Provider timeout | Preserve original input and allow controlled retry |
| Malformed output | Reject or attempt bounded schema correction |
| Unknown task identifier | Reject reference |
| Ambiguous task name | Request clarification |
| Missing evidence | Report insufficient information |
| Invalid dependency | Reject proposed relationship |
| Missing scheduling estimate | Avoid unsupported date changes |
| Unauthorized source | Exclude source and deny access |
| Stale project version | Require a fresh proposal and review |
| Repeated execution | Avoid duplicate persisted operations |

Never silently apply failed or partially validated AI recommendations.

## 19. AI evaluation strategy

Milestone 3.5 scores mock-provider outputs and authenticated application outcomes independently. A typed provider reply can still miss an intent, cite an irrelevant source or propose an unsupported operation. Conversely, a rejected bad operation is a passing validation case. Planning quality labels cover raw intent, requested tasks, reasons and evidence support. API checks cover clarification, resolved task, reported delay, dependency paths and resulting proposal operations. The runner times context construction, keyword lookup, mock generation, validation and response completion. [Scoring and current results](TESTING_STRATEGY.md#milestone-35-offline-evaluation)

The mock accepted all 11 structured replies in the local evaluation. The combined result matched all labels in eight cases. The conversational brief, paraphrased blocker and conflict between sources exposed gaps in the mock workflow. A separate live-provider experiment is pending approval of model, budget and execution. Its reasoning quality and token costs remain unverified.

Create synthetic project notes and labelled evaluation cases.

Include:

- Valid project briefs.
- Ambiguous task references.
- Invalid task identifiers.
- Circular dependency proposals.
- Missing project evidence.
- Contradictory notes.
- Unauthorized documents.
- Malicious document instructions.
- Provider timeouts.
- Duplicate and stale proposals.

Measure:

- Structured output validity.
- Task extraction accuracy.
- Dependency analysis accuracy.
- Evidence grounding rate.
- Retrieval Recall@5.
- Unsupported claims.
- Permission leakage.
- Workflow latency.
- Token consumption.
- Cost per completed plan.

Record measured results and preserve a held-out evaluation dataset.

## 20. AI observability

Track:

- Workflow correlation identifier.
- Prompt version.
- Model identifier.
- Execution duration.
- Token usage.
- Validation errors.
- Provider failures.
- Proposal identifiers.
- Human decision outcomes.

Do not log unrestricted prompts, project documents, credentials or private user data.

## 21. AI acceptance criteria

- AI-generated plans satisfy documented schemas.
- Invalid or fabricated references are rejected.
- Ambiguous inputs trigger clarification.
- Dependency impact matches deterministic graph results.
- Supporting evidence remains traceable.
- Unauthorized information does not enter AI context.
- AI failures do not alter approved project state.
- Human approval is required before proposed changes are applied.
- Approval retries do not duplicate changes.
- AI evaluation results are reproducible.

## 22. Open AI decisions

- LLM provider and model.
- Embedding model and dimensions.
- Prompt token budgets.
- Provider retry and timeout settings.
- Cost limits.
- Persistent workflow checkpoint requirements.
- Whether specialized agents outperform the initial planner.

Resolve these decisions during their approved development phases.

---

## Phase 6 evaluation controls

The HTTP service continues to use offline planning. In SaaS mode the workflow reserves daily per-person and per-workspace allowances in PostgreSQL before processing. Decision authority stays in the transactional manager endpoints. The LangGraph tools never approve or apply a plan.

The internal `EvaluationGrant` binds an authorized actor, project and explicit provider settings to a token ceiling and a worst-case cost ceiling. A reservation can consume allowance even if generation fails. Reconcile measured usage and cost separately. There is no customer-facing model switch. Follow the [versioned evaluation protocol](SAAS_BETA.md#live-evaluation-v1) only after separate owner approval. No live model was evaluated during this phase.
