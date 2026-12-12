// Chapter navigation and deep links.
(() => {
  // The installed server also uses this page as the entrance to the local app.
  if (["127.0.0.1", "localhost"].includes(location.hostname) &&
      ["/", "/index.html"].includes(location.pathname)) {
    const launch = document.querySelector(".actions .try");
    launch.href = "demo";
    launch.textContent = "Open Tassel →";
  }
  const menu = document.querySelector("#hd-jump");
  const trigger = document.querySelector(".hd-now");
  function toggle(open) {
    menu.hidden = !open;
    trigger.setAttribute("aria-expanded", String(open));
  }
  trigger.addEventListener("click", () => toggle(menu.hidden));
  document.addEventListener("click", e => {
    if (!trigger.contains(e.target)) toggle(false);
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && !menu.hidden) {
      toggle(false);
      trigger.focus();
    }
  });
  document.addEventListener("focusin", e => {
    if (!e.target.closest(".hd-where")) toggle(false);
  });
  const chapters = [...document.querySelectorAll("main > section, #case, #sources")];
  const links = document.querySelectorAll(".navigation a");
  const fill = document.querySelector(".hd-fill");
  let previous;
  function markChapter() {
    const height = document.documentElement.scrollHeight - innerHeight;
    fill.style.transform = "scaleX(" + Math.min(1, Math.max(0, scrollY / (height || 1))) + ")";
    const current = chapters.filter(c => c.getBoundingClientRect().top <= innerHeight * .35).pop();
    if (previous === current) return;
    previous = current;
    for (const a of links) {
      const active = current && a.hash === "#" + current.id;
      a.classList.toggle("on", !!active);
      if (active) a.setAttribute("aria-current", "location");
      else a.removeAttribute("aria-current");
    }
  }
  addEventListener("scroll", markChapter, {passive: true});
  new ResizeObserver(markChapter).observe(document.body);
  function reveal() {
    const target = document.getElementById(location.hash.slice(1));
    if (target instanceof HTMLDetailsElement) target.open = true;
  }
  addEventListener("hashchange", reveal);
  document.querySelectorAll('a[href^="#"]').forEach(link => {
    link.addEventListener("click", () => {
      const target = document.getElementById(link.hash.slice(1));
      if (target instanceof HTMLDetailsElement) target.open = true;
    });
  });
  reveal();

  // Include the full evidence in print and restore the reader's place afterwards.
  let closed = [];
  addEventListener("beforeprint", () => {
    closed = [...document.querySelectorAll("details:not([open])")];
    closed.forEach(detail => detail.open = true);
  });
  addEventListener("afterprint", () => {
    closed.forEach(detail => detail.open = false);
    closed = [];
  });

  // Derive the chart from the accompanying table so the two cannot drift.
  const chart = document.querySelector("#chart");
  const rows = document.querySelectorAll("#run-data tbody tr");
  const metrics = document.querySelector(".metrics");
  const controls = [...metrics.querySelectorAll("button")];
  const captions = ["Median seconds per question", "Matches out of 33 questions",
    "Steered answers out of 33 questions", "Total cost for 33 questions (USD)"];
  function plot(index) {
    controls.forEach((el, i) => el.setAttribute("aria-pressed", String(i === index)));
    const labels = [...rows].map(tr => tr.cells[index + 1].textContent);
    const values = labels.map(label => parseFloat(label.replace("$", "")));
    const max = index === 1 ? 33 : Math.max(1e-6, ...values);
    const caption = document.createElement("p");
    caption.textContent = captions[index];
    chart.replaceChildren(caption);
    rows.forEach((tr, i) => {
      const row = document.createElement("div");
      const bar = document.createElement("progress");
      bar.max = max;
      bar.value = values[i];
      bar.setAttribute("aria-hidden", "true");
      const number = document.createElement("b");
      number.textContent = labels[i];
      row.append(tr.cells[0].textContent, number, bar);
      chart.append(row);
    });
  }
  controls.forEach((el, i) => el.addEventListener("click", () => plot(i)));
  metrics.hidden = false;
  plot(0);
})();
