"use strict";
const LIVE = "http://127.0.0.1:8325/";
const gallery = document.getElementById("gallery");
const message = document.getElementById("message");
const filter = document.getElementById("filter");
const nav = document.getElementById("sections");
const zoom = document.getElementById("zoom");
let comments = {};
const timers = new Map();

const slug = text => text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

async function load() {
  const [itemsResponse, commentsResponse] = await Promise.all([
    fetch("items.json", {cache: "no-store"}), fetch("comments", {cache: "no-store"}),
  ]);
  if (!itemsResponse.ok || !commentsResponse.ok) throw new Error("Could not load items or comments");
  const items = await itemsResponse.json();
  comments = await commentsResponse.json();
  render(items);
  message.textContent = `${items.length} graphics`;
}

function render(items) {
  gallery.replaceChildren();
  nav.replaceChildren();
  const template = document.getElementById("review-item");
  let section = null;
  for (const item of items) {
    if (!section || section.dataset.name !== item.section) {
      section = document.createElement("section");
      section.dataset.name = item.section;
      section.id = "s-" + slug(item.section);
      const heading = document.createElement("h2");
      heading.textContent = item.section;
      section.append(heading);
      gallery.append(section);
      const link = document.createElement("a");
      link.href = "#" + section.id;
      link.textContent = item.section;
      nav.append(link);
    }
    const card = template.content.firstElementChild.cloneNode(true);
    card.dataset.id = item.id;
    card.querySelector("h3").textContent = item.label;
    card.querySelector(".live").href = LIVE + item.anchor;
    const images = card.querySelectorAll(".shots img");
    const buttons = card.querySelectorAll(".shots button");
    [["desktop", "desktop 1280 px"], ["mobile", "mobile 390 px"]].forEach(([size, name], index) => {
      images[index].src = item[size];
      images[index].alt = `${item.label}, ${name}`;
      buttons[index].addEventListener("click", () => openZoom(item[size], `${item.label} · ${name}`));
    });
    const textarea = card.querySelector("textarea");
    const status = card.querySelector(".feedback select");
    const saved = comments[item.id] || {comment: "", status: "unsure"};
    textarea.value = saved.comment;
    status.value = saved.status;
    card.dataset.status = saved.status;
    const schedule = delay => {
      card.dataset.status = status.value;
      setState(card, "Saving…");
      clearTimeout(timers.get(item.id));
      timers.set(item.id, setTimeout(() => save(card, item.id), delay));
    };
    textarea.addEventListener("input", () => schedule(600));
    status.addEventListener("change", () => schedule(0));
    card.querySelector(".retry").addEventListener("click", () => schedule(0));
    section.append(card);
  }
  applyFilter();
}

function setState(card, text, failed = false) {
  const state = card.querySelector(".save-state");
  state.textContent = text;
  state.classList.toggle("error", failed);
  card.querySelector(".retry").hidden = !failed;
}

async function save(card, id) {
  const entry = {comment: card.querySelector("textarea").value, status: card.querySelector(".feedback select").value};
  try {
    const response = await fetch("comments", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({[id]: entry}),
    });
    if (!response.ok) throw new Error((await response.json()).error);
    comments[id] = entry;
    setState(card, "Saved");
  } catch (error) {
    setState(card, "Not saved: " + error.message, true);
  }
  applyFilter();
}

function applyFilter() {
  const mode = filter.value;
  let shown = 0;
  for (const section of gallery.querySelectorAll("section")) {
    let visible = 0;
    for (const card of section.querySelectorAll(".card")) {
      const comment = card.querySelector("textarea").value.trim();
      const status = card.querySelector(".feedback select").value;
      const show = mode === "all" || (mode === "comment" && comment) || (mode === "change" && status === "change");
      card.hidden = !show;
      if (show) visible++;
    }
    section.hidden = visible === 0;
    shown += visible;
  }
  if (mode !== "all") message.textContent = `${shown} shown`;
}

function openZoom(src, title) {
  zoom.querySelector("img").src = src;
  zoom.querySelector("img").alt = title;
  document.getElementById("zoom-title").textContent = title;
  zoom.showModal();
}
zoom.addEventListener("click", event => { if (event.target === zoom) zoom.close(); });
filter.addEventListener("change", applyFilter);

document.getElementById("recapture").addEventListener("click", async event => {
  const button = event.currentTarget;
  button.disabled = true;
  message.textContent = "Recapturing from the live page (about a minute)…";
  try {
    const response = await fetch("recapture", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"});
    if (!response.ok) throw new Error((await response.json()).error);
    await load();
    message.textContent += " · recaptured";
  } catch (error) {
    message.textContent = "Recapture failed: " + error.message;
  } finally {
    button.disabled = false;
  }
});

load().catch(error => { message.textContent = error.message; });
