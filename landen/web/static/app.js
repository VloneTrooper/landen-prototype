// Landen reviewer console. Vanilla JS, no build step.
const $ = (s, el = document) => el.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const state = { meta: null, cycle: null, selected: null };

function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } }

async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (!r.ok) { const e = await r.json().catch(() => ({ detail: r.statusText })); throw new Error(e.detail || r.statusText); }
  return r.headers.get("content-type")?.includes("json") ? r.json() : r.text();
}
function toast(msg) { const t = document.createElement("div"); t.className = "toast"; t.textContent = msg; document.body.append(t); setTimeout(() => t.remove(), 3500); }
function reviewer() { const v = $("#reviewer").value.trim(); if (!v) { toast("Enter your name in the Reviewer box first."); $("#reviewer").focus(); } return v; }

const label = (fid) => state.meta.fields.find((f) => f.id === fid)?.label ?? fid;
const naicsTitle = (code) => state.meta.naics.find((n) => n.code === code)?.title ?? "";
function fmt(fid, v) {
  if (v === null || v === undefined) return "<em>blank</em>";
  if (fid === "founder_race_ethnicity") return v.length ? v.map(esc).join("; ") : "Not reported";
  if (fid === "naics_code") return `${esc(v)} <small>${esc(naicsTitle(v))}</small>`;
  if (["private_capital_raised", "grant_funding", "revenue"].includes(fid)) return "$" + Number(v).toLocaleString("en-US");
  return esc(v);
}
const shown = (f) => (["accepted", "edited"].includes(f.status) ? f.final : f.proposed);

// ---------------------------------------------------------------- load
async function init() {
  state.meta = await api("/api/meta");
  $("#footer").textContent = `Standards: ${state.meta.standards_version}. Prototype: confirm every counting rule with the funder before filing a real report.`;
  $("#reviewer").value = store("landen.reviewer") || "";
  $("#reviewer").addEventListener("change", (e) => store("landen.reviewer", e.target.value));
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
  $("#cycle").addEventListener("change", (e) => { state.cycle = e.target.value; state.selected = null; refresh(); });
  $("#uploadForm").addEventListener("submit", upload);
  $("#exportBtn").addEventListener("click", () => download(false));
  $("#draftBtn").addEventListener("click", () => download(true));
  $("#auditBtn").addEventListener("click", () => { location.href = `/api/cycles/${enc()}/audit.csv`; });
  $("#signBtn").addEventListener("click", signOff);
  await loadCycles();
}
const enc = () => encodeURIComponent(state.cycle);

async function loadCycles(pick) {
  const cycles = await api("/api/cycles");
  $("#cycle").innerHTML = cycles.map((c) => `<option value="${esc(c.id)}">${esc(c.id)}${c.signed_off_at ? " (signed off)" : ""}</option>`).join("");
  if (!cycles.length) { $("#detail").innerHTML = "<p>No cycles yet. Run <code>python -m landen demo</code> or load a CSV on the “Load a cycle” tab.</p>"; return; }
  state.cycle = pick || (cycles.find((c) => c.id === state.cycle) ? state.cycle : cycles[cycles.length - 1].id);
  $("#cycle").value = state.cycle;
  state.cycles = cycles;
  refresh();
}

function showTab(name) {
  document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === `tab-${name}`));
  if (name === "fields") loadGrid(); if (name === "report") loadReport(); if (name === "audit") loadAudit();
}

async function refresh() {
  const c = (await api("/api/cycles")).find((x) => x.id === state.cycle);
  const n = Object.values(c.counts).reduce((a, b) => a + b, 0);
  const auto = c.counts.auto_accepted || 0;
  const done = auto + (c.counts.accepted || 0) + (c.counts.edited || 0);
  $("#progress").textContent = `${c.companies} startups · ${done} of ${n} values settled · ${Math.round((100 * auto) / n)}% auto-filled · extractor ${c.extractor}`;
  await loadQueue();
  const active = document.querySelector(".tabs button.active").dataset.tab;
  if (active !== "review") showTab(active);
}

// ---------------------------------------------------------------- queue
function qItem(f, cls) {
  const why = (f.flags && f.flags[0]) || `Confidence ${Math.round(f.confidence * 100)}%`;
  const asked = f.status === "asked_founder" ? " · waiting on founder" : "";
  return `<li><button class="${cls}" data-id="${f.id}"><span class="t">${esc(f.canonical_name)} · ${esc(label(f.field).split(" (")[0])}</span>
    <span class="s">${esc(why)}${asked}</span></button></li>`;
}
async function loadQueue() {
  const q = await api(`/api/cycles/${enc()}/queue`);
  $("#openCount").textContent = q.open || "";
  $("#queue").innerHTML = q.needs_review.map((f) => qItem(f, f.id === state.selected ? "sel" : "")).join("") || "<li class='hint'>Queue is clear. Check the report tab.</li>";
  $("#audit").innerHTML = q.audit_sample.map((f) => qItem(f, f.id === state.selected ? "sel" : "")).join("") || "<li class='hint'>No audit items.</li>";
  document.querySelectorAll(".queue button[data-id]").forEach((b) => b.addEventListener("click", () => openField(+b.dataset.id)));
  if (!state.selected && q.needs_review.length) openField(q.needs_review[0].id);
}

// ---------------------------------------------------------------- detail
async function openField(id) {
  state.selected = id;
  document.querySelectorAll(".queue button").forEach((b) => b.classList.toggle("sel", +b.dataset.id === id));
  const f = await api(`/api/fields/${id}`);
  const low = f.confidence < f.threshold;
  const locked = state.cycles.find((c) => c.id === state.cycle)?.signed_off_at;
  const ans = f.answers || {};
  const qmap = { describe: "What it does", team: "Team", funding: "Funding", revenue: "Revenue", demographics: "Self-identification", other: "Other" };
  $("#detail").className = "detail";
  $("#detail").innerHTML = `
    <h3>${esc(f.canonical_name)} · ${esc(label(f.field))}</h3>
    <div class="meta">As written: “${esc(f.name_as_written)}”${f.entity_note ? " · " + esc(f.entity_note) : ""} · status <span class="st ${f.status}">${f.status.replace("_", " ")}</span>${f.audit_sample ? " · audit sample" : ""}</div>
    <div class="cards">
      <div class="vcard"><div class="k">Proposed value</div><div class="v">${fmt(f.field, f.proposed)}</div></div>
      <div class="vcard"><div class="k">Model confidence</div><div class="v ${low ? "low" : ""}">${Math.round(f.confidence * 100)}% <small>threshold ${Math.round(f.threshold * 100)}%</small></div></div>
      ${["accepted", "edited"].includes(f.status) ? `<div class="vcard"><div class="k">Final value (${esc(f.reviewer)})</div><div class="v">${fmt(f.field, f.final)}</div></div>` : ""}
    </div>
    <div class="label">Source sentence${(f.sources || []).length > 1 ? "s" : ""}</div>
    ${(f.sources || []).map((s) => `<blockquote>“${esc(s)}”</blockquote>`).join("") || "<p class='hint'>No source sentence (the founder left this blank).</p>"}
    ${(f.flags || []).length ? `<div class="label">Why it was flagged</div><ul class="flags">${f.flags.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
    ${(f.notes || []).length ? `<div class="label">Notes</div><ul class="notes">${f.notes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
    ${(f.followups || []).map((q) => `<div class="label">Question sent to founder by ${esc(q.created_by)}</div><blockquote>${esc(q.question)}</blockquote>`).join("")}
    <div class="actions">
      <button class="primary" id="acceptBtn" ${locked ? "disabled" : ""}>Accept</button>
      <button id="editBtn" ${locked ? "disabled" : ""}>Edit value</button>
      <button id="askBtn" ${locked ? "disabled" : ""}>Ask founder</button>
    </div>
    <div id="editArea"></div>
    <details><summary>Full survey response</summary>
      <dl class="resp">${Object.entries(qmap).map(([k, l]) => `<dt>${l}</dt><dd>${esc(ans[k]) || "<em>blank</em>"}</dd>`).join("")}</dl>
    </details>`;
  $("#acceptBtn").onclick = async () => { const r = reviewer(); if (!r) return; await api(`/api/fields/${id}/accept`, { method: "POST", body: JSON.stringify({ reviewer: r }) }); next(); };
  $("#editBtn").onclick = () => editForm(f);
  $("#askBtn").onclick = () => askForm(f);
}

function editInput(f) {
  const cur = f.proposed;
  if (f.field === "naics_code") return `<select id="newVal">${state.meta.naics.map((n) => `<option value="${n.code}" ${n.code === cur ? "selected" : ""}>${n.code} ${esc(n.title)}</option>`).join("")}</select>`;
  if (f.field === "founder_race_ethnicity") return `<div class="checks">${state.meta.spd15.map((c) => `<label><input type="checkbox" value="${esc(c)}" ${(cur || []).includes(c) ? "checked" : ""}> ${esc(c)}</label>`).join("")}</div><p class="hint">Only check categories the founder stated. Leave all unchecked for Not reported.</p>`;
  return `<input id="newVal" type="number" step="1" value="${cur ?? ""}">`;
}
function editForm(f) {
  $("#editArea").innerHTML = `<div class="editbox">
    <label>New value ${editInput(f)}</label>
    <label>Reason <select id="reason">${state.meta.reason_codes.map((r) => `<option>${r}</option>`).join("")}</select></label>
    <label>Comment (optional) <input id="comment"></label>
    <div><button class="primary" id="saveEdit">Save edit</button></div></div>`;
  $("#saveEdit").onclick = async () => {
    const r = reviewer(); if (!r) return;
    const value = f.field === "founder_race_ethnicity" ? [...document.querySelectorAll(".checks input:checked")].map((i) => i.value) : $("#newVal").value;
    try { await api(`/api/fields/${f.id}/edit`, { method: "POST", body: JSON.stringify({ reviewer: r, value, reason_code: $("#reason").value, comment: $("#comment").value }) }); next(); }
    catch (e) { toast(e.message); }
  };
}
function askForm(f) {
  $("#editArea").innerHTML = `<div class="editbox"><label>Question for the founder <textarea id="q" rows="3">${esc(f.draft_question)}</textarea></label>
    <p class="hint">Prototype: the question is logged and the item waits. A production version would email the founder a short form.</p>
    <div><button class="primary" id="sendQ">Log question</button></div></div>`;
  $("#sendQ").onclick = async () => { const r = reviewer(); if (!r) return; await api(`/api/fields/${f.id}/ask`, { method: "POST", body: JSON.stringify({ reviewer: r, question: $("#q").value }) }); next(); };
}
async function next() { state.selected = null; toast("Saved to the audit log."); await refresh(); }

// ---------------------------------------------------------------- grid, report, audit
async function loadGrid() {
  const fields = await api(`/api/cycles/${enc()}/fields`);
  const cols = state.meta.fields.map((f) => f.id);
  const rows = {};
  fields.forEach((f) => { (rows[f.company_id] ??= { name: f.canonical_name, cells: {} }).cells[f.field] = f; });
  $("#grid").innerHTML = `<thead><tr><th>Company</th>${cols.map((c) => `<th>${esc(label(c).split(" (")[0])}</th>`).join("")}</tr></thead><tbody>` +
    Object.values(rows).map((r) => `<tr><td>${esc(r.name)}</td>${cols.map((c) => { const f = r.cells[c]; return f ? `<td class="cell" data-id="${f.id}"><span class="st ${f.status}">${fmt(c, shown(f))}</span></td>` : "<td></td>"; }).join("")}</tr>`).join("") + "</tbody>";
  document.querySelectorAll("#grid td.cell").forEach((td) => td.addEventListener("click", () => { showTab("review"); openField(+td.dataset.id); }));
}
async function loadReport() {
  const r = await api(`/api/cycles/${enc()}/report`);
  const c = state.cycles.find((x) => x.id === state.cycle);
  $("#reportStatus").className = "banner " + (r.open ? "warn" : "ok");
  $("#reportStatus").textContent = c.signed_off_at ? `Signed off by ${c.signed_off_by} at ${c.signed_off_at} UTC. Values are locked.`
    : r.open ? `${r.open} value(s) still need review or a founder's answer. The funder report is blocked until they are settled.` : "Every value is settled. The report can be exported and signed off.";
  $("#exportBtn").disabled = !!r.open; $("#signBtn").disabled = !!r.open || !!c.signed_off_at;
  if (!r.rows.length) { $("#report").innerHTML = ""; return; }
  const cols = Object.keys(r.rows[0]);
  $("#report").innerHTML = `<thead><tr>${cols.map((k) => `<th>${esc(k)}</th>`).join("")}</tr></thead><tbody>${r.rows.map((row) => `<tr>${cols.map((k) => `<td>${esc(row[k])}</td>`).join("")}</tr>`).join("")}</tbody>`;
}
async function loadAudit() {
  const rows = await api(`/api/cycles/${enc()}/audit`);
  $("#auditlog").innerHTML = `<thead><tr><th>Time (UTC)</th><th>Who</th><th>Action</th><th>Field</th><th>Before</th><th>After</th><th>Detail</th></tr></thead><tbody>` +
    rows.map((a) => `<tr><td>${esc(a.ts)}</td><td>${esc(a.actor)}</td><td>${esc(a.action)}</td><td>${esc(a.field_id)}</td><td>${esc(a.before)}</td><td>${esc(a.after)}</td><td>${esc(a.detail)}</td></tr>`).join("") + "</tbody>";
}
function download(draft) { location.href = `/api/cycles/${enc()}/export.csv${draft ? "?draft=true" : ""}`; }
async function signOff() {
  const r = reviewer(); if (!r) return;
  if (!confirm(`Sign off ${state.cycle} as ${r}? This locks every value for the cycle.`)) return;
  try { await api(`/api/cycles/${enc()}/signoff`, { method: "POST", body: JSON.stringify({ reviewer: r }) }); toast("Signed off."); await loadCycles(state.cycle); showTab("report"); }
  catch (e) { toast(e.message); }
}
async function upload(e) {
  e.preventDefault();
  const fd = new FormData(e.target);
  $("#uploadResult").textContent = "Running…";
  try {
    const r = await fetch("/api/upload", { method: "POST", body: fd });
    const j = await r.json();
    if (!r.ok) throw new Error(j.detail);
    $("#uploadResult").textContent = JSON.stringify(j, null, 2);
    await loadCycles(fd.get("cycle_id"));
  } catch (err) { $("#uploadResult").textContent = "Error: " + err.message; }
}
init().catch((e) => { document.body.insertAdjacentHTML("beforeend", `<p class="toast">${esc(e.message)}</p>`); });
