const statusPanel = document.querySelector("#action-status");
let pending = false;
const planningPanel = document.querySelector("#planning");
const planningResult = document.querySelector("#planning-result");
const retryForm = document.querySelector('form[data-action="retry-planning"]');
const planningCandidate = document.querySelector("#planning-candidate");
const isId = (value) => typeof value === "string" && /^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(value);

const messages = {
  INVALID_CREDENTIALS: "The email address or password is incorrect.",
  ACCESS_DENIED: "Your current role cannot perform this action.",
  RESOURCE_NOT_FOUND: "The item is unavailable. Your access may have changed.",
  CSRF_REJECTED: "The request could not be verified. Reload the page and try again.",
  RATE_LIMIT_EXCEEDED: "Too many requests. Wait a moment before trying again.",
  VALIDATION_ERROR: "Check the entered fields and try again.",
  VERSION_CONFLICT: "The submitted version does not match the current plan. Reload before deciding.",
  PROPOSAL_EVIDENCE_CHANGED: "Required evidence changed. Refresh the proposal for a fresh review.",
  REQUIRED_EVIDENCE_UNAVAILABLE: "Required evidence is unavailable. Approval is blocked.",
  PROPOSAL_ALREADY_REVIEWED: "This revision already has a decision. Reload to see the outcome.",
  INVALID_PROPOSAL_STATE: "The proposal is no longer eligible for this action. Reload to see its current state.",
  INVALID_PROPOSAL_OPERATIONS: "The proposed operations are no longer valid on the current plan.",
  NO_MEANINGFUL_PROPOSAL_CHANGES: "This proposal would leave the official plan unchanged.",
  INVALID_SOURCE_REFERENCE: "One or more cited source versions are unavailable.",
  DOCUMENT_VERSION_CONFLICT: "A newer note version exists. Keep a copy of your edits, then reload the note.",
  DOCUMENT_PAYLOAD_TOO_LARGE: "Enter a shorter note and try again.",
  DOCUMENT_NOT_INDEXABLE: "This note has no text that can be indexed.",
  SEMANTIC_RETRIEVAL_UNAVAILABLE: "Semantic indexing is unavailable. Keyword search is still available.",
  PLANNING_EVIDENCE_CHANGED: "The source notes changed during generation. Retry the saved input.",
  REQUEST_IN_PROGRESS: "An equivalent request is still in progress.",
  PROJECT_ARCHIVED: "The project is archived.",
  AI_PROVIDER_UNAVAILABLE: "The planner is unavailable. Retry the saved input or continue with manual planning.",
  INVALID_AI_OUTPUT: "The planner returned invalid output. You can retry the saved input.",
  CIRCULAR_DEPENDENCY: "The proposed dependencies form a cycle. Correct the brief before trying again.",
  INVALID_TASK_REFERENCE: "The task reference is unavailable in this project.",
  UNGROUNDED_OPERATION: "The proposed change could not be verified against the brief.",
};

function announce(message, tone, reload = false) {
  statusPanel.textContent = message;
  statusPanel.dataset.tone = tone;
  statusPanel.hidden = false;
  if (reload) {
    const link = document.createElement("a");
    link.href = window.location.href;
    link.textContent = "Reload this page";
    statusPanel.append(" ", link);
  }
  if (tone !== "pending") {
    statusPanel.focus();
  }
}

function hide(id) {
  const section = document.getElementById(id);
  if (section) section.hidden = true;
}

function show(id) {
  const section = document.getElementById(id);
  if (section) section.hidden = false;
}

function setProposalState(state) {
  const badge = document.querySelector("#proposal-state .state");
  if (badge) {
    badge.dataset.state = state;
    badge.textContent = state[0].toUpperCase() + state.slice(1).replaceAll("_", " ");
  }
}

function showFailure(result, error, action) {
  if (result.status === 401 && action !== "login") {
    window.location.assign("/app/login?expired=1");
    return;
  }
  const code = error?.code;
  if (code === "STALE_PROPOSAL" || code === "PROPOSAL_EVIDENCE_CHANGED") {
    hide("decision-actions");
    hide("draft-actions");
    setProposalState("stale");
    show("refresh-action");
    const current = error.details?.current_project_version;
    const base = error.details?.proposal_base_version;
    let message = messages[code] ?? "The official project changed after this proposal entered review.";
    if (Number.isSafeInteger(current) && Number.isSafeInteger(base)) {
      message += " The review was based on version " + base + ". The current version is " + current + ".";
    }
    announce(message, "error", true);
    return;
  }
  if (["VERSION_CONFLICT", "PROPOSAL_ALREADY_REVIEWED", "INVALID_PROPOSAL_OPERATIONS"].includes(code)) {
    hide("decision-actions");
  }
  if (code === "REQUIRED_EVIDENCE_UNAVAILABLE") {
    const approveForm = document.querySelector('form[data-action="approve"]');
    if (approveForm) approveForm.hidden = true;
  }
  const message = Object.hasOwn(messages, code) ? messages[code] : "The action could not be completed.";
  announce(message, "error", code === "VERSION_CONFLICT" || code === "PROPOSAL_ALREADY_REVIEWED");
}

function bodyFor(form, action) {
  const entries = new FormData(form);
  if (action === "planning") {
    const kind = entries.get("kind") === "updates" ? "updates" : "plans";
    form.dataset.planningKind = kind;
    return { project_id: planningPanel.dataset.project, [kind === "updates" ? "note" : "brief"]: entries.get("text") };
  }
  if (action === "retry-planning") {
    const taskId = entries.get("task_id");
    return isId(taskId)
      ? { source_version_id: form.dataset.source, task_id: taskId }
      : { source_version_id: form.dataset.source };
  }
  if (action === "edit-draft") {
    const operations = JSON.parse(entries.get("operations"));
    if (!Array.isArray(operations)) throw new TypeError();
    return { operations };
  }
  if (action === "revisions") {
    const payload = JSON.parse(entries.get("payload"));
    if (!payload || Array.isArray(payload) || typeof payload !== "object") throw new TypeError();
    return payload;
  }
  if (["login", "fixture", "reject", "request-changes"].includes(action)) {
    return Object.fromEntries(entries);
  }
  if (action === "search-notes") return { q: entries.get("q"), mode: entries.get("mode") ?? "keyword" };
  if (action === "create-note") return { title: entries.get("title"), content: entries.get("content") };
  if (action === "update-note") {
    return { content: entries.get("content"), expected_version: Number(form.dataset.noteVersion) };
  }
  return undefined;
}

function evidenceList(matches, path, showExcerpt) {
  const list = document.createElement("ul");
  list.className = "record-list";
  for (const match of matches) {
    if (!isId(match.document_id) || !isId(match.document_version_id)) continue;
    const item = document.createElement("li");
    const link = document.createElement("a");
    const params = new URLSearchParams({ version: match.document_version_id });
    const hasRange = Number.isSafeInteger(match.excerpt_start) && Number.isSafeInteger(match.excerpt_end);
    if (hasRange) {
      params.set("start", match.excerpt_start);
      params.set("end", match.excerpt_end);
    }
    link.href = path + "/" + match.document_id + "?" + params + (hasRange ? "#excerpt" : "");
    link.textContent = match.document_title + " · Version " + match.version;
    item.append(link);
    if (showExcerpt && match.excerpt) {
      const quote = document.createElement("blockquote");
      quote.textContent = match.excerpt;
      item.append(quote);
    }
    list.append(item);
  }
  return list;
}

function renderPlanning(form, data, sourceId, retry) {
  planningResult.replaceChildren();
  retryForm.hidden = true;
  if (!isId(sourceId)) {
    planningResult.hidden = true;
    return;
  }
  const paragraph = document.createElement("p");
  const original = document.createElement("a");
  original.href = "/api/v1/projects/" + planningPanel.dataset.project + "/planning-sources/" + sourceId;
  original.textContent = "Open saved input";
  paragraph.append(original);
  if (isId(data?.proposal_id)) {
    const review = document.createElement("a");
    review.href = "/app/proposals/" + data.proposal_id;
    review.textContent = "Review proposal draft";
    paragraph.append(" · ", review);
  }
  if (data?.blocked_task) {
    const heading = document.createElement("h3");
    heading.textContent = data.blocked_task.title;
    planningResult.append(heading);
    if (data.reason) {
      const reason = document.createElement("p");
      reason.textContent = data.reason;
      planningResult.append(reason);
    }
    const delay = data.blocked_task.reported_delay;
    if (delay) {
      const duration = document.createElement("p");
      duration.textContent = "Reported delay · " + delay.value + " " + delay.unit.replaceAll("_", " ");
      planningResult.append(duration);
    }
    const list = document.createElement("ul");
    for (const task of data.affected_tasks) {
      const item = document.createElement("li");
      const path = task.dependency_path.map((step) => step.title).join(" → ");
      item.textContent = (task.risk === "potential" ? "Potential impact · " : "Dependency path · ") + path;
      list.append(item);
    }
    if (list.children.length) planningResult.append(list);
    if (data.schedule_assessment === "not_assessed") {
      const assessment = document.createElement("p");
      assessment.textContent = "Schedule impact has not been assessed.";
      planningResult.append(assessment);
    }
  }
  if (data?.missing_information?.length) {
    const missing = document.createElement("ul");
    missing.setAttribute("aria-label", "Missing information");
    for (const message of data.missing_information) {
      const item = document.createElement("li");
      item.textContent = message;
      missing.append(item);
    }
    planningResult.append(missing);
  }
  if (data?.evidence?.length) {
    const heading = document.createElement("h3");
    heading.textContent = "Retrieved evidence";
    const path = "/app/projects/" + planningPanel.dataset.project + "/documents";
    planningResult.append(heading, evidenceList(data.evidence, path, false));
  }
  planningResult.append(paragraph);
  planningResult.hidden = false;
  if (!retry) return;
  retryForm.dataset.source = sourceId;
  retryForm.dataset.planningKind = form.dataset.planningKind;
  planningCandidate.replaceChildren();
  for (const candidate of data?.candidates ?? []) {
    if (!isId(candidate.id)) continue;
    const option = document.createElement("option");
    option.value = candidate.id;
    option.textContent = candidate.title + " · " + candidate.id;
    planningCandidate.append(option);
  }
  const hasCandidates = planningCandidate.options.length > 0;
  planningCandidate.hidden = !hasCandidates;
  document.querySelector("#planning-candidate-label").hidden = !hasCandidates;
  retryForm.hidden = false;
}

function showSuccess(action, data, result, form) {
  if (action === "login" || action === "logout") {
    window.location.assign(action === "login" ? "/app/workspaces" : "/app/login");
    return;
  }
  if (action === "create-note" && isId(data?.id)) {
    window.location.assign(form.dataset.documentList + "/" + data.id);
    return;
  }
  if (action === "update-note" || action === "archive-note") {
    window.location.assign(action === "update-note" ? form.dataset.documentUrl : form.dataset.documentList);
    return;
  }
  if (action === "search-notes") {
    const results = document.getElementById("evidence-results");
    results.replaceChildren();
    if (data.length) results.append(evidenceList(data, form.dataset.documentList, true));
    const requested = form.elements.namedItem("mode")?.value ?? "keyword";
    const delivered = result.headers.get("X-Evidence-Retrieval") ?? "keyword";
    const fallback = requested === delivered ? "" : " Used keyword search.";
    const message = data.length ? `${data.length} evidence ${data.length === 1 ? "match" : "matches"}.` : "No matching evidence.";
    announce(message + fallback, "success");
    return;
  }
  if (action === "index-note") {
    announce(data.created ? "This version is indexed for semantic search." : "This version is already indexed.", "success");
    return;
  }
  if (["fixture", "revisions", "refresh"].includes(action)) {
    if (typeof data?.id === "string" && /^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(data.id)) {
      window.location.assign("/app/proposals/" + data.id);
      return;
    }
  } else if (action === "edit-draft" && data?.state === "draft") {
    window.location.reload();
    return;
  } else if (action === "validate" && data?.state === "validated") {
    setProposalState("validated");
    const submitForm = document.querySelector('form[data-action="submit"]');
    if (submitForm) submitForm.hidden = false;
    announce("Validation passed. The draft is ready to submit for review.", "success", true);
    return;
  } else if (["validate", "submit"].includes(action) && data?.state === "invalid") {
    setProposalState("invalid");
    const submitForm = document.querySelector('form[data-action="submit"]');
    if (submitForm) submitForm.hidden = true;
    announce("Validation found issues. Reload to inspect them.", "error", true);
    return;
  } else if (action === "submit" && data?.state === "in_review") {
    hide("draft-actions");
    setProposalState("in_review");
    announce("Submitted for manager review. The official plan is unchanged.", "success", true);
    return;
  } else if (action === "approve" && data?.state === "applied") {
    hide("decision-actions");
    hide("refresh-action");
    setProposalState("applied");
    const version = result.headers.get("X-Project-Version");
    for (const label of document.querySelectorAll("[data-current-version]")) label.textContent = version;
    announce("Applied at project version " + version + ". Audit event " + data.audit_event_id + ".",
      "success", true);
    return;
  } else if ((action === "reject" && data?.state === "rejected") ||
             (action === "request-changes" && data?.state === "changes_requested")) {
    hide("decision-actions");
    setProposalState(data.state);
    announce(action === "reject" ? "Proposal rejected." : "Changes requested. A linked draft can now be created.",
      "success", true);
    return;
  }
  announce("Reload the page to verify the current state.", "error", true);
}

document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement)) return;

  if (form.hasAttribute("data-filters")) {
    event.preventDefault();
    // An input named action shadows the browser's form.action property.
    const url = new URL(form.getAttribute("action"), window.location.href);
    for (const [field, value] of new FormData(form)) {
      if (typeof value === "string" && value.trim()) url.searchParams.set(field, value.trim());
    }
    window.location.assign(url);
    return;
  }

  const action = form.dataset.action;
  if (!action) return;
  event.preventDefault();
  if (pending || !form.reportValidity()) return;

  let body;
  try {
    body = bodyFor(form, action);
  } catch {
    announce(action === "edit-draft" ? "Enter a valid JSON array of operations." : "Enter a valid JSON object for the revision.", "error");
    return;
  }

  const planning = action === "planning" || action === "retry-planning";
  const serialized = body === undefined ? undefined : JSON.stringify(body);
  if (planning && (!form.dataset.key || form.dataset.lastBody !== serialized)) {
    form.dataset.key = crypto.randomUUID();
    form.dataset.lastBody = serialized;
  }
  pending = true;
  const buttons = [...document.querySelectorAll("form[data-action] button[type=submit]:enabled")];
  for (const button of buttons) button.disabled = true;
  announce("Sending request…", "pending");

  try {
    const csrf = await fetch("/api/v1/auth/csrf", { credentials: "same-origin", redirect: "error" });
    if (!csrf.ok) {
      showFailure(csrf, (await csrf.json()).error, action);
      return;
    }
    const { csrf_token: token } = await csrf.json();
    const headers = { "X-CSRF-Token": token };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (form.dataset.key) headers["Idempotency-Key"] = form.dataset.key;
    if (form.dataset.version) headers["X-Expected-Project-Version"] = form.dataset.version;
    const endpoint = planning
      ? "/api/v1/" + form.dataset.planningKind + (action === "retry-planning" ? "/retry" : "")
      : form.getAttribute("action");
    const result = await fetch(endpoint, {
      method: action === "archive-note" ? "DELETE" : action === "edit-draft" ? "PATCH" : "POST",
      headers,
      body: serialized,
      credentials: "same-origin",
      redirect: "error",
    });
    const payload = result.status === 204 ? {} : await result.json();
    if (planning && result.ok) {
      const data = payload.data;
      const clarify = data.status === "clarification_required";
      const canChoose = data.candidates.length > 0;
      if (action === "retry-planning") delete form.dataset.key;
      renderPlanning(form, data, data.source_version_id, clarify && canChoose);
      announce(clarify ? data.message : data.proposal_id ? "Draft created for review." : "Blocker analysis ready.",
        clarify ? "error" : "success");
    } else if (result.ok) {
      showSuccess(action, payload.data, result, form);
    } else {
      showFailure(result, payload.error, action);
      if (planning && isId(payload.error?.details?.source_version_id)) {
        if (action === "retry-planning") delete form.dataset.key;
        const retry = result.status === 503 || ["VERSION_CONFLICT", "PLANNING_EVIDENCE_CHANGED"].includes(payload.error.code);
        renderPlanning(form, null, payload.error.details.source_version_id, retry);
      }
    }
  } catch {
    announce("The request could not be confirmed. Check the current state before trying again.", "error", true);
  } finally {
    pending = false;
    for (const button of buttons) button.disabled = false;
  }
});
