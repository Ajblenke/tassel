(() => {
  const story = document.querySelector("#why .survey-story");
  if (!story || !window.Tassel || !window.Plot || !window.d3 || !window.ResizeObserver) return;

  const panels = [...story.querySelectorAll(".survey-panel")];
  const grid = story.querySelector("#survey-grid");
  const people = d3.select(grid).selectAll("use");
  const reading = grid.querySelector(".survey-reading");
  const survey = {
    use: [57, "57%", "use AI for coursework at least weekly"],
    daily: [20, "1 in 5", "use AI every day"],
    worry: [70, "70%", "think more AI will harm critical thinking"],
    policy: [52, "52%", "say some classes have no clear AI policy"],
  };
  const scores = {
    practice: [
      { label: "Plain GPT-4", value: "+48%", end: 48 },
      { label: "Hint tutor", value: "+127%", end: 127, color: "--data-pass" },
    ],
    exam: [
      { label: "Plain GPT-4", value: "−17%", end: -17, color: "--data-fail" },
      { label: "Hint tutor", value: "About the same as no AI" },
    ],
  };
  const studyCaptions = {
    gap: "Models often spotted what the student did not know",
    lost: "Models still lost the student on 39% to 61% of turns",
    told: "Models lost the student on just 3% of turns when told what the student knew",
  };
  const study = [
    { id: "gap", label: "Spotted the gap", value: "79% to 89%", low: 79, high: 89, color: "--data-other" },
    { id: "lost", label: "Lost the student", value: "39% to 61%", low: 39, high: 61, color: "--data-fail" },
    { id: "told", label: "Lost the student when told", value: "3%", low: 3, color: "--data-pass" },
  ];

  for (const panel of panels) {
    Tassel.tableToggle(panel.querySelector("figure"), panel.querySelector("table"));
  }

  let scene;
  let renderedWidth;
  let renderedViewportHeight;
  const color = row => `var(${row.color || "--mark-context"})`;
  const caption = panel => panel.querySelector("figcaption").textContent;

  function renderPlot(panel, name) {
    const host = panel.querySelector(".survey-plot");
    const rows = scores[name] || study;
    const isStudy = rows === study;
    if (isStudy) panel.querySelector("figcaption").textContent = studyCaptions[name];
    host.hidden = false;
    panel.querySelector(".survey-static").hidden = true;
    renderedWidth = host.clientWidth;
    renderedViewportHeight = window.innerHeight;
    const compact = matchMedia("(max-width: 760px)").matches;

    // Fill the sticky stage: the viewport less the title, the table toggle, and the stage offset.
    const title = panel.querySelector("figcaption").offsetHeight;
    const height = compact
      ? Math.max(rows.length * 84, Math.round(renderedViewportHeight * .4))
      : Math.max(rows.length * 120, renderedViewportHeight - title - 150);
    const marginTop = compact ? 8 : 16;
    const marginBottom = compact ? 4 : 8;
    const band = (height - marginTop - marginBottom) / rows.length;
    const thickness = Math.round(Math.min(band * (compact ? .34 : .36), compact ? 30 : 96));
    const inset = (band - thickness) / 2;
    const textSize = compact ? 15 : Math.round(Math.min(24, Math.max(17, renderedWidth / 42)));
    const bigSize = compact ? 26 : Math.round(Math.min(isStudy ? 50 : 64, Math.max(32, renderedWidth / (isStudy ? 18 : 14))));
    // The style sheet sets the display face through this class: a font-family attribute loses to .chart text.
    const big = { className: "survey-big", fontSize: bigSize, fontWeight: 700 };
    const labelDy = -(thickness / 2 + textSize * .9);
    const fill = row => color(!isStudy || row.id === name ? row : {});
    // The step's own value takes its row's colour, in the darker text shade for pass.
    const valueColor = row => row.id !== name ? "var(--ink-muted)"
      : row.color === "--data-pass" ? "var(--label-pass)" : color(row);

    let marks;
    if (isStudy) {
      // Ranges on a 0 to 100 track; the step's own row takes its data colour, the rest stay grey.
      const ranges = rows.filter(row => row.high !== undefined);
      const point = rows.filter(row => row.high === undefined);
      marks = [
        Plot.ruleY(rows, { y: "label", x1: 0, x2: 100, stroke: "var(--mark-grid)", strokeWidth: 2 }),
        Plot.tickX(rows.flatMap(row => [{ ...row, at: 0 }, { ...row, at: 100 }]), {
          y: "label", x: "at", stroke: "var(--mark-grid)", strokeWidth: 2, insetTop: inset, insetBottom: inset,
        }),
        Plot.barX(ranges, { y: "label", x1: "low", x2: "high", fill, insetTop: inset, insetBottom: inset }),
        Plot.tickX(point, { y: "label", x: "low", stroke: fill, strokeWidth: compact ? 6 : 10, insetTop: inset, insetBottom: inset }),
        Plot.text(rows, { y: "label", text: "label", frameAnchor: "left", dy: labelDy, fontSize: textSize, fill: "var(--ink)" }),
        // Every value sits in one column just past the 100 end of its track, beside its own range.
        Plot.text(rows, { x: 100, y: "label", text: "value", textAnchor: "start", dx: 16, fill: valueColor, ...big }),
      ];
    } else {
      const bars = rows.filter(row => row.end !== undefined);
      const plain = rows.filter(row => row.end === undefined);
      // Practice and exam share one scale, from the exam drop to the hint tutor gain, with no AI at zero.
      const below = row => row.end < 0;
      marks = [
        Plot.ruleX([0], { stroke: "var(--ink-muted)", strokeWidth: 1.5 }),
        Plot.barX(bars, { y: "label", x1: 0, x2: "end", fill: color, insetTop: inset, insetBottom: inset }),
        // Plot takes textAnchor and dx as constants, so each side of zero gets its own mark.
        ...[[row => !below(row), "start", 1], [below, "end", -1]].flatMap(([side, textAnchor, sign]) => [
          Plot.text(rows.filter(side), {
            x: 0, y: "label", text: "label", fontSize: textSize, fill: "var(--ink)",
            dy: labelDy, textAnchor, dx: sign * 8,
          }),
          Plot.text(bars.filter(side), {
            x: "end", y: "label", text: "value", fill: "var(--ink)", ...big, textAnchor, dx: sign * 14,
          }),
        ]),
        Plot.text(plain, {
          x: 0, y: "label", text: "value", textAnchor: "start", dx: 14, fill: "var(--ink)",
          className: "survey-big", fontSize: Math.round(bigSize * .5), fontWeight: 700,
        }),
      ].filter(Boolean);
    }

    // Leave room beside the bars for the big value labels.
    const room = Math.round(bigSize * (compact ? 3.7 : 2.9));
    const svg = Tassel.plot(host, {
      ariaLabel: `${caption(panel)}. ${rows.map(row => `${row.label}, ${row.value}`).join("; ")}.`,
      height,
      style: { fontSize: `${textSize}px` },
      marginTop,
      marginBottom,
      marginLeft: isStudy ? 2 : room,
      marginRight: isStudy ? Math.round(bigSize * (compact ? 6 : 5.4)) : room,
      x: { axis: null, domain: isStudy ? [0, 100] : [-17, 127] },
      y: { axis: null, domain: rows.map(row => row.label), padding: 0 },
      marks,
    });

    // The theme's .chart text rule sets fill in CSS, which beats Plot's fill attribute; carry the colour over.
    for (const text of svg.querySelectorAll(".survey-big text")) {
      const fill = text.closest("[fill]")?.getAttribute("fill");
      if (fill) text.style.fill = fill;
    }

    // Keep the annotation on the reported exam drop.
    if (name === "exam" && window.rough) {
      const bar = svg.querySelector('[aria-label="bar"] rect');
      if (bar) {
        const { x, y, width, height: barHeight } = bar.getBBox();
        Tassel.annotate(svg, { x, y, width, height: barHeight }, "underline");
      }
    }
  }

  function show(name) {
    scene = name;
    const scrolling = story.classList.contains("is-scrolling");
    const active = name in survey ? "survey" : name in scores ? name : "study";
    for (const panel of panels) {
      panel.hidden = scrolling && panel.dataset.panel !== active;
      if (!scrolling && panel.dataset.panel !== "survey") {
        if (panel.dataset.panel === "study") {
          panel.querySelector("figcaption").textContent = studyCaptions.told;
        }
        panel.querySelector(".survey-plot").hidden = true;
        panel.querySelector(".survey-static").hidden = false;
      }
    }

    if (!scrolling || active === "survey") {
      const [count, value, label] = survey[scrolling ? name : "policy"];
      people.classed("is-focus", (_, index) => index < count);
      grid.dataset.reading = scrolling ? name : "policy";
      reading.querySelector("strong").textContent = value;
      reading.querySelector("span").textContent = label;
    } else {
      renderPlot(panels.find(panel => panel.dataset.panel === active), name);
    }
  }

  Tassel.steps(story, ({ element }) => show(element.dataset.scene));
  function resizePlot() {
    const host = story.querySelector(".survey-panel:not([hidden]) .survey-plot:not([hidden])");
    if (host && (host.clientWidth !== renderedWidth || window.innerHeight !== renderedViewportHeight)) {
      show(scene);
    }
  }
  new ResizeObserver(resizePlot).observe(story.querySelector(".chart-stage"));
  window.addEventListener("resize", resizePlot);
})();
