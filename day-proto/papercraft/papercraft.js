// Papercraft day: build the survey chart, then pop each scene up when it scrolls into view.
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  var DATA = [
    { key: "use", value: 57, label: "Use AI for coursework at least once a week", source: "Gallup and Lumina Foundation, 2026" },
    { key: "daily", value: 20, label: "Use it every day (1 in 5)", source: "Gallup and Lumina Foundation, 2026" },
    { key: "worry", value: 70, label: "Think more AI for schoolwork will harm critical thinking", source: "RAND, 2026-03" },
    { key: "policy", value: 52, label: "Say some of their classes have no clear AI policy", source: "Gallup and Lumina Foundation, 2026" }
  ];
  var TICKS = [0, 25, 50, 75, 100];

  var chart = document.getElementById("chart");
  var table = document.getElementById("chart-table");
  var tip = document.getElementById("tip");

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  DATA.forEach(function (d) {
    var row = el("div", "row");
    row.tabIndex = 0;
    row.setAttribute("aria-label", d.label + ": " + d.value + "%. " + d.source);
    row.appendChild(el("p", "row-label", d.label));
    var track = el("div", "track");
    TICKS.forEach(function (t) {
      var g = el("span", "grid" + (t === 0 ? " zero" : ""));
      g.style.left = t + "%";
      track.appendChild(g);
    });
    var bar = el("span", "bar");
    bar.style.width = d.value + "%";
    track.appendChild(bar);
    var val = el("span", "val", d.value + "%");
    val.style.left = d.value + "%";
    track.appendChild(val);
    row.appendChild(track);
    chart.appendChild(row);

    var tr = el("tr");
    tr.appendChild(el("td", null, d.label));
    tr.appendChild(el("td", null, d.value + "%"));
    tr.appendChild(el("td", null, d.source));
    table.appendChild(tr);

    function show(x, y) {
      tip.innerHTML = "";
      tip.appendChild(el("b", null, d.value + "%"));
      tip.appendChild(document.createTextNode(" of students"));
      tip.appendChild(el("div", null, d.label));
      tip.appendChild(el("div", null, "Source: " + d.source));
      tip.hidden = false;
      var w = tip.offsetWidth, h = tip.offsetHeight;
      var left = Math.min(Math.max(8, x + 14), window.innerWidth - w - 8);
      var top = y - h - 12 < 8 ? y + 16 : y - h - 12;
      tip.style.left = left + "px";
      tip.style.top = top + "px";
    }
    row.addEventListener("pointermove", function (e) { show(e.clientX, e.clientY); });
    row.addEventListener("pointerleave", function () { tip.hidden = true; });
    row.addEventListener("focus", function () {
      var r = bar.getBoundingClientRect();
      show(r.right, r.top);
    });
    row.addEventListener("blur", function () { tip.hidden = true; });
  });

  var axis = el("div", "axis");
  axis.setAttribute("aria-hidden", "true");
  TICKS.forEach(function (t) {
    var s = el("span", null, t + "%");
    s.style.left = t + "%";
    axis.appendChild(s);
  });
  chart.appendChild(axis);
  window.addEventListener("scroll", function () { tip.hidden = true; }, { passive: true });

  // Pop-up on enter. Each scene pops once; nothing runs after that.
  var pops = document.querySelectorAll(".pop");
  var still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (still || !("IntersectionObserver" in window)) {
    pops.forEach(function (p) { p.classList.add("in"); });
    return;
  }
  var io = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (e.isIntersecting) {
        e.target.classList.add("in");
        io.unobserve(e.target);
      }
    });
  }, { threshold: 0.2 });
  pops.forEach(function (p) { io.observe(p); });
})();
