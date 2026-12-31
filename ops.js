const byId = id => document.getElementById(id);
function el(tag, text, style = "") {
  const node = document.createElement(tag);
  node.className = style;
  node.textContent = text;
  return node;
}
function tag(label) {
  const good = ["Passed", "Verified", "Returned"].includes(label);
  const warn = ["Blocked", "Changed", "Rejected", "Failed", "Interrupted", "Needs review", "Needs signoff"].includes(label);
  return el("span", label, "tag " + (good ? "good" : warn ? "warn" : ""));
}
let selected, last, busy = false;
function renderDetail(task) {
  const panel = byId("detail");
  const section = (label, text) => panel.append(el("h3", label), el("p", text));
  panel.replaceChildren(tag(task.state), el("h2", task.title), el("p", task.summary));
  if (task.checks.length) {
    const list = el("ul", "", "checks");
    for (const check of task.checks) {
      const item = el("li", check.title);
      item.append(tag(check.ok === null ? "Pending" : check.ok ? "Passed" : "Failed"));
      list.append(item);
    }
    panel.append(el("h3", task.state === "Changed" ? "Previous revision checks" : "Required checks"), list);
  }
  if (task.review) section(task.state === "Changed" ? "Review of previous revision" : "Independent review", task.review);
  section("Next action", task.next);
  if (task.revision) panel.append(el("p", (task.run ? "Run " + task.run + " · " : "") + "Current revision " + task.revision, "fine"));
}
function show(data) {
  const done = data.tasks.filter(t => t.state === "Verified").length;
  const next = data.tasks.find(t => t.state !== "Verified");
  byId("progress").textContent = done + " of " + data.tasks.length + " verified" + (next ? " · Next up: " + next.title : "");
  selected ||= (next || data.tasks[0]).id;
  const stages = byId("stages");
  function choose(id) {
    selected = id;
    for (const button of stages.children) button.setAttribute("aria-pressed", String(id === button.dataset.id));
    renderDetail(data.tasks.find(t => t.id === id));
  }
  for (const task of data.tasks) {
    let button = byId("stage-" + task.id);
    if (!button) {
      button = el("button", "", "stage");
      button.id = "stage-" + task.id;
      button.dataset.id = task.id;
      stages.append(button);
    }
    const name = el("span", task.title);
    name.prepend(el("code", task.id));
    button.replaceChildren(name, tag(task.state));
    button.onclick = () => choose(task.id);
  }
  choose(selected);
  byId("count").textContent = data.active + " running";
  byId("cost").textContent = "$" + data.cost.toFixed(5) + " estimated of $" + data.cap + " · " + data.unknown + " unpriced";
  const jobs = byId("jobs");
  jobs.replaceChildren();
  if (!data.jobs.length) jobs.append(el("p", "No assignments recorded in this workspace yet."));
  for (const job of data.jobs) {
    const row = el("div", "", "job");
    const name = el("div", job.task + " · " + job.label);
    name.append(el("time", new Date(job.started * 1000).toLocaleString()));
    row.append(name, el("span", job.model), el("span", job.skill), tag(job.state),
      el("span", job.cost === null ? "Unpriced" : "$" + job.cost.toFixed(6)));
    jobs.append(row);
  }
}
async function refresh() {
  if (busy) return;
  busy = true;
  try {
    const response = await fetch("/ops.json", {cache:"no-store"});
    if (!response.ok) throw new Error();
    const data = await response.json();
    const key = JSON.stringify(data);
    if (key !== last) show(data);
    last = key;
    byId("sync").textContent = "Updated " + new Date().toLocaleTimeString() + " · Auto-refresh every 5s";
  } catch {
    byId("sync").textContent = "Refresh failed. Results may be stale. Try again.";
  } finally { busy = false; }
}
byId("refresh").onclick = refresh;
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, 5000);
