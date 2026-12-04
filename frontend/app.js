"use strict";

const $ = (id) => document.getElementById(id);
const views = { planner: "Planner", calendar: "Calendar", chat: "Chat" };
const examples = [
  {
    label: "Interview prep",
    goal: "Prepare for a software engineering interview in 70 minutes",
    title: "Software engineering interview prep",
    steps: [
      ["Review the role and pick three topics to practice.", 10],
      ["Solve one timed coding problem and explain your approach aloud.", 30],
      ["Draft two examples of technical decisions you made.", 20],
      ["Review gaps and note what to practice next.", 10],
    ],
  },
  {
    label: "Meal prep",
    goal: "Prep three vegetarian lunches using chickpeas, rice, and spinach",
    title: "Three chickpea and rice lunch bowls",
    steps: [
      ["Start cooking the rice and rinse the chickpeas.", 10],
      ["Season the chickpeas and cook them with the spinach.", 20],
      ["Divide everything into three containers and refrigerate promptly.", 10],
    ],
  },
  {
    label: "Weekend reset",
    goal: "Do a 45-minute weekend reset for my desk and apartment",
    title: "45-minute weekend reset",
    steps: [
      ["Collect clutter and return items to their usual places.", 15],
      ["Clear your desk and wipe down the surfaces you use most.", 20],
      ["Set out what you need for your first task on Monday.", 10],
    ],
  },
];

let token = "";
let account = null;
let accountVersion = 0;
let signup = false;
let currentView = "planner";
let renderCount = 0;

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (className) element.className = className;
  return element;
}

class RequestError extends Error {}

async function api(path, { method = "GET", data } = {}) {
  const version = accountVersion;
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  if (data) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, { method, headers, body: data ? JSON.stringify(data) : undefined });
  } catch {
    throw new RequestError("The LifeSync server could not be reached. Check that it is running.");
  }
  if (version !== accountVersion) throw new RequestError("");
  const body = await response.json().catch(() => null);
  if (version !== accountVersion) throw new RequestError("");
  if (!response.ok) {
    if (response.status === 401 && token) {
      setAccount(null);
      throw new RequestError("Your session expired. Sign in again.");
    }
    const detail = body?.detail;
    throw new RequestError(typeof detail === "string" ? detail : "Check the information and try again.");
  }
  return body;
}

function setAccount(user, accessToken = "") {
  const signedOut = account && !user;
  account = user;
  token = accessToken;
  accountVersion += 1;
  $("mode-label").textContent = user ? "Signed in" : "Demo mode";
  $("mode-label").title = user?.email || "Sample data";
  $("account-button").textContent = user ? "Sign out" : "Sign in";
  $("calendar-description").textContent = user
    ? "Availability comes from the calendar configured for this LifeSync instance."
    : "Preview the scheduling flow with a sample calendar.";
  for (const id of ["plan-error", "calendar-error", "chat-error"]) $(id).textContent = "";
  $("plan-result").replaceChildren();
  $("calendar-result").replaceChildren();
  $("message").value = "";
  if (signedOut) {
    $("goal").value = "";
    $("calendar-goal").value = "Practice interview questions";
  }
  $("chat-history").replaceChildren();
  if (!user) renderSample(examples[0]);
  if (currentView === "chat") loadHistory();
}

function navigate(view, { focus = true } = {}) {
  if (!Object.hasOwn(views, view)) return;
  currentView = view;
  for (const name of Object.keys(views)) $(`${name}-view`).hidden = view !== name;
  for (const button of document.querySelectorAll(".nav-item")) {
    if (button.dataset.view === view) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  $("current-view").textContent = views[view];
  document.title = `LifeSync · ${views[view]}`;
  if (focus) {
    const heading = $(`${view}-title`);
    heading.tabIndex = -1;
    heading.focus({ preventScroll: true });
  }
  if (view === "chat") loadHistory();
}

async function submit(form, errorId, progressLabel, action) {
  const button = form.querySelector('[type="submit"]');
  if (button.disabled) return;
  const original = [...button.childNodes];
  const version = accountVersion;
  button.disabled = true;
  button.textContent = progressLabel;
  $(errorId).textContent = "";
  try {
    await action();
  } catch (error) {
    if (version === accountVersion || error.message === "Your session expired. Sign in again.") {
      $(errorId).textContent = error instanceof RequestError ? error.message : "Something went wrong. Try again.";
    }
  } finally {
    button.replaceChildren(...original);
    button.disabled = false;
  }
}

function renderPlan(target, plan, label, continuePlan) {
  const panel = node("section", null, "panel");
  const heading = node("div", null, "result-heading");
  heading.append(node("h2", plan.needs_clarification ? "One detail before we plan" : plan.title || "Your plan"));
  if (label) heading.append(node("span", label, "badge"));
  panel.append(heading);
  if (plan.needs_clarification) {
    panel.append(node("p", plan.question || "Add more detail to your goal and try again."));
    const revise = node("button", "Add details", "button secondary");
    revise.type = "button";
    revise.addEventListener("click", continuePlan);
    panel.append(revise);
  } else {
    if (plan.total_minutes != null) panel.append(node("p", `${plan.total_minutes} minutes estimated`, "result-meta"));
    const list = node("ol", null, "steps");
    renderCount += 1;
    for (const [index, step] of (plan.steps || []).entries()) {
      const item = node("li", null, "step");
      const checkbox = node("input");
      checkbox.type = "checkbox";
      checkbox.id = `step-${renderCount}-${index}`;
      const label = node("label", step.instruction);
      label.htmlFor = checkbox.id;
      item.append(checkbox, label, node("span", `${step.duration_minutes} min`, "step-time"));
      list.append(item);
    }
    panel.append(list);
    const details = node("div", null, "plan-details");
    for (const [title, items] of [["Assumptions", plan.assumptions], ["Materials and groceries", plan.shopping_list], ["Tips", plan.tips]]) {
      if (!items?.length) continue;
      const group = node("div");
      const values = node("ul");
      for (const value of items) values.append(node("li", value));
      group.append(node("h3", title), values);
      details.append(group);
    }
    if (details.childElementCount) panel.append(details);
  }
  target.append(panel);
}

function renderSample(example) {
  const target = $("plan-result");
  target.replaceChildren();
  renderPlan(target, {
    title: example.title,
    total_minutes: example.steps.reduce((total, [, minutes]) => total + minutes, 0),
    steps: example.steps.map(([instruction, duration_minutes]) => ({ instruction, duration_minutes })),
  }, "Example plan");
}

function focusGoal(id) {
  $(id).focus();
  $(id).setSelectionRange($(id).value.length, $(id).value.length);
}

function revealResult(id) {
  const heading = $(id).querySelector("h2");
  heading.tabIndex = -1;
  heading.focus({ preventScroll: true });
  heading.scrollIntoView({ block: "nearest" });
}

for (const example of examples) {
  const button = node("button", example.label, "chip");
  button.type = "button";
  button.addEventListener("click", () => {
    $("goal").value = example.goal;
    $("plan-error").textContent = "";
    if (!account) renderSample(example);
    focusGoal("goal");
  });
  $("example-buttons").append(button);
}

$("plan-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const goal = $("goal").value.trim();
  submit(event.currentTarget, "plan-error", "Building your plan…", async () => {
    if (!goal) throw new RequestError("Enter a goal to get started.");
    if (!account) {
      const example = examples.find((item) => item.goal === goal);
      if (example) {
        renderSample(example);
        revealResult("plan-result");
        return;
      }
      openAuth();
      return;
    }
    const plan = await api("/api/chat/plan", { method: "POST", data: { goal } });
    $("plan-result").replaceChildren();
    renderPlan($("plan-result"), plan, "", () => focusGoal("goal"));
    revealResult("plan-result");
  });
});

function localInput(date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

function sampleSchedule(start, end, minutes, count) {
  const duration = minutes * 60_000;
  const distance = end - start;
  const sessions = [];
  const busyStart = start.getTime() + distance / 4;
  const busyEnd = start.getTime() + distance / 2;
  for (const [left, right] of [[start.getTime(), busyStart], [busyEnd, end.getTime()]]) {
    for (let cursor = left; cursor + duration <= right && sessions.length < count; cursor += duration) {
      sessions.push({ start: new Date(cursor).toISOString(), end: new Date(cursor + duration).toISOString() });
    }
  }
  return { scheduled_sessions: sessions, unplaced_sessions: count - sessions.length };
}

function renderSchedule(result, demo) {
  const target = $("calendar-result");
  target.replaceChildren();
  const panel = node("section", null, "panel");
  const heading = node("div", null, "result-heading");
  heading.append(node("h2", "Suggested sessions"));
  if (demo) heading.append(node("span", "Sample calendar", "badge"));
  panel.append(heading);
  const sessions = result.scheduled_sessions;
  const format = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
  if (sessions.length) {
    const list = node("ul", null, "session-list");
    for (const session of sessions) {
      list.append(node("li", format.formatRange(new Date(session.start), new Date(session.end)), "session-row"));
    }
    panel.append(list);
  }
  if (result.unplaced_sessions) {
    const count = result.unplaced_sessions;
    panel.append(node("p", `${count} ${count === 1 ? "session did" : "sessions did"} not fit. Try a wider window or shorter sessions.`));
  }
  target.append(panel);
  if (result.plan) renderPlan(target, result.plan, "Goal checklist", () => focusGoal("calendar-goal"));
}

$("calendar-form").addEventListener("submit", (event) => {
  event.preventDefault();
  submit(event.currentTarget, "calendar-error", "Finding sessions…", async () => {
    const start = new Date($("window-start").value);
    const end = new Date($("window-end").value);
    const session_minutes = Number($("session-minutes").value);
    const session_count = Number($("session-count").value);
    const goal = $("calendar-goal").value.trim();
    if (!goal) throw new RequestError("Enter a goal for the sessions.");
    if (!(end > start)) throw new RequestError("Choose an end time after the start.");
    if (end - start > 7 * 24 * 60 * 60_000) throw new RequestError("Choose a window of at most seven days.");
    const demo = !account;
    const result = demo ? sampleSchedule(start, end, session_minutes, session_count) : await api("/api/chat/calendar-plan", {
      method: "POST", data: {
        goal, session_count, session_minutes, window: { start: start.toISOString(), end: end.toISOString() },
      },
    });
    renderSchedule(result, demo);
    revealResult("calendar-result");
  });
});

function showExchange(message, response) {
  for (const [speaker, text, className] of [["You", message, "message user"], ["LifeSync", response, "message"]]) {
    const entry = node("div", null, className);
    entry.append(node("strong", speaker), node("p", text));
    $("chat-history").append(entry);
  }
  $("chat-history").scrollTop = $("chat-history").scrollHeight;
}

let historyRequest = 0;
async function loadHistory() {
  const request = ++historyRequest;
  const version = accountVersion;
  const history = $("chat-history");
  history.replaceChildren();
  if (!account) {
    history.append(node("p", "Sign in to send a message and see your saved exchanges.", "field-caption"));
    return;
  }
  try {
    const items = await api("/api/chat/history");
    if (request !== historyRequest || version !== accountVersion) return;
    history.replaceChildren();
    if (!items.length) history.append(node("p", "Your conversation starts here.", "field-caption"));
    for (const item of items) showExchange(item.message, item.response);
  } catch (error) {
    if (request === historyRequest && version === accountVersion) {
      $("chat-error").textContent = error instanceof RequestError ? error.message : "Could not load chat history.";
    }
  }
}

$("chat-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const message = $("message").value.trim();
  submit(event.currentTarget, "chat-error", "Sending…", async () => {
    if (!account) { openAuth(); return; }
    if (!message) throw new RequestError("Enter a message first.");
    await api("/api/chat", { method: "POST", data: { message } });
    if ($("message").value.trim() === message) $("message").value = "";
    await loadHistory();
  });
});

function setAuthMode(createAccount) {
  signup = createAccount;
  $("auth-title").textContent = signup ? "Create your LifeSync account" : "Sign in to LifeSync";
  $("auth-submit").textContent = signup ? "Create account" : "Sign in";
  $("auth-toggle").textContent = signup ? "Already have an account? Sign in" : "Create an account";
  $("password").autocomplete = signup ? "new-password" : "current-password";
  $("password").minLength = signup ? 8 : 0;
  $("auth-error").textContent = "";
}

function openAuth() {
  if ($("auth-dialog").open) return;
  setAuthMode(false);
  $("auth-dialog").showModal();
  $("email").focus();
}

$("auth-form").addEventListener("submit", (event) => {
  event.preventDefault();
  submit(event.currentTarget, "auth-error", signup ? "Creating account…" : "Signing in…", async () => {
    const result = await api(signup ? "/api/auth/signup" : "/api/auth/login", {
      method: "POST", data: { email: $("email").value.trim(), password: $("password").value },
    });
    setAccount(result.user, result.access_token);
    $("auth-form").reset();
    $("auth-dialog").close();
  });
});

$("close-auth").addEventListener("click", () => $("auth-dialog").close());
$("auth-dialog").addEventListener("close", () => { $("password").value = ""; });
$("auth-toggle").addEventListener("click", () => {
  if (!$("auth-submit").disabled) setAuthMode(!signup);
});
$("account-button").addEventListener("click", () => account ? setAccount(null) : openAuth());
for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => navigate(button.dataset.view));
}

const tomorrow = new Date();
tomorrow.setDate(tomorrow.getDate() + 1);
tomorrow.setHours(9, 0, 0, 0);
$("window-start").value = localInput(tomorrow);
tomorrow.setHours(13);
$("window-end").value = localInput(tomorrow);
$("timezone-caption").textContent = `Times shown in ${Intl.DateTimeFormat().resolvedOptions().timeZone}.`;
renderSample(examples[0]);
