const statusPanel = document.querySelector("#action-status");
let pending = false;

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
  REQUEST_IN_PROGRESS: "An equivalent request is still in progress.",
  PROJECT_ARCHIVED: "The project is archived.",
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
  if (action === "revisions") {
    const payload = JSON.parse(entries.get("payload"));
    if (!payload || Array.isArray(payload) || typeof payload !== "object") throw new TypeError();
    return payload;
  }
  if (["login", "fixture", "reject", "request-changes"].includes(action)) {
    return Object.fromEntries(entries);
  }
  return undefined;
}

function showSuccess(action, data, result) {
  if (action === "login" || action === "logout") {
    window.location.assign(action === "login" ? "/app/workspaces" : "/app/login");
    return;
  }
  if (["fixture", "revisions", "refresh"].includes(action)) {
    if (typeof data?.id === "string" && /^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(data.id)) {
      window.location.assign("/app/proposals/" + data.id);
      return;
    }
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
    announce("Enter a valid JSON object for the revision.", "error");
    return;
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
    const result = await fetch(form.getAttribute("action"), {
      method: "POST",
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
      redirect: "error",
    });
    const payload = result.status === 204 ? {} : await result.json();
    if (result.ok) {
      showSuccess(action, payload.data, result);
    } else {
      showFailure(result, payload.error, action);
    }
  } catch {
    announce("The request could not be confirmed. Check the current state before trying again.", "error", true);
  } finally {
    pending = false;
    for (const button of buttons) button.disabled = false;
  }
});
