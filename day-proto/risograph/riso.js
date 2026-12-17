/* Risograph prototype: draws each picture as two ink layers, builds the day strip and the chart. */
(() => {
  "use strict";
  const f = (n) => Math.round(n * 10) / 10;

  // Halftone: staggered dot grid, radius from rf(x, y). One <path> per call, so it stays cheap.
  function dots(x0, y0, w, h, pitch, rf) {
    let d = "";
    for (let y = y0 + pitch / 2, row = 0; y < y0 + h; y += pitch * 0.866, row++) {
      for (let x = x0 + (row % 2 ? pitch : pitch / 2); x < x0 + w; x += pitch) {
        const r = rf(x, y);
        if (r > 0.35) d += `M${f(x - r)} ${f(y)}a${f(r)} ${f(r)} 0 1 0 ${f(2 * r)} 0a${f(r)} ${f(r)} 0 1 0 ${f(-2 * r)} 0`;
      }
    }
    return `<path d="${d}" fill="currentColor"/>`;
  }
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  function inPoly(x, y, p) {
    let c = false;
    for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
      const [xi, yi] = p[i], [xj, yj] = p[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
    }
    return c;
  }
  const pts = (p) => p.map((q) => q.join(",")).join(" ");
  /* ---------------- 9:00 classroom (green + blue) ---------------- */
  function classroom(a, b) {
    const beam = [[880, 330], [1110, 330], [820, 640], [520, 640]];
    // ink A: green
    a.innerHTML = `
      <defs>
        <mask id="floorA"><rect width="1200" height="640" fill="#fff"/><polygon points="${pts(beam)}" fill="#000"/></mask>
      </defs>
      <g mask="url(#floorA)">${dots(0, 470, 1200, 170, 9, () => 3.1)}</g>
      <rect x="0" y="462" width="1200" height="8" fill="currentColor"/>
      <!-- trees outside the window -->
      <g>${dots(870, 80, 240, 240, 8, (x, y) => (Math.hypot(x - 940, y - 300) < 110 || Math.hypot(x - 1070, y - 250) < 85) ? 3.6 : 0)}</g>
      <rect x="860" y="70" width="260" height="260" fill="none" stroke="currentColor" stroke-width="14"/>
      <path d="M990 70v260M860 200h260" stroke="currentColor" stroke-width="8"/>
      <!-- clock ring -->
      <circle cx="800" cy="96" r="42" fill="none" stroke="currentColor" stroke-width="9"/>
      <!-- chair backs -->
      <g fill="currentColor">
        <rect x="150" y="520" width="150" height="22"/><rect x="160" y="542" width="12" height="98"/><rect x="278" y="542" width="12" height="98"/>
        <rect x="430" y="520" width="150" height="22"/><rect x="440" y="542" width="12" height="98"/><rect x="558" y="542" width="12" height="98"/>
        <rect x="710" y="520" width="150" height="22"/><rect x="720" y="542" width="12" height="98"/><rect x="838" y="542" width="12" height="98"/>
      </g>
      <!-- teacher desk front -->
      <rect x="940" y="460" width="240" height="120" fill="currentColor"/>
      <path d="M986 437h90v-13h-90zM1003 422h67v-13h-67z" fill="currentColor"/>`;
    // ink B: blue
    b.innerHTML = `
      <!-- wall: halftone falls off toward the window -->
      ${dots(0, 0, 1200, 455, 10, (x) => (x > 850 && x < 1130 ? 0 : 3.9 * clamp(1 - x / 1050)))}
      <!-- sky in the panes -->
      ${dots(867, 77, 246, 246, 7, () => 1.5)}
      <rect x="0" y="430" width="1200" height="32" fill="currentColor"/>
      <!-- clock hands at 9:00 -->
      <path d="M800 96V62M800 96H772" stroke="currentColor" stroke-width="7" stroke-linecap="round"/>
      <g fill="currentColor"><circle cx="800" cy="96" r="5"/><circle cx="800" cy="61" r="0"/></g>
      <!-- student desks -->
      <g fill="currentColor">
        <polygon points="120,560 330,560 345,585 105,585"/><rect x="118" y="585" width="12" height="55"/><rect x="320" y="585" width="12" height="55"/>
        <polygon points="400,560 610,560 625,585 385,585"/><rect x="398" y="585" width="12" height="55"/><rect x="600" y="585" width="12" height="55"/>
        <polygon points="680,560 890,560 905,585 665,585"/><rect x="678" y="585" width="12" height="55"/><rect x="880" y="585" width="12" height="55"/>
      </g>
      <!-- teacher desk top + books -->
      <rect x="925" y="440" width="270" height="20" fill="currentColor"/>
      <rect x="1110" y="404" width="62" height="14" fill="currentColor"/><rect x="1116" y="418" width="54" height="22" fill="currentColor"/>`;
  }

  /* ---------------- 21:00 desk lamp (federal blue + yellow) ---------------- */
  function night(a, b) {
    const L = { x: 780, y: 470, rx: 460, ry: 330 };
    const e = (x, y) => Math.hypot((x - L.x) / L.rx, (y - L.y) / L.ry);
    const hole = `M${L.x - L.rx} ${L.y}a${L.rx} ${L.ry} 0 1 0 ${2 * L.rx} 0a${L.rx} ${L.ry} 0 1 0 ${-2 * L.rx} 0z`;
    const nbL = [[680, 522], [790, 530], [790, 600], [664, 592]];
    const nbR = [[790, 530], [900, 520], [916, 590], [790, 600]];
    const screen = [450, 320, 170, 125];
    const cone = [[738, 262], [826, 250], [990, 560], [585, 572]];
    // ink A: federal blue
    a.innerHTML = `
      <defs>
        <mask id="knockA">
          <rect width="1200" height="640" fill="#fff"/>
          <polygon points="${pts(nbL)}" fill="#000"/><polygon points="${pts(nbR)}" fill="#000"/>
          <rect x="${screen[0]}" y="${screen[1]}" width="${screen[2]}" height="${screen[3]}" fill="#000"/>
          <circle cx="1075" cy="120" r="34" fill="#000"/>
        </mask>
      </defs>
      <g mask="url(#knockA)">
        <path d="M0 0H1200V640H0Z ${hole}" fill="currentColor" fill-rule="evenodd"/>
        ${dots(L.x - L.rx, L.y - L.ry, 2 * L.rx, 2 * L.ry, 12, (x, y) => { const t = e(x, y); return t > 1 ? 0 : 7.6 * clamp((t - 0.22) / 0.78) ** 1.2; })}
      </g>
      <!-- window frame -->
      <rect x="980" y="40" width="190" height="200" fill="none" stroke="currentColor" stroke-width="10"/>
      <path d="M1075 40v200M980 140h190" stroke="currentColor" stroke-width="6"/>
      <!-- notebook lines + margin -->
      <path d="M690 542l94 6M688 556l96 6M686 570l98 6M684 584l100 6M796 546l98-8M797 560l100-8M798 574l102-8M799 588l103-8" stroke="currentColor" stroke-width="2.2"/>
      <path d="M708 524l-8 70" stroke="currentColor" stroke-width="2" opacity=".9"/>
      <!-- laptop: frame, chat lines, keyboard -->
      <rect x="${screen[0] - 8}" y="${screen[1] - 8}" width="${screen[2] + 16}" height="${screen[3] + 16}" rx="6" fill="none" stroke="currentColor" stroke-width="12"/>
      <g fill="currentColor"><rect x="466" y="338" width="88" height="12" rx="6"/><rect x="520" y="362" width="84" height="12" rx="6"/><rect x="466" y="386" width="110" height="12" rx="6"/><rect x="466" y="420" width="138" height="14" rx="3" opacity=".9"/></g>
      <polygon points="425,457 645,457 670,496 400,496" fill="currentColor"/>
      <!-- lamp -->
      <g fill="none" stroke="currentColor" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"><path d="M706 498L650 338L760 236"/></g>
      <ellipse cx="706" cy="502" rx="54" ry="11" fill="currentColor"/>
      <polygon points="728,268 762,212 812,206 836,256" fill="currentColor"/>
      <!-- mug -->
      <rect x="1060" y="455" width="46" height="56" rx="4" fill="currentColor"/>
      <path d="M1106 468h10a12 12 0 0 1 0 26h-10" fill="none" stroke="currentColor" stroke-width="7"/>
      <rect x="0" y="512" width="1200" height="9" fill="currentColor"/>`;
    // ink B: yellow
    b.innerHTML = `
      ${dots(570, 245, 440, 330, 8, (x, y) => (inPoly(x, y, cone) ? 3.5 * clamp(1 - (y - 255) / 330) + 0.9 : 0))}
      <ellipse cx="790" cy="560" rx="235" ry="44" fill="currentColor"/>
      <polygon points="736,266 836,256 822,272 748,280" fill="currentColor"/>
      <circle cx="787" cy="268" r="12" fill="currentColor"/>
      <!-- moon and stars -->
      <circle cx="1075" cy="120" r="34" fill="currentColor"/>
      <g fill="currentColor"><circle cx="1010" cy="70" r="3"/><circle cx="1140" cy="200" r="2.5"/><circle cx="1150" cy="70" r="2"/><circle cx="1020" cy="200" r="2.5"/></g>
      <!-- screen glow -->
      ${dots(450, 320, 170, 125, 6, (x, y) => 2.2 * clamp(1 - (y - 320) / 160) + 0.4)}
      <!-- lamp body overprints to a dark olive -->
      <g fill="none" stroke="currentColor" stroke-width="11" stroke-linecap="round"><path d="M706 498L650 338L760 236"/></g>
      <ellipse cx="706" cy="502" rx="54" ry="11" fill="currentColor"/>
      <rect x="1060" y="478" width="46" height="12" fill="currentColor"/>`;
  }

  /* ---------------- day strip thumbnails (160 x 110) ---------------- */
  const D = (x, y, w, h, p, rf) => dots(x, y, w, h, p, rf);
  const HOURS = [
    { t: "7:45", place: "Walking in, morning light", inks: ["yellow", "pink"],
      a: () => `<circle cx="118" cy="66" r="26" fill="currentColor"/>${D(0, 0, 160, 110, 6, (x, y) => 1.6 * clamp(1 - Math.hypot(x - 118, y - 66) / 120))}`,
      b: () => `${D(0, 0, 160, 70, 6, (x, y) => 2.1 * clamp(y / 70))}<rect x="0" y="78" width="160" height="32" fill="currentColor"/><polygon points="14,78 14,36 44,22 74,36 74,78" fill="currentColor"/><rect x="38" y="56" width="12" height="22" fill="#fff"/><path d="M60 110L96 78" stroke="#fff" stroke-width="7"/>` },
    { t: "9:00", place: "First class, the chalkboard", inks: ["green", "blue"],
      a: () => `<rect x="14" y="16" width="92" height="56" fill="currentColor"/><rect x="118" y="18" width="30" height="36" fill="none" stroke="currentColor" stroke-width="4"/>${D(0, 86, 160, 24, 5, () => 1.6)}`,
      b: () => `<rect x="14" y="16" width="92" height="56" fill="currentColor"/>${D(0, 0, 112, 84, 6, (x) => 1.7 * clamp(1 - x / 140))}<rect x="0" y="80" width="160" height="6" fill="currentColor"/><path d="M26 34h44M26 46h60M26 58h30" stroke="#fff" stroke-width="3.2"/>` },
    { t: "11:00", place: "Lecture, the board fills up", inks: ["teal", "orange"],
      a: () => `<rect x="10" y="12" width="140" height="66" fill="none" stroke="currentColor" stroke-width="5"/><path d="M48 34h18M86 34h18M66 58h18M58 38l14 16M96 38l-10 16" stroke="currentColor" stroke-width="2.6"/>${D(0, 88, 160, 22, 5, () => 1.5)}`,
      b: () => `<g fill="currentColor"><rect x="20" y="24" width="28" height="18"/><rect x="66" y="24" width="20" height="18"/><rect x="104" y="24" width="32" height="18"/><rect x="84" y="52" width="40" height="16"/><rect x="22" y="52" width="44" height="16"/></g>${D(0, 80, 160, 30, 6, () => 2.2)}` },
    { t: "13:00", place: "Exam room, quiet and bright", inks: ["aqua", "yellow"],
      a: () => `<g fill="currentColor">${[0, 1, 2].map((r) => [0, 1, 2, 3].map((c) => `<rect x="${16 + c * 36}" y="${60 + r * 16}" width="24" height="7"/>`).join("")).join("")}</g><rect x="10" y="10" width="64" height="38" fill="none" stroke="currentColor" stroke-width="3"/><rect x="86" y="10" width="64" height="38" fill="none" stroke="currentColor" stroke-width="3"/>`,
      b: () => `<circle cx="80" cy="-4" r="20" fill="currentColor"/>${D(10, 10, 140, 38, 5, () => 1.4)}${D(0, 50, 160, 60, 6, (x, y) => 1.4 * clamp(1 - (y - 50) / 80))}` },
    { t: "15:00", place: "Lab bench, graph-paper grid", inks: ["blue", "red"],
      a: () => `<path d="${Array.from({ length: 17 }, (_, i) => `M${i * 10} 0v110`).join("")}${Array.from({ length: 12 }, (_, i) => `M0 ${i * 10}h160`).join("")}" stroke="currentColor" stroke-width=".8"/><rect x="0" y="86" width="160" height="24" fill="currentColor"/>`,
      b: () => `<polyline points="10,74 40,62 60,66 86,40 112,46 144,18" fill="none" stroke="currentColor" stroke-width="3.4"/><g fill="currentColor"><circle cx="40" cy="62" r="3.5"/><circle cx="86" cy="40" r="3.5"/><circle cx="144" cy="18" r="3.5"/></g><polygon points="112,86 118,62 118,52 128,52 128,62 134,86" fill="currentColor"/>` },
    { t: "17:00", place: "Office hours, warm light", inks: ["orange", "burg"],
      a: () => `${D(0, 0, 160, 110, 6, (x, y) => 2.4 * clamp(1 - Math.hypot(x - 150, y - 40) / 150))}<circle cx="140" cy="44" r="14" fill="currentColor"/>`,
      b: () => `<rect x="18" y="20" width="40" height="70" fill="currentColor"/><circle cx="50" cy="58" r="2.5" fill="#fff"/><rect x="0" y="90" width="160" height="20" fill="currentColor"/><g fill="currentColor"><rect x="76" y="62" width="8" height="28"/><rect x="76" y="74" width="26" height="6"/><rect x="118" y="62" width="8" height="28"/><rect x="100" y="74" width="26" height="6"/><rect x="88" y="52" width="26" height="6"/></g>` },
    { t: "21:00", place: "Homework at the desk lamp", inks: ["fed", "yellow"],
      a: () => `<path d="M0 0H160V110H0Z M60 82a60 40 0 1 0 0.1 0z" fill="currentColor" fill-rule="evenodd"/>${D(0, 40, 160, 70, 6, (x, y) => { const t = Math.hypot((x - 90) / 62, (y - 84) / 42); return t > 1 ? 0 : 3.6 * clamp(t); })}<path d="M78 88L70 56L90 40" fill="none" stroke="currentColor" stroke-width="4"/><polygon points="84,46 92,34 106,34 110,46" fill="currentColor"/>`,
      b: () => `${D(60, 40, 90, 60, 5, (x, y) => (inPoly(x, y, [[88, 48], [108, 46], [140, 92], [62, 94]]) ? 1.8 : 0))}<ellipse cx="96" cy="92" rx="44" ry="8" fill="currentColor"/><circle cx="26" cy="22" r="9" fill="currentColor"/>` },
  ];

  function buildStrip() {
    const ol = document.getElementById("strip");
    ol.innerHTML = HOURS.map((h, i) => `
      <li class="thumb" style="--i:${i}">
        <figure>
          <svg viewBox="0 0 160 110" aria-hidden="true">
            <g class="l la" style="color:var(--${h.inks[0]})">${h.a()}</g>
            <g class="l lb" style="color:var(--${h.inks[1]})">${h.b()}</g>
          </svg>
          <figcaption><span class="time">${h.t}</span><span class="place">${h.place}</span>
            <span class="inks"><i style="background:var(--${h.inks[0]})"></i><i style="background:var(--${h.inks[1]})"></i><span>${inkName(h.inks[0])} + ${inkName(h.inks[1])}</span></span>
          </figcaption>
        </figure>
      </li>`).join("");
  }
  function inkName(k) {
    return { yellow: "yellow", pink: "fluor. pink", blue: "blue", green: "green", orange: "orange", aqua: "aqua", red: "bright red", teal: "teal", fed: "federal blue", burg: "burgundy" }[k];
  }

  /* ---------------- the survey chart ---------------- */
  const DATA = [
    { key: "use", v: 57, kind: "use", label: "use AI for coursework at least once a week", src: 1 },
    { key: "daily", v: 20, kind: "use", label: "use it every day, mostly to understand hard material, not to skip work", src: 1 },
    { key: "worry", v: 70, kind: "concern", label: "think more AI for schoolwork will harm critical thinking", src: 2 },
    { key: "policy", v: 52, kind: "concern", label: "say at least some of their classes have no clear AI policy, so they guess what is allowed", src: 1 },
  ];
  const SRC = { 1: "Gallup and Lumina Foundation, 2026 (about 3,800 students)", 2: "RAND, 2026-03" };

  function buildChart() {
    const bars = document.getElementById("bars");
    bars.innerHTML = DATA.map((d) => `
      <div class="bar-row" role="listitem" tabindex="0" data-key="${d.key}" aria-label="${d.v}% ${d.label}. Source ${d.src}.">
        <span class="lab">${d.label}<sup>[${d.src}]</sup></span>
        <div class="track"><div class="fill ${d.kind}" style="width:${d.v}%"></div><span class="val" style="left:${d.v}%">${d.v}%</span></div>
      </div>`).join("");
    document.getElementById("tbody").innerHTML = DATA.map((d) => `<tr><td>${d.label}</td><td>${d.v}%</td><td>[${d.src}] ${SRC[d.src]}</td></tr>`).join("");

    const tip = document.getElementById("tip"), fig = document.getElementById("chart");
    const show = (row, x, y) => {
      const d = DATA.find((q) => q.key === row.dataset.key);
      tip.innerHTML = `<b>${d.v}%</b> ${d.label}<br><span style="opacity:.85">${d.kind === "use" ? "Use of AI" : "Concern"} · ${SRC[d.src]}</span>`;
      const fr = fig.getBoundingClientRect();
      const tw = Math.min(260, fr.width - 20);
      tip.style.left = `${clamp(x - fr.left + 14, 10, fr.width - tw - 10)}px`;
      tip.style.top = `${y - fr.top + 16}px`;
      tip.classList.add("on");
    };
    bars.querySelectorAll(".bar-row").forEach((row) => {
      row.addEventListener("pointermove", (ev) => show(row, ev.clientX, ev.clientY));
      row.addEventListener("pointerleave", () => tip.classList.remove("on"));
      row.addEventListener("focus", () => { const r = row.querySelector(".fill").getBoundingClientRect(); show(row, r.right, r.bottom); });
      row.addEventListener("blur", () => tip.classList.remove("on"));
    });
  }

  /* ---------------- motion: drift into register on entry ---------------- */
  function motion() {
    const els = [...document.querySelectorAll(".scene, .strip")];
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || !("IntersectionObserver" in window)) return;
    els.forEach((el) => el.classList.add("armed"));
    const io = new IntersectionObserver((entries) => {
      entries.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { threshold: 0.25 });
    // two frames so the armed (out of register) state paints first
    requestAnimationFrame(() => requestAnimationFrame(() => els.forEach((el) => io.observe(el))));
  }

  const c = document.querySelector(".scene-class"), n = document.querySelector(".scene-night");
  classroom(c.querySelector(".ink-a"), c.querySelector(".ink-b"));
  night(n.querySelector(".ink-a"), n.querySelector(".ink-b"));
  buildStrip();
  buildChart();
  motion();
})();
