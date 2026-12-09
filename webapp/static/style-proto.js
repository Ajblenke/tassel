// Style prototype (branch style-proto): a switcher for font, palette and background on the write-up.
// Throwaway. Loaded in <head> without defer, so the chosen options are set before the first paint.
// Order of precedence: query string (?font=b&pal=a&bg=a), then localStorage, then the current style ("0").
(function () {
  "use strict";
  var OPTIONS = {
    font: [["0", "Current: Iowan/Palatino + system"], ["a", "Source Serif 4 + Source Sans 3"],
           ["b", "EB Garamond + Inter"], ["c", "IBM Plex Serif + Plex Sans"]],
    pal: [["0", "Current: chalk green"], ["a", "Ink blue + parchment"], ["b", "Oxford maroon + stone"]],
    bg: [["0", "Current: plain"], ["a", "Chalk dust (drifts)"], ["b", "Graph paper (scroll)"]]
  };
  var LABELS = { font: "Font", pal: "Palette", bg: "Back" };
  var KEY = "tassel-style-proto";
  var root = document.documentElement;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)");

  function valid(name, v) {
    return OPTIONS[name].some(function (o) { return o[0] === v; });
  }
  function load() {
    var state = { font: "0", pal: "0", bg: "0" }, saved = {};
    try { saved = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) { saved = {}; }
    var q = new URLSearchParams(location.search);
    Object.keys(state).forEach(function (k) {
      var v = q.has(k) ? q.get(k) : saved[k];
      if (v != null && valid(k, String(v))) state[k] = String(v);
    });
    return state;
  }
  function save(state) {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* private window: not kept */ }
  }

  var state = load();
  function applyAttrs() {
    root.dataset.font = state.font;
    root.dataset.pal = state.pal;
    root.dataset.bg = state.bg;
  }
  applyAttrs();

  // ---- backgrounds ----
  var layer = null, tiles = [], onScroll = null, drift = null;

  // One 512px tile of faint specks, drawn once per palette and reused as a background image.
  function dustTile(seed) {
    var c = document.createElement("canvas");
    c.width = c.height = 512;
    var g = c.getContext("2d");
    var rgb = getComputedStyle(root).getPropertyValue("--sp-dust").trim() || "35,41,36";
    var s = seed;
    function rnd() { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; }
    for (var i = 0; i < 170; i++) {
      var r = 0.4 + rnd() * 1.3;
      g.fillStyle = "rgba(" + rgb + "," + (0.03 + rnd() * 0.04).toFixed(3) + ")";
      g.beginPath();
      g.ellipse(rnd() * 512, rnd() * 512, r * (1 + rnd()), r, rnd() * Math.PI, 0, Math.PI * 2);
      g.fill();
    }
    return "url(" + c.toDataURL("image/png") + ")";
  }

  function stopScroll() {
    if (onScroll) { window.removeEventListener("scroll", onScroll); onScroll = null; }
    if (drift) { clearInterval(drift); drift = null; }
  }
  function applyBg() {
    if (!layer) return;
    stopScroll();
    layer.className = "";
    tiles.forEach(function (t) { t.style.backgroundImage = ""; t.style.transform = ""; });
    if (state.bg === "0") { layer.hidden = true; return; }
    layer.hidden = false;
    if (state.bg === "a") {
      layer.className = "dust";
      tiles[0].style.backgroundImage = dustTile(7);
      tiles[1].style.backgroundImage = dustTile(4242);
      if (reduce && reduce.matches) return;
      // 1px every second: one frame a second, and none while the tab is hidden.
      var n = 0;
      drift = setInterval(function () {
        if (document.hidden) return;
        n = (n + 1) % 1024;
        var a = n % 512, b = Math.floor(n / 2) % 512;
        tiles[0].style.transform = "translate3d(" + a + "px," + a + "px,0)";
        tiles[1].style.transform = "translate3d(" + b + "px,0,0)";
      }, 1000);
    } else if (state.bg === "b") {
      layer.className = "grid";
      if (reduce && reduce.matches) return;
      var ticking = false;
      onScroll = function () {
        if (ticking) return;
        ticking = true;
        requestAnimationFrame(function () {
          ticking = false;
          tiles[0].style.transform = "translate3d(0," + (-((window.scrollY * 0.25) % 100)).toFixed(1) + "px,0)";
        });
      };
      window.addEventListener("scroll", onScroll, { passive: true });
      onScroll();
    }
  }

  // ---- panel ----
  function build() {
    layer = document.createElement("div");
    layer.id = "sp-layer";
    layer.setAttribute("aria-hidden", "true");
    tiles = [document.createElement("i"), document.createElement("i")];
    tiles.forEach(function (t) { layer.appendChild(t); });
    document.body.insertBefore(layer, document.body.firstChild);

    var panel = document.createElement("div");
    panel.className = "sp-panel";
    panel.setAttribute("role", "region");
    panel.setAttribute("aria-label", "Style prototype switcher");
    var head = document.createElement("header");
    var title = document.createElement("span");
    title.textContent = "Style options";
    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.textContent = "–";
    toggle.setAttribute("aria-label", "Hide or show the style options");
    toggle.addEventListener("click", function () { panel.classList.toggle("min"); toggle.textContent = panel.classList.contains("min") ? "+" : "–"; });
    head.appendChild(title);
    head.appendChild(toggle);
    panel.appendChild(head);

    var selects = {};
    Object.keys(OPTIONS).forEach(function (k) {
      var label = document.createElement("label");
      var span = document.createElement("span");
      span.textContent = LABELS[k];
      var sel = document.createElement("select");
      sel.name = k;
      sel.id = "sp-" + k;
      OPTIONS[k].forEach(function (o) {
        var opt = document.createElement("option");
        opt.value = o[0];
        opt.textContent = o[0] + ": " + o[1];
        sel.appendChild(opt);
      });
      sel.value = state[k];
      sel.addEventListener("change", function () { set(k, sel.value); });
      selects[k] = sel;
      label.appendChild(span);
      label.appendChild(sel);
      panel.appendChild(label);
    });
    var reset = document.createElement("button");
    reset.type = "button";
    reset.className = "sp-reset";
    reset.textContent = "Reset to current";
    reset.addEventListener("click", function () {
      ["font", "pal", "bg"].forEach(function (k) { selects[k].value = "0"; set(k, "0"); });
    });
    panel.appendChild(reset);
    document.body.appendChild(panel);
    applyBg();
    if (reduce && reduce.addEventListener) reduce.addEventListener("change", applyBg);
  }

  function set(k, v) {
    state[k] = v;
    applyAttrs();
    save(state);
    // Keep the URL shareable: it always shows the current choice.
    var q = new URLSearchParams(location.search);
    ["font", "pal", "bg"].forEach(function (n) { q.set(n, state[n]); });
    history.replaceState(null, "", location.pathname + "?" + q.toString() + location.hash);
    if (k === "bg" || (k === "pal" && state.bg === "a")) applyBg();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", build);
  else build();
})();
