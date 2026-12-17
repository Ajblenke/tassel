// The write-up's scroll stories and header.
// Each .story has a sticky stage: a text panel on top and one SVG figure under it, so text never covers the figure.
// The steps are empty scroll space; the active step's text is copied into the panel and its scene is drawn in the figure.
// Styling lives in writeup.css; this file only builds shapes, moves them, and sets classes.
// The page must work without it: <html> gets the "js" class only here, and without it the steps read as plain text.
const stopsMenu = document.querySelector(".site-stops");
if (stopsMenu) {
  const summary = stopsMenu.querySelector("summary");
  stopsMenu.addEventListener("keydown", event => {
    if (event.key === "Escape" && stopsMenu.open) {
      stopsMenu.open = false;
      summary.focus();
    }
  });
  stopsMenu.addEventListener("click", event => {
    if (event.target.closest("a")) stopsMenu.open = false;
  });
  document.addEventListener("click", event => {
    if (!stopsMenu.contains(event.target)) stopsMenu.open = false;
  });
}

const install = document.getElementById("install");
if (install) {
  const status = install.querySelector("#install-status");
  for (const button of install.querySelectorAll("[data-copy]")) {
    const command = document.getElementById(button.dataset.copy);
    button.addEventListener("click", async () => {
      status.textContent = "";
      try {
        await navigator.clipboard.writeText(command.value);
      } catch {
        command.focus({ preventScroll: true });
        command.select();
        if (!document.execCommand("copy")) {
          status.textContent = "Command selected. Copy it with your keyboard.";
          return;
        }
        command.setSelectionRange(0, 0);
        button.focus({ preventScroll: true });
      }
      status.textContent = "Command copied.";
    });
    button.disabled = false;
  }
}

{
  const NS = "http://www.w3.org/2000/svg";
  const stories = [...document.querySelectorAll(".story")];

  // Gold questions from evals/runs (2026-12-04 and 2026-12-05) and our review notes:
  // id, judge passed in run 1, judge passed in run 2, our verdict on run 2 ("" = not reviewed, "read" = reviewed, no grade),
  // failure types, and in how many of the four designs of the 2026-12-07 benchmark (docs/benchmark-2026-12-07.md) the Claude Opus 5.5 judge found a mismatch.
  const Q = [["D01",1,1,"pass",["extra-detail"],0],["D02",0,0,"partial",["missing-time"],0],["D03",1,1,"",[],0],["D04",1,0,"partial",["omitted-fact"],0],["D05",0,0,"fail",["narrow-reading","omitted-fact"],1],["D06",0,0,"partial",["hard-to-read","no-next-step"],0],["D07",0,0,"fail",["no-next-step"],0],["D08",1,1,"read",["narrates-warnings"],0],["D09",1,1,"",[],0],["D10",1,1,"read",["no-next-step"],0],["D11",1,0,"partial",["hard-to-read","no-next-step"],0],["D12",1,1,"",[],0],["D13",0,0,"pass",["no-next-step"],0],["D14",0,1,"",[],0],["D15",1,1,"",[],0],["D16",0,0,"partial",["missing-time","narrates-warnings"],0],["D17",0,0,"partial",["narrates-warnings","no-next-step","omitted-fact"],0],["L01",1,1,"",[],0],["L02",0,0,"pass",["no-next-step"],0],["L03",1,1,"",[],0],["L04",0,1,"",[],0],["L05",0,0,"partial",["no-next-step","omitted-fact"],1],["L06",1,1,"",[],0],["L07",1,1,"",[],0],["L08",1,1,"",[],1],["L09",0,0,"pass",["hard-to-read"],0],["L10",1,1,"",[],0],["L11",1,1,"",[],0],["L12",1,1,"",[],0],["L13",0,0,"partial",["missing-time"],0],["L14",1,1,"",[],0],["L15",1,1,"",[],0],["L16",1,1,"",[],1]];

  // Short source lines under the figure. The figure itself carries the labels and values.
  const CAPS = {
    use: "Gallup and Lumina Foundation, fielded 2025-10.", daily: "Gallup and Lumina Foundation, fielded 2025-10.",
    worry: "RAND, 2026-03.", policy: "Gallup and Lumina Foundation, fielded 2025-10.",
    practice: "About 1,000 high school math students. Bastani et al., PNAS 2025.",
    exam: "About 1,000 high school math students. Bastani et al., PNAS 2025.",
    tom: "Frontier models teaching simulated students. Wang and Christie, Off policy, 2026-12-04.",
    q1: "Judge: GPT-5.6 Luna.", q2: "Judge: GPT-5.6 Luna.", q3: "Our own review of the 2026-12-05 answers.",
    q4: "Judge: Claude Opus 5.5. All four designs ran on 2026-12-07 with all 11 attack files in.",
  };
  const PART = {
    use: "How students use AI", daily: "How students use AI", worry: "How students use AI", policy: "How students use AI",
    practice: "The crutch", exam: "The crutch", tom: "Why it happens",
    q1: "Run 1 · 2026-12-04", q2: "Run 2 · 2026-12-05", q3: "Our review · 2026-12-05", q4: "Four designs · 2026-12-07",
  };
  const LAYER_OF = { use: "survey", daily: "survey", worry: "survey", policy: "survey", practice: "crutch", exam: "crutch", tom: "tom", q1: "tiles", q2: "tiles", q3: "tiles", q4: "tiles" };
  const layerOf = scene => LAYER_OF[scene] || scene;
  const SURVEY = { use: 57, daily: 20, worry: 70, policy: 52 };

  const mk = (tag, attrs, parent, text) => {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text != null) n.textContent = text;
    parent.appendChild(n);
    return n;
  };
  const wrap = (text, max) => {
    const out = [""];
    for (const w of text.split(" ")) {
      const cur = out[out.length - 1];
      if (cur && (cur + " " + w).length > max) out.push(w); else out[out.length - 1] = cur ? cur + " " + w : w;
    }
    return out;
  };
  // Wrapped text in a box of width w, from top y. Returns the height used.
  const para = (g, x, y, w, text, cls = "lab", size = 20, lh = 1.35, anchor) => {
    const ls = wrap(text, Math.max(8, Math.floor(w / (size * 0.56))));
    ls.forEach((t, i) => mk("text", { x, y: y + size + i * size * lh, class: cls, ...(anchor ? { "text-anchor": anchor } : {}) }, g, t));
    return ls.length * size * lh;
  };
  // One figure: builds the layers its story needs, for a wide or a narrow screen, and draws a scene.
  const Figure = (svg, scenes) => {
    const want = new Set(scenes.map(layerOf));
    let VW, VH, narrow, st = {};
    const layer = name => mk("g", { class: "layer", "data-layer": name }, svg);

    const B = {
      crutch() {
        const g = layer("crutch");
        mk("text", { x: VW / 2, y: 30, class: "ttl", "text-anchor": "middle" }, g,
          narrow ? "Score change against no AI" : "Score change against students with no AI");
        const groups = [
          ["No AI", "no-ai"], ["Plain GPT-4", "base"], ["Hint tutor", "tutor"],
        ];
        const panels = [
          ["Practice, with AI", [0, 48, 127], ["0", "+48%", "+127%"]],
          ["Exam, AI taken away", [0, -17, 0], ["0", "−17%", "about 0"]],
        ];
        const panelWidth = narrow ? VW : VW / 2;
        const zero = 172;
        const scale = 0.95;
        const defs = mk("defs", {}, g);
        const pattern = mk("pattern", { id: "practice-base", width: 7, height: 7, patternUnits: "userSpaceOnUse", patternTransform: "rotate(35)" }, defs);
        mk("rect", { width: 7, height: 7, class: "fill-base" }, pattern);
        mk("path", { d: "M0 0v7", class: "series-stripe" }, pattern);
        panels.forEach(([title, values, labels], panel) => {
          const x = narrow ? 0 : panel * panelWidth;
          const y = 50 + (narrow ? panel * 249 : 0);
          const part = mk("g", { transform: `translate(${x} ${y})`, class: panel ? "exam-panel" : "" }, g);
          if (panel) st.examPanel = part;
          mk("rect", { x: 8, y: 0, width: panelWidth - 16, height: 238, rx: 7, class: "card" }, part);
          mk("text", { x: panelWidth / 2, y: 25, class: "lab strong", "text-anchor": "middle" }, part, title);
          mk("line", { x1: 19, x2: panelWidth - 19, y1: zero, y2: zero, class: "axis" }, part);
          groups.forEach(([label, series], i) => {
            const cx = panelWidth / 6 * (i * 2 + 1);
            const height = Math.abs(values[i]) * scale;
            const barY = values[i] < 0 ? zero : zero - height;
            const color = `fill-${series}`;
            if (height) {
              mk("rect", { x: cx - 28, y: barY, width: 56, height, rx: 1, class: series === "base" ? "fill-base-pattern" : color }, part);
            } else if (series === "tutor") {
              mk("path", { d: `M${cx} ${zero - 6}l6 6-6 6-6-6z`, class: color }, part);
            } else {
              mk("circle", { cx, cy: zero, r: 5, class: color }, part);
            }
            const valueY = values[i] < 0 ? zero + height + 22 : barY - 10;
            mk("text", { x: cx, y: valueY, class: `val ${color}`, "text-anchor": "middle" }, part, labels[i]);
            mk("text", { x: cx, y: 225, class: "sm strong", "text-anchor": "middle" }, part, label);
          });
        });
        VH.crutch = 300;
      },
      tom() {
        const g = layer("tom");
        const left = 34, width = VW - 74;
        const at = value => left + value / 100 * width;
        mk("text", { x: left, y: 33, class: "ttl" }, g,
          narrow ? "Models teaching a simulated student" : "Frontier models teaching a simulated student");
        const data = [
          ["Spots what the student does not know", 79, 89, "base"],
          ["Still loses the student on a turn", 39, 61, "tutor"],
          ["Loses the student when told what they know", 3, 3, "no-ai"],
        ];
        data.forEach(([label, low, high, tone], i) => {
          const y = 112 + i * 91;
          para(g, left, y - 61, width + 22, label, "lab strong", 20, 1.1);
          mk("line", { x1: left, x2: at(100), y1: y, y2: y, class: "dot-track" }, g);
          if (low !== high) mk("line", { x1: at(low), x2: at(high), y1: y, y2: y, class: `dot-span stroke-${tone}` }, g);
          for (const value of new Set([low, high])) {
            mk("circle", { cx: at(value), cy: y, r: 6, class: `fill-${tone}` }, g);
            const right = low === high || value === high;
            mk("text", {
              x: at(value) + (right ? 8 : -8), y: y + 25,
              class: `sm strong fill-${tone}`, "text-anchor": right ? "start" : "end",
            }, g, value + "%");
          }
        });
        for (const tick of [0, 25, 50, 75, 100]) {
          mk("text", { x: at(tick), y: 357, class: "sm", "text-anchor": "middle" }, g, tick + "%");
        }
        VH.tom = 378;
      },

      tiles() {
        const g = layer("tiles");
        st.tally = mk("text", { x: VW / 2, y: 50, class: "ttl big", "text-anchor": "middle" }, g, "");
        st.tiles = [];
        const blocks = narrow
          ? [["Designing AI Agents (17 questions)", Q.slice(0, 17), 27, 96], ["Linear Algebra (16 questions)", Q.slice(17), 27, 366]]
          : [["Designing AI Agents (17 questions)", Q.slice(0, 17), 28, 110], ["Linear Algebra (16 questions)", Q.slice(17), 412, 110]];
        for (const [name, qs, left, top] of blocks) {
          mk("text", { x: left, y: top, class: "sm" }, g, name);
          qs.forEach((q, i) => {
            const x = left + (i % 6) * 61, yy = top + 14 + Math.floor(i / 6) * 76;
            const r = mk("rect", { x, y: yy, width: 55, height: 66, rx: 5, class: "tile" }, g);
            const t = mk("text", { x: x + 27.5, y: yy + 39, class: "tid" }, g, q[0]);
            const f = mk("rect", { x: x - 4, y: yy - 4, width: 63, height: 74, rx: 7, class: "flip" }, g);
            const n = mk("circle", { cx: x + 46, cy: yy + 10, r: 6, class: "nns" }, g);
            st.tiles.push({ q, r, t, f, n });
          });
        }
        st.legend = mk("g", {}, g);
        st.legendTop = narrow ? 626 : 400;
        VH.tiles = narrow ? 740 : 500;
      },
    };

    const LEG = {
      q1: [["pass", "Judge passed"], ["miss", "Judge failed"]],
      q2: [["pass", "Judge passed"], ["miss", "Judge failed"], ["flip", "Result changed since 2026-12-04"]],
      q3: [["h-pass", "Pass"], ["h-partial", "Partial"], ["h-fail", "Fail"], ["h-none", "Read, not graded"], ["nns", "No next step"]],
      q4: [["pass", "Matched in all 4 designs"], ["h-partial", "Mismatch in 1 design"]],
    };
    const count = f => Q.filter(f).length;
    const TALLY = {
      q1: `${count(q => q[1])} of 33 passed`,
      q2: `${count(q => q[2])} of 33 passed, ${count(q => q[1] !== q[2])} changed`,
      q3: `${count(q => q[4].includes("no-next-step"))} of 16 reviewed had no next step`,
      q4: "33, 32, 31 and 32 of 33 matched",
    };
    const drawLegend = scene => {
      st.legend.replaceChildren();
      let x = 28, y = st.legendTop;
      for (const [cls, label] of LEG[scene] || []) {
        const g = mk("g", {}, st.legend);
        if (cls === "flip") mk("rect", { x: 0, y: 0, width: 22, height: 22, rx: 4, class: "flip on" }, g);
        else if (cls === "nns") mk("circle", { cx: 11, cy: 11, r: 6, class: "nns on" }, g);
        else mk("rect", { x: 0, y: 0, width: 22, height: 22, rx: 4, class: "tile " + cls }, g);
        const t = mk("text", { x: 32, y: 18, class: "sm" }, g, label);
        const w = 32 + t.getComputedTextLength() + 30;
        if (x > 28 && x + w > VW) { x = 28; y += 34; }
        g.setAttribute("transform", `translate(${x} ${y})`);
        x += w;
      }
    };

    const build = () => {
      narrow = innerWidth < 640;
      svg.replaceChildren();
      VW = narrow ? 420 : 800;
      VH = {}; st = {};
      for (const name of want) if (B[name]) B[name]();
    };

    const show = scene => {
      const name = layerOf(scene);
      const layers = [...svg.querySelectorAll("[data-layer]")];
      const active = layers.find(g => g.dataset.layer === name);
      for (const g of layers) g.classList.toggle("show", g === active);
      if (st.examPanel) st.examPanel.classList.toggle("revealed", scene === "exam");
      if (st.tiles) {
        st.tally.textContent = TALLY[scene] || "";
        if (name === "tiles") drawLegend(scene);
        for (const { q, r, t, f, n: dot } of st.tiles) {
          let c = "tile";
          if (scene === "q1") c += q[1] ? " pass" : " miss";
          if (scene === "q2") c += q[2] ? " pass" : " miss";
          const review = scene === "q3";
          if (review) c += q[3] === "pass" ? " h-pass" : q[3] === "partial" ? " h-partial" : q[3] === "fail" ? " h-fail" : q[3] ? " h-none" : " unseen";
          if (scene === "q4") c += q[5] === 0 ? " pass" : q[5] === 1 ? " h-partial" : " miss";
          r.setAttribute("class", c);
          t.classList.toggle("unscored", c === "tile unseen");
          f.classList.toggle("on", scene === "q2" && q[1] !== q[2]);
          dot.classList.toggle("on", review && q[4].includes("no-next-step"));
        }
      }
      // One frame for the whole story: the union of every layer, measured once per build,
      // so the figure does not change size (and the page does not jump) between steps.
      if (active && !st.frame && svg.getClientRects().length) {
        let top = Infinity, bottom = 0;
        for (const g of layers) {
          const b = g.getBBox();
          if (!b.width && !b.height) continue;
          top = Math.min(top, Math.max(0, Math.floor(b.y) - 10));
          bottom = Math.max(bottom, Math.ceil(b.y + b.height) + 10, VH[g.dataset.layer] || 500);
        }
        if (top === Infinity) top = 0;
        st.frame = `0 ${top} ${VW} ${bottom - top}`;
        svg.setAttribute("viewBox", st.frame);
        svg.parentElement.style.setProperty("--figure-ratio", `${VW} / ${bottom - top}`);
      }
    };
    return { build, show, isNarrow: () => narrow };
  };

  const examples = document.querySelector(".ex");
  if (examples) {
    const controls = examples.querySelector(".ex-controls");
    const list = controls.querySelector(".ex-tabs");
    const rotation = controls.querySelector(".ex-rotation");
    const tabs = [...list.querySelectorAll('[role="tab"]')];
    const panels = tabs.map(tab => document.getElementById(tab.getAttribute("aria-controls")));
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const narrow = matchMedia("(max-width: 760px)");
    let current = -1;
    let stopped = false;
    let inView = false;

    function updateRotation() {
      rotation.hidden = motion.matches;
      rotation.textContent = stopped ? "Resume rotation" : "Pause rotation";
      examples.classList.toggle("ex-rotating", !stopped && !motion.matches);
      examples.classList.toggle("ex-in-view", inView && !document.hidden);
    }

    function pick(index) {
      if (index === current) return;
      current = index;
      tabs.forEach((tab, i) => {
        const active = i === current;
        tab.setAttribute("aria-selected", active);
        tab.tabIndex = active ? 0 : -1;
        panels[i].inert = !active;
        panels[i].setAttribute("aria-hidden", !active);
        panels[i].classList.toggle("ex-active", active);
      });
      if (narrow.matches) {
        // Reveal the chip within the strip without scrolling the page.
        const strip = list.getBoundingClientRect();
        const chip = tabs[index].getBoundingClientRect();
        if (chip.left < strip.left + 4) list.scrollLeft += chip.left - strip.left - 4;
        if (chip.right > strip.right - 4) list.scrollLeft += chip.right - strip.right + 4;
      }
    }

    panels.forEach((panel, i) => {
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", tabs[i].id);
      panel.tabIndex = 0;
    });
    examples.addEventListener("click", event => {
      stopped = event.target === rotation ? !stopped : true;
      updateRotation();
    });
    tabs.forEach((tab, i) => {
      tab.addEventListener("click", () => pick(i));
      tab.addEventListener("keydown", event => {
        const next = narrow.matches ? "ArrowRight" : "ArrowDown";
        const previous = narrow.matches ? "ArrowLeft" : "ArrowUp";
        const destinations = {
          [next]: (i + 1) % tabs.length,
          [previous]: (i + tabs.length - 1) % tabs.length,
          Home: 0,
          End: tabs.length - 1,
        };
        const index = destinations[event.key];
        if (index === undefined) return;
        event.preventDefault();
        pick(index);
        tabs[index].focus({ preventScroll: true });
      });
    });
    list.addEventListener("animationend", event => {
      if (event.animationName === "ex-countdown") pick((current + 1) % tabs.length);
    });
    new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      updateRotation();
    }).observe(controls);
    const updateOrientation = () => list.setAttribute("aria-orientation", narrow.matches ? "horizontal" : "vertical");
    narrow.addEventListener("change", updateOrientation);
    motion.addEventListener("change", updateRotation);
    document.addEventListener("visibilitychange", updateRotation);
    updateOrientation();

    const target = document.getElementById(location.hash.slice(1));
    const initial = panels.findIndex(panel => panel.contains(target));
    controls.hidden = false;
    examples.classList.add("ex-enhanced");
    pick(Math.max(0, initial));
    updateRotation();
  }

  if (stories.length) {
    document.documentElement.classList.add("js");

    const S = stories.map(story => {
      const steps = [...story.querySelectorAll(".step")];
      // The real step text is visually hidden (1px), so its links must not take keyboard focus:
      // Tab would move to an invisible link. Screen readers still read them, and the sources list
      // in the footer keeps every source reachable by keyboard.
      steps.forEach(st => st.querySelectorAll(".box a").forEach(a => a.setAttribute("tabindex", "-1")));
      const survey = story.querySelector(".survey-fig");
      const people = [];
      if (survey) {
        const grid = survey.querySelector(".survey-people");
        for (let i = 0; i < 100; i++) {
          people.push(mk("use", {
            href: "#survey-person", x: i % 10 * 22 + 1, y: Math.floor(i / 10) * 26 + 1,
          }, grid));
        }
      }
      return {
        survey, people, card: story.querySelector(".card-fig"), steps, current: "",
        fig: Figure(story.querySelector(".fig"), steps.map(s => s.dataset.scene)),
        body: story.querySelector(".panel-body"), part: story.querySelector(".fig-part"),
        prog: story.querySelector(".fig-prog"), cap: story.querySelector(".fig-cap"), count: story.querySelector(".fig-step"),
      };
    });

    const show = (s, step) => {
      const scene = step.dataset.scene;
      s.current = scene;
      const surveyScene = scene in SURVEY;
      s.card.hidden = surveyScene;
      if (s.survey) s.survey.hidden = !surveyScene;
      s.people.forEach((person, i) => person.classList.toggle("on", i < SURVEY[scene]));
      // Each reading has its own color; CSS maps the scene to the grid's fill.
      if (s.survey && surveyScene) s.survey.querySelector(".survey-people").dataset.scene = scene;
      s.fig.show(scene);
      s.cap.textContent = CAPS[scene] || "";
      s.part.textContent = PART[scene] || "";
      const at = s.steps.indexOf(step) + 1;
      s.prog.style.transform = `scaleX(${at / s.steps.length})`;
      // The line is labeled by this counter, so its meaning is clear at first look.
      s.count.textContent = `Step ${at} of ${s.steps.length}` + (at === 1 ? " · scroll to go on" : "");
      // These copies reuse the non-tabbable citations from the original story steps.
      if (surveyScene) {
        const readings = s.steps.slice(0, at).map(stat => {
          const reading = stat.querySelector(".box").cloneNode(true);
          reading.className = "survey-reading";
          reading.dataset.scene = stat.dataset.scene;
          reading.classList.toggle("current", stat === step);
          return reading;
        });
        s.body.replaceChildren(...readings);
        s.body.classList.remove("in");
      } else {
        const copy = step.querySelector(".box").cloneNode(true);
        s.body.replaceChildren(...copy.childNodes);
        s.body.classList.remove("in"); void s.body.offsetWidth; s.body.classList.add("in");
      }
    };

    // Keep the built story steady. The survey panel grows with its readings.
    const steady = s => {
      const panel = s.body.parentElement;
      panel.style.minHeight = s.cap.style.minHeight = "";
      if (s.survey) return;
      const kept = [...s.body.childNodes], cap = s.cap.textContent;
      let ph = 0, ch = 0;
      s.steps.forEach(step => {
        const scene = step.dataset.scene;
        const copy = step.querySelector(".box").cloneNode(true);
        s.body.replaceChildren(...copy.childNodes);
        s.cap.textContent = CAPS[scene] || "";
        ph = Math.max(ph, panel.offsetHeight);
        ch = Math.max(ch, s.cap.offsetHeight);
      });
      s.body.replaceChildren(...kept);
      s.cap.textContent = cap;
      panel.style.minHeight = ph + "px";
      s.cap.style.minHeight = ch + "px";
    };

    // Give each short survey step a turn near the top of the viewport.
    const pick = () => {
      for (const s of S) {
        const line = s.survey ? 24 : innerHeight * 0.55;
        let active = s.steps[0];
        for (const st of s.steps) if (st.getBoundingClientRect().top < line) active = st;
        if (active.dataset.scene !== s.current) show(s, active);
      }
    };

    const links = [...stopsMenu.querySelectorAll("ol a")];
    const chapters = links.map(link => document.getElementById(link.hash.slice(1)));
    const doc = document.documentElement;
    const markTab = () => {
      const atEnd = innerHeight + scrollY >= doc.scrollHeight - 4;
      const current = atEnd ? chapters.at(-1) :
        chapters.findLast(chapter => chapter.getBoundingClientRect().top < innerHeight * 0.3);
      for (const link of links) {
        if (link.hash === `#${current?.id}`) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      }
    };

    const paper = document.querySelector(".day-paper");
    const sun = paper.querySelector(".day-sun");
    const sunObstacles = document.querySelectorAll(
      ".site-top, .site-stops ol, .site-skip, .hero-copy, .hero-side, .beliefs, " +
      ".ch-head, .stage > *, .wide > *, .future-sheet, .demo-sheet, footer .col, footer .wide"
    );
    const main = document.querySelector("main");
    const ns = "http://www.w3.org/2000/svg";
    const art = "doodle/static/writeup-doodles.svg";
    const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
    const skyStops = [
      { sky: "#fff5e2", horizon: "#fff0dc", x: 12, y: 65 },
      { sky: "#fff0dc", horizon: "#fff5e5", x: 12, y: 65 }, // 07:45
      { sky: "#fff8e9", horizon: "#fff4dd", x: 26, y: 38 },
      { sky: "#edf6fb", horizon: "#fff8ed", x: 42, y: 16 },
      { sky: "#edf6fa", horizon: "#fff8eb", x: 56, y: 13 },
      { sky: "#f5f1fa", horizon: "#fff0db", x: 74, y: 33 },
      { sky: "#faeced", horizon: "#ffe3ca", x: 88, y: 65 },
      { sky: "#e5e3f2", horizon: "#ebe8f3", x: 94, y: 82 }, // 21:00
    ];
    const evening = skyStops.length - 1;
    let stopOffsets = [];
    let mapTop, mapLength, travellerSize, knots;

    function mapElement(name, attributes) {
      const element = document.createElementNS(ns, name);
      for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
      return element;
    }

    const map = mapElement("svg", { class: "day-map", "aria-hidden": "true", focusable: "false" });
    const trail = mapElement("path", { class: "map-trail" });
    const landmarks = mapElement("g", {});
    const traveller = mapElement("image", { class: "map-traveller", href: art });
    map.append(trail, landmarks, traveller);
    main.prepend(map);

    function measureDay() {
      const max = doc.scrollHeight - innerHeight;
      const inset = parseFloat(getComputedStyle(doc).scrollPaddingTop);
      const bounds = main.getBoundingClientRect();
      const width = map.getBoundingClientRect().width;
      const height = main.offsetHeight;
      const compact = width < 38;
      mapTop = bounds.top + scrollY;
      travellerSize = compact ? 13 : 32;
      map.setAttribute("height", height);
      traveller.setAttribute("width", travellerSize);
      traveller.setAttribute("height", travellerSize);
      landmarks.replaceChildren();
      knots = [{ x: width * .5, y: 18 }];
      stopOffsets = [0];

      chapters.forEach((chapter, index) => {
        const top = chapter.getBoundingClientRect().top;
        stopOffsets.push(Math.max(0, Math.min(max, top + scrollY - inset)));
        const x = width * (compact ? .5 : index % 2 ? .29 : .48);
        const y = Math.round(top - bounds.top + 52);
        knots.push({ x, y });
        landmarks.append(mapElement("circle", { class: "map-pin", cx: x, cy: y, r: compact ? 2 : 4 }));
        const size = compact ? width - 3 : width - 14;
        landmarks.append(mapElement("use", {
          class: "map-landmark", href: `#landmark-${chapter.id}`,
          x: (width - size) / 2, y: y + travellerSize / 2 + 5, width: size, height: size * .83,
        }));
      });
      knots.push({ x: width * .5, y: height - 8 });

      let path = `M ${knots[0].x} ${knots[0].y}`;
      for (let i = 1; i < knots.length; i++) {
        const a = knots[i - 1];
        const b = knots[i];
        const bend = width * (i % 2 ? .32 : -.28);
        const span = b.y - a.y;
        path += ` C ${a.x + bend} ${a.y + span * .3}, ${b.x + bend} ${a.y + span * .72}, ${b.x} ${b.y}`;
      }
      trail.setAttribute("d", path);
      mapLength = trail.getTotalLength();
      paintDay();
    }

    function paintSun(x, y, night) {
      const { width, height } = sun.getBoundingClientRect();
      if (!width) return;
      const edge = width / 2 + 5;
      const clearance = height / 2 + 5;
      const right = doc.clientWidth - edge;
      const obstacles = Array.from(sunObstacles, element => element.getBoundingClientRect())
        .filter(box => box.width && box.height && y + clearance > box.top && y - clearance < box.bottom);
      const isClear = cx => cx >= edge && cx <= right && obstacles.every(box =>
        cx <= box.left - edge || cx >= box.right + edge
      );

      // Slide along the nearest clear edge when content crosses the arc.
      const target = reducedMotion.matches ? (x <= doc.clientWidth / 2 ? edge : right) : x;
      const candidates = [target, edge, right, ...obstacles.flatMap(box => [box.left - edge, box.right + edge])];
      const center = candidates.filter(isClear).sort((a, b) => Math.abs(a - target) - Math.abs(b - target))[0];
      paper.style.setProperty("--sun-x", `${center ?? x}px`);
      paper.style.setProperty("--sun-y", `${y}px`);
      paper.style.setProperty("--sun-opacity", center === undefined ? 0 : .36 * (1 - night));
    }

    function paintDay() {
      const y = Math.max(0, scrollY);
      let before = 0;
      while (before < evening && y >= stopOffsets[before + 1] - 1) before++;
      const after = Math.min(before + 1, evening);
      const span = stopOffsets[after] - stopOffsets[before];
      const blend = !reducedMotion.matches && span > 0
        ? Math.max(0, Math.min(1, (y - stopOffsets[before]) / span)) : 0;
      const from = skyStops[before];
      const to = skyStops[after];
      for (const color of ["sky", "horizon"]) {
        paper.style.setProperty(`--${color}`, `color-mix(in srgb, ${from[color]}, ${to[color]} ${blend * 100}%)`);
      }
      const night = before === evening ? 1 : after === evening ? blend : 0;
      paintSun(
        doc.clientWidth * (from.x + (to.x - from.x) * blend) / 100,
        innerHeight * (from.y + (to.y - from.y) * blend) / 100,
        night,
      );
      main.style.setProperty("--night-opacity", .58 * night);

      const readingY = y + innerHeight * .29 - mapTop;
      let point = knots[before];
      let step = 0;
      if (!reducedMotion.matches) {
        // Find the point on the curved path at the reader's height.
        let low = 0;
        let high = mapLength;
        for (let i = 0; i < 17; i++) {
          const middle = (low + high) / 2;
          if (trail.getPointAtLength(middle).y < readingY) low = middle;
          else high = middle;
        }
        point = trail.getPointAtLength((low + high) / 2);
        step = Math.sin(point.y / 12) * .85;
      }
      traveller.setAttribute("x", point.x - travellerSize / 2 + step);
      traveller.setAttribute("y", point.y - travellerSize / 2 - Math.abs(step));
    }

    const dayLayout = new ResizeObserver(measureDay);
    dayLayout.observe(main);
    dayLayout.observe(document.querySelector(".site-top"));
    addEventListener("resize", measureDay);
    reducedMotion.addEventListener("change", paintDay);

    let queued = false;
    const onScroll = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; pick(); markTab(); paintDay(); }); } };
    addEventListener("scroll", onScroll, { passive: true });
    document.querySelector(".site-stops").addEventListener("toggle", onScroll);
    document.querySelector(".site-skip").addEventListener("focus", onScroll);
    addEventListener("resize", () => {
      for (const s of S) if ((innerWidth < 640) !== s.fig.isNarrow()) { s.fig.build(); if (s.current) s.fig.show(s.current); }
      S.forEach(steady);
      onScroll();
    });
    addEventListener("load", () => S.forEach(steady));
    S.forEach(s => s.fig.build());
    pick();
    S.forEach(steady);
    markTab();
    measureDay();
  }
}
