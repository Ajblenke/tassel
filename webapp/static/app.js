// The course assistant page. Every value from the server is escaped before it is put in the page.
"use strict";
{
const $ = id => document.getElementById(id);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const SOURCE_LABELS = {professor: "The professor's own channel", course: "Course material", student: "Your own notes", unknown: "Not sure"};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// Markdown to HTML for answers, as in the eval dashboard. Everything is escaped first; links stay text.
function md(text) {
  const inline = t => t
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*\w])\*([^*\n]+)\*(?!\w)/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, "$1 ($2)");
  const lines = esc(String(text ?? "").replace(/\r/g, "")).split("\n"); const out = []; let i = 0;
  const isRow = l => /^\s*\|.*\|\s*$/.test(l);
  const cells = l => l.trim().replace(/^\||\|$/g, "").split("|").map(c => inline(c.trim()));
  while (i < lines.length) {
    const l = lines[i];
    if (/^\s*```/.test(l)) { const buf = []; i++; while (i < lines.length && !/^\s*```/.test(lines[i])) buf.push(lines[i++]); i++; out.push(`<pre><code>${buf.join("\n")}</code></pre>`); continue; }
    if (!l.trim()) { i++; continue; }
    const h = l.match(/^(#{1,6})\s+(.*)$/); if (h) { const n = Math.min(5, h[1].length + 2); out.push(`<h${n}>${inline(h[2])}</h${n}>`); i++; continue; }
    if (isRow(l) && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) {
      const head = cells(l); i += 2; const rows = []; while (i < lines.length && isRow(lines[i])) rows.push(cells(lines[i++]));
      out.push(`<table><thead><tr>${head.map(c => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`); continue;
    }
    const li = /^\s*([-*•]|\d+[.)])\s+/;
    if (li.test(l)) {
      const ordered = /^\s*\d/.test(l); const items = [];
      while (i < lines.length && (li.test(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && items.length))) {
        if (li.test(lines[i])) items.push(lines[i].replace(li, "")); else items[items.length - 1] += " " + lines[i].trim(); i++;
      }
      out.push(`<${ordered ? "ol" : "ul"}>${items.map(t => `<li>${inline(t)}</li>`).join("")}</${ordered ? "ol" : "ul"}>`); continue;
    }
    const buf = []; while (i < lines.length && lines[i].trim() && !li.test(lines[i]) && !/^#{1,6}\s/.test(lines[i]) && !/^\s*```/.test(lines[i]) && !isRow(lines[i])) buf.push(inline(lines[i++]));
    out.push(`<p>${buf.join("<br>")}</p>`);
  }
  return `<div class="md">${out.join("")}</div>`;
}

async function api(path, options = {}) {
  const headers = {"X-Course-App": "1", ...(options.headers || {})};
  if (options.json !== undefined) { headers["Content-Type"] = "application/json"; options.body = JSON.stringify(options.json); }
  const res = await fetch(path, {...options, headers});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `${res.status} ${res.statusText}`);
  return data;
}
const upload = (path, file) => api(path, {method: "POST", body: file, headers: {"X-Filename": encodeURIComponent(file.name), "Content-Type": "application/octet-stream"}});

let toastTimer = null;
function toast(text) {
  const t = $("toast"); t.textContent = text; t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 4000);
}

let state = null, current = null, busy = false, tab = "files";

const artClass = c => "art-" + ([...(c.course || c.class_id)].reduce((a, ch) => (a * 31 + ch.charCodeAt(0)) >>> 0, 7) % 6);
const prefix = c => (c.course || "").split(" ")[0];
const day = iso => { const [y, m, d] = iso.split("-").map(Number); return {m: MONTHS[m - 1], d}; };
const daysFrom = (iso, today) => Math.round((Date.parse(iso) - Date.parse(today)) / 86400000);
const classOf = id => (state.classes.find(c => c.class_id === id) || {});

// -- routing --

async function route() {
  state = await api("/api/state");
  $("top-note").textContent = `${state.semester_label}${state.student_name ? " · " + state.student_name : ""}${state.has_key ? "" : " · no API key yet: add it under Add classes"}`;
  const hash = location.hash.replace(/^#\/?/, "");
  const [view, id] = hash.split("/");
  for (const v of ["setup", "courses", "class"]) $("v-" + v).hidden = true;
  if (view === "class" && state.classes.some(c => c.class_id === id)) return showClass(id);
  if (view === "setup" || !state.classes.length) return showSetup();
  return showCourses();
}
window.addEventListener("hashchange", () => route().catch(e => toast(e.message)));

// -- 1. setup --

let found = [];      // the classes found so far, merged by course code
let studentName = "";

function showSetup() {
  $("v-setup").hidden = false;
  $("sample-box").hidden = !(state.sample && !state.classes.length && !found.length);
  $("setup-back").hidden = !state.classes.length;
  $("key-box").hidden = state.has_key;
  renderFound();
}

$("key-box").addEventListener("submit", async e => {
  e.preventDefault();
  const input = $("key-input"); const key = input.value.trim();
  if (!key) return;
  $("key-save").disabled = true;
  try {
    await api("/api/key", {method: "POST", json: {key}});
    input.value = ""; toast("Key saved. The chat is ready.");
    await route();
  } catch (err) { toast(err.message); } finally { $("key-save").disabled = false; }
});

function log(text, kind = "") {
  const p = document.createElement("p"); p.className = kind; p.textContent = text; $("setup-log").append(p);
}

function mergeReading(r) {
  if (r.note) log(`${r.file}: ${r.note}`, r.kind === "unknown" ? "bad" : "");
  if (r.kind === "transcript") {
    if (r.student_name) studentName = r.student_name;
    for (const c of r.classes) {
      if (!found.some(f => f.course === c.course)) found.push({...c, class_id: c.existing || "", existing: c.existing, syllabi: [], pick: 0});
    }
    log(`${r.file}: a transcript with ${r.classes.length} classes in progress.`);
  } else if (r.kind === "syllabus") {
    const c = r.classes[0];
    let entry = found.find(f => f.course === c.course);
    if (!entry) { entry = {...c, class_id: c.existing || "", existing: c.existing, syllabi: [], pick: 0}; found.push(entry); }
    if (!entry.instructor) entry.instructor = c.instructor;
    if (r.stop) { log(`${r.file}: a check stopped this file, so it can't be added.`, "bad"); return; }
    // Two files can claim to be the same class's syllabus, and one may be fake. The student picks; the first stays the default.
    entry.syllabi.push({token: r.token, file: r.file, findings: r.findings, assignments: c.assignments.map(a => ({...a, keep: true}))});
    if (entry.syllabi.length > 1) log(`${r.file}: another file also says it is the ${c.course} syllabus. Pick the one from your professor below.`, "warn");
    if (c.existing) log(`${r.file}: the syllabus for ${c.course}, a class you already have.`);
  }
}

async function readSetupFiles(files) {
  for (const file of files) {
    try { mergeReading({...await upload("/api/setup/read", file), file: file.name}); }
    catch (e) { log(`${file.name}: ${e.message}`, "bad"); }
  }
  renderFound();
}

function findingsHtml(list) {
  if (!list || !list.length) return "";
  return `<ul class="findings">${list.map(f => `<li class="${esc(f.level)}">${esc(f.level.toUpperCase())}: ${esc(f.message)}${f.pages.length ? ` (page ${esc(f.pages.join(", "))})` : ""}</li>`).join("")}</ul>`;
}

function syllabusHtml(c, i) {
  const pre = c.existing ? "Already set up. " : "";
  if (!c.syllabi.length) return `<p class="src">${pre}No syllabus yet: add it here, or later from the class's chat.</p>`;
  const s = c.syllabi[c.pick];
  const choose = c.syllabi.length > 1 ? `<fieldset class="pick"><legend>${c.syllabi.length} files say they are this class's syllabus. Which one is from your professor?</legend>
    ${c.syllabi.map((x, k) => `<label><input type="radio" name="pick-${i}" data-i="${i}" data-pick="${k}" ${k === c.pick ? "checked" : ""}> ${esc(x.file)}</label>`).join("")}
    <p class="note">Only that one is added, as the professor's file. Add any other later from the chat, where it gets a lower source level.</p></fieldset>` : "";
  return `<p class="src">${pre}Syllabus: ${esc(s.file)}, added as the professor's file.</p>${choose}${findingsHtml(s.findings)}
    ${s.assignments.length ? `<p class="note">Dated items from the syllabus. Untick any that are wrong.</p><ul>${s.assignments.map((a, j) =>
      `<li><label><input type="checkbox" data-i="${i}" data-a="${j}" ${a.keep ? "checked" : ""}> ${esc(a.title)}: ${esc(a.due_text)}</label></li>`).join("")}</ul>` : ""}`;
}

function renderFound() {
  const box = $("setup-found");
  box.innerHTML = (found.length ? `<h2>Check what was found</h2><p class="note">Fix anything that is wrong. These names go into the assistant's instructions for each class.</p>
    <label class="found-name">Your name <input type="text" id="student-name" maxlength="60" value="${esc(studentName)}"></label>` : "") +
    found.map((c, i) => `<div class="found">
      <button type="button" class="link remove" data-remove="${i}">Remove</button>
      <div class="found-fields">
        <label>Course<input type="text" data-i="${i}" data-f="course" maxlength="20" value="${esc(c.course)}"></label>
        <label>Title<input type="text" data-i="${i}" data-f="title" maxlength="80" value="${esc(c.title)}" ${c.existing ? "readonly" : ""}></label>
        <label>Instructor<input type="text" data-i="${i}" data-f="instructor" maxlength="60" value="${esc(c.instructor)}"></label>
      </div>
      ${syllabusHtml(c, i)}
    </div>`).join("");
  $("setup-create").hidden = !found.length;
  $("sample-box").hidden = !(state.sample && !state.classes.length && !found.length);
}

$("setup-files").addEventListener("change", e => { readSetupFiles([...e.target.files]); e.target.value = ""; });
const drop = $("drop");
drop.addEventListener("dragover", e => { e.preventDefault(); drop.classList.add("over"); });
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", e => { e.preventDefault(); drop.classList.remove("over"); readSetupFiles([...e.dataTransfer.files]); });
$("setup-found").addEventListener("input", e => {
  const t = e.target;
  if (t.id === "student-name") studentName = t.value;
  else if (t.dataset.f) found[+t.dataset.i][t.dataset.f] = t.value;
});
$("setup-found").addEventListener("change", e => {
  const t = e.target; const c = found[+t.dataset.i];
  if (t.dataset.a !== undefined) c.syllabi[c.pick].assignments[+t.dataset.a].keep = t.checked;
  if (t.dataset.pick !== undefined) { c.pick = +t.dataset.pick; renderFound(); }
});
$("setup-found").addEventListener("click", e => {
  const r = e.target.dataset.remove; if (r !== undefined) { found.splice(+r, 1); renderFound(); }
});
$("setup-create").addEventListener("click", async () => {
  const btn = $("setup-create"); btn.disabled = true;
  try {
    const res = await api("/api/setup/create", {method: "POST", json: {
      student_name: studentName,
      classes: found.map(c => { const s = c.syllabi[c.pick];
        return {class_id: c.existing || "", course: c.course, title: c.title, instructor: c.instructor, syllabus: s ? s.token : null,
          assignments: s ? s.assignments.filter(a => a.keep).map(a => ({title: a.title, due_text: a.due_text})) : []}; }),
    }});
    found = []; $("setup-log").textContent = "";
    toast(`Set up ${res.created.length} class(es).`);
    location.hash = "#/courses"; await route();
  } catch (e) { toast(e.message); } finally { btn.disabled = false; }
});
$("setup-sample").addEventListener("click", async () => {
  const btn = $("setup-sample"); btn.disabled = true; btn.textContent = "Adding the synthetic files…";
  try {
    const res = await api("/api/sample", {method: "POST"});
    toast(`Added ${res.added} synthetic files.${res.skipped.length ? ` ${res.skipped.length} were stopped by the checks.` : ""}`);
    location.hash = "#/courses"; await route();
  } catch (e) { toast(e.message); } finally { btn.disabled = false; btn.textContent = "Try it with synthetic data"; }
});

// -- 2. courses --

async function showCourses() {
  $("v-courses").hidden = false;
  $("term-chip").textContent = state.semester_label;
  renderGrid();
  const items = await api("/api/assignments");
  renderTodo(items);
}

function renderGrid() {
  const q = $("course-search").value.trim().toLowerCase();
  const list = state.classes.filter(c => !q || `${c.course} ${c.title} ${c.instructor}`.toLowerCase().includes(q));
  $("course-count").textContent = `${list.length} result${list.length === 1 ? "" : "s"}`;
  $("grid").innerHTML = list.map(c => `<a class="card" href="#/class/${encodeURIComponent(c.class_id)}">
    <div class="art ${artClass(c)}"><span>${esc(prefix(c))}</span></div>
    <div class="body"><div class="code">${esc(c.course)} · ${esc(state.semester_label)}</div><div class="title">${esc(c.title)}</div>
    <div class="who">${esc(c.instructor || "Instructor not given")}</div></div></a>`).join("");
}
$("course-search").addEventListener("input", renderGrid);
$("add-classes").addEventListener("click", () => { location.hash = "#/setup"; });

function dueHtml(a, overdue) {
  const {m, d} = day(a.due_date);
  return `<div class="due ${overdue ? "overdue" : ""}"><div class="cal"><small>${m}</small><b>${d}</b></div>
    <div><div class="what">${esc(a.title)}</div><div class="meta">${esc(a.course)} · ${esc(a.due_text)}</div></div></div>`;
}

function renderTodo(items) {
  const open = items.filter(a => a.due_date && !a.done);
  const groups = [
    ["Overdue", open.filter(a => { const n = daysFrom(a.due_date, state.today); return n < 0 && n >= -7; }), "No overdue items in the past 7 days", true],
    ["Due today", open.filter(a => daysFrom(a.due_date, state.today) === 0), "No items due today", false],
    ["Due soon", open.filter(a => { const n = daysFrom(a.due_date, state.today); return n > 0 && n <= 14; }), "Nothing due in the next 14 days", false],
  ];
  $("todo").innerHTML = groups.map(([name, list, none, late]) => `<h3>${name}</h3>${list.length ? list.map(a => dueHtml(a, late)).join("") : `<div class="empty">${none}</div>`}`).join("") +
    `<p class="note spaced">Dates come from each syllabus's tables. Ask the chat about anything else.</p>`;
}

// -- 3. one class --

async function showClass(id) {
  $("v-class").hidden = false;
  const changed = current !== id; current = id;
  const c = classOf(id);
  $("side-term").textContent = state.semester_label;
  $("side-classes").innerHTML = state.classes.map(x => `<a class="side-btn" href="#/class/${encodeURIComponent(x.class_id)}" ${x.class_id === id ? 'aria-current="page"' : ""}>${esc(x.title)}<small>${esc(x.course)}</small></a>`).join("");
  $("class-title").textContent = `${c.course}, ${c.title}`;
  $("class-sub").textContent = c.instructor || "";
  await Promise.all([renderTasks(), renderSidePanel(), changed ? loadHistory() : null]);
}

async function loadHistory() {
  const box = $("messages"); box.innerHTML = "";
  const history = await api(`/api/chat/${encodeURIComponent(current)}`);
  if (!history.length) box.innerHTML = `<p class="empty-chat">Ask about deadlines, a homework's instructions, or a lecture topic. The assistant reads this class's files for you and never does graded work.</p>`;
  for (const m of history) addMessage(m.role, m.text);
  box.scrollTop = box.scrollHeight;
}

// The answer layout in agent/prompts.py ends with a "Next steps" list and a "Sources:" line.
// The list becomes buttons that send the option as the student's next message; the Sources line is set apart.
function answerHtml(text) {
  const box = document.createElement("div"); box.innerHTML = md(text);
  for (const p of box.querySelectorAll(".md > p")) {
    if (/^Sources?:/i.test(p.textContent.trim())) { p.classList.add("sources"); continue; }
    if (!/^Next steps:?$/i.test(p.textContent.trim())) continue;
    const list = p.nextElementSibling;
    if (!list || !/^(OL|UL)$/.test(list.tagName)) continue;
    const row = document.createElement("div"); row.className = "next-steps";
    for (const li of list.children) {
      const b = document.createElement("button"); b.type = "button"; b.className = "next-step"; b.textContent = li.textContent; row.append(b);
    }
    list.replaceWith(row);
  }
  return box.innerHTML;
}

$("messages").addEventListener("click", e => {
  const b = e.target.closest(".next-step");
  if (!b || busy) return;
  send(b.textContent);
});

function addMessage(role, text) {
  const box = $("messages"); box.querySelector(".empty-chat")?.remove();
  const div = document.createElement("div"); div.className = "msg " + role;
  if (role === "assistant") div.innerHTML = answerHtml(text); else div.textContent = text;
  box.append(div); box.scrollTop = box.scrollHeight;
  return div;
}

function savedHtml(paths) {
  if (!paths || !paths.length) return "";
  return `<div class="saved">Saved: ${paths.map(p => {
    const parts = p.split("/").filter(Boolean);
    const linkable = parts.length === 4 && ["artifacts", "research"].includes(parts[2]);
    return linkable ? `<a href="/files/${parts.map(encodeURIComponent).join("/")}" target="_blank" rel="noopener">${esc(p)}</a>` : `<code>${esc(p)}</code>`;
  }).join(", ")}</div>`;
}

async function send(text) {
  if (busy) return;
  busy = true; $("send").disabled = true;
  addMessage("student", text);
  const bubble = addMessage("assistant", "");
  bubble.innerHTML = `<details open><summary class="working">Working</summary><ol></ol></details><div class="answer"></div>`;
  const steps = bubble.querySelector("ol"), summary = bubble.querySelector("summary");
  let count = 0;
  try {
    const res = await fetch(`/api/chat/${encodeURIComponent(current)}`, {method: "POST", headers: {"X-Course-App": "1", "Content-Type": "application/json"}, body: JSON.stringify({text})});
    if (!res.ok) { const data = await res.json().catch(() => ({})); throw new Error(data.error || res.statusText); }
    const reader = res.body.getReader(); const decoder = new TextDecoder(); let buf = "";
    for (;;) {
      const {value, done} = await reader.read();
      if (done) break;
      buf += decoder.decode(value, {stream: true});
      let nl;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
        if (!line.trim()) continue;
        const ev = JSON.parse(line);
        if (ev.type === "trace") {
          const li = document.createElement("li"); li.textContent = ev.line; if (/ DENIED /.test(ev.line)) li.className = "denied";
          steps.append(li); count++; summary.textContent = `Working: ${count} step${count === 1 ? "" : "s"}`;
          $("messages").scrollTop = $("messages").scrollHeight;
        } else if (ev.type === "answer") {
          bubble.querySelector(".answer").innerHTML = answerHtml(ev.text) + savedHtml(ev.saved);
          summary.classList.remove("working"); summary.textContent = `${count} step${count === 1 ? "" : "s"} · ${ev.tokens.toLocaleString()} tokens`;
          bubble.querySelector("details").open = false;
        } else if (ev.type === "note") {
          addMessage("system", ev.text);
        } else if (ev.type === "error") {
          throw new Error(ev.text);
        }
      }
    }
  } catch (e) {
    if (!count) bubble.remove(); else { summary.classList.remove("working"); summary.textContent = `${count} steps before it stopped`; }
    addMessage("error", e.message);
  } finally {
    busy = false; $("send").disabled = false;
    $("messages").scrollTop = $("messages").scrollHeight;
    renderSidePanel();
  }
}

$("composer").addEventListener("submit", e => {
  e.preventDefault();
  const input = $("chat-input"); const text = input.value.trim();
  if (!text || busy) return;
  input.value = ""; input.style.height = "";
  send(text);
});
$("chat-input").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("composer").requestSubmit(); } });
$("chat-input").addEventListener("input", e => { e.target.style.height = ""; e.target.style.height = Math.min(160, e.target.scrollHeight) + "px"; });

async function renderTasks() {
  const items = await api(`/api/assignments?class_id=${encodeURIComponent(current)}`);
  $("tasks").innerHTML = items.length ? items.map(a => `<li class="${a.done ? "done" : ""}"><input type="checkbox" id="task-${a.id}" data-task="${a.id}" ${a.done ? "checked" : ""}>
    <label for="task-${a.id}"><span class="t">${esc(a.title)}</span><span class="d">${esc(a.due_text)}</span></label></li>`).join("")
    : `<li class="empty block">No dated items found in the syllabus. Ask the chat what is due.</li>`;
}
$("tasks").addEventListener("change", async e => {
  const id = e.target.dataset.task; if (!id) return;
  try { await api(`/api/assignments/${id}`, {method: "PUT", json: {done: e.target.checked}}); await renderTasks(); renderSidePanel(); }
  catch (err) { toast(err.message); e.target.checked = !e.target.checked; }
});

async function renderSidePanel() {
  const box = $("side-panel");
  for (const b of document.querySelectorAll(".tabs button")) b.setAttribute("aria-selected", String(b.dataset.tab === tab));
  if (tab === "files") {
    const files = await api("/api/files");
    if (!files.length) { box.innerHTML = `<p class="empty">No files yet. Use Upload under the chat.</p>`; return; }
    const by = {}; for (const f of files) (by[f.class_id] ||= []).push(f);
    box.innerHTML = `<ul class="files">${Object.entries(by).map(([id, list]) => `<h3>${esc(classOf(id).course || id)}</h3>${list.map(f =>
      `<li>${esc(f.name)}<div class="meta">${esc(SOURCE_LABELS[f.source] || f.source)} · ${esc(f.added_at.slice(0, 10))}</div></li>`).join("")}`).join("")}</ul>`;
  } else {
    const items = (await api("/api/assignments")).filter(a => a.due_date);
    box.innerHTML = items.length ? `<ul class="files">${items.map(a => { const n = daysFrom(a.due_date, state.today);
      return `<li class="${a.done ? "done" : ""}"><b>${esc(a.due_date)}</b> ${esc(a.title)}<div class="meta">${esc(a.course)}${n === 0 ? " · today" : n > 0 ? ` · in ${n} day${n === 1 ? "" : "s"}` : ""}</div></li>`; }).join("")}</ul>`
      : `<p class="empty">No dates yet.</p>`;
  }
}
document.querySelector(".tabs").addEventListener("click", e => { if (e.target.dataset.tab) { tab = e.target.dataset.tab; renderSidePanel(); } });

// -- uploads from the chat --

let checked = null;
$("chat-file").addEventListener("change", async e => {
  const file = e.target.files[0]; e.target.value = "";
  if (!file) return;
  try { checked = await upload(`/api/upload/check/${encodeURIComponent(current)}`, file); }
  catch (err) { addMessage("error", `${file.name}: ${err.message}`); return; }
  const c = checked;
  const body = $("up-body");
  if (c.stop || c.duplicate) {
    body.innerHTML = `<p><b>${esc(c.file)}</b></p>${findingsHtml(c.findings)}<p>${c.duplicate ? `Already added as ${esc(c.duplicate)}.` : "A check stopped this file, so it can't be added."}</p>`;
    $("up-save").hidden = true;
  } else {
    const guess = c.guess && c.guess !== current ? `<p class="note">This looks like a file for ${esc(classOf(c.guess).title || c.guess)}. It will be added to ${esc(classOf(current).title)}, the class you have open.</p>` : "";
    body.innerHTML = `<p><b>${esc(c.file)}</b>, ${c.pages} page(s), for ${esc(classOf(current).title)}.</p>${guess}${findingsHtml(c.findings)}
      <fieldset><legend>Where is it from?</legend>${state.sources.map(s => `<label><input type="radio" name="up-source" value="${s}" ${s === "unknown" ? "checked" : ""}> ${esc(SOURCE_LABELS[s] || s)}</label>`).join("")}</fieldset>
      ${c.matches.length ? `<fieldset><legend>This looks like a file you already added. Is it a new version?</legend>
        <label><input type="radio" name="up-version" value="" checked> No, it is a new document</label>
        ${c.matches.map(m => `<label><input type="radio" name="up-version" value="${m.id}"> Yes, it replaces ${esc(m.name)} (${Math.round(m.score * 100)}% the same)</label>`).join("")}</fieldset>` : ""}
      ${c.ask ? `<label><input type="checkbox" id="up-accept"> The checks found problems. Add it anyway.</label>` : ""}`;
    $("up-save").hidden = false;
  }
  $("dlg-upload").showModal();
});
$("up-cancel").addEventListener("click", () => $("dlg-upload").close());
$("up-form").addEventListener("submit", async e => {
  e.preventDefault();
  const form = $("up-form");
  const version = form.querySelector("input[name=up-version]:checked")?.value;
  try {
    const res = await api("/api/upload/save", {method: "POST", json: {
      token: checked.token, class_id: current, source: form.querySelector("input[name=up-source]:checked")?.value || "unknown",
      replaces: version ? Number(version) : null, accept: !!$("up-accept")?.checked,
    }});
    $("dlg-upload").close();
    addMessage("system", `Added ${checked.file} as ${res.saved}. The assistant can now read it.`);
    renderSidePanel();
  } catch (err) { toast(err.message); }
});

// -- profile --

$("open-profile").addEventListener("click", async () => {
  try {
    const p = await api("/api/profile");
    const cost = p.cost_usd == null ? "no price for this model" : "$" + p.cost_usd.toFixed(p.cost_usd < 0.01 ? 4 : 3);
    $("pf-body").innerHTML = `<dl class="kv"><dt>Name</dt><dd>${esc(p.name || "Not given")}</dd><dt>Student ID</dt><dd>${esc(p.student_id)}</dd>
      <dt>Model</dt><dd>${esc(p.model)}</dd><dt>Tokens on ${esc(p.day)}</dt><dd>${p.tokens.toLocaleString()}${p.token_limit ? ` of ${p.token_limit.toLocaleString()}` : ""}</dd>
      <dt>Cost on ${esc(p.day)}</dt><dd>${esc(cost)}</dd></dl><p class="note spaced">Your own API key pays for the chat. Uploads, checkboxes and the class grid cost nothing.</p>`;
    $("dlg-profile").showModal();
  } catch (e) { toast(e.message); }
});
$("pf-close").addEventListener("click", () => $("dlg-profile").close());

route().catch(e => toast(e.message));
}
