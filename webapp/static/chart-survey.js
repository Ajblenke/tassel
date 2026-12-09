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
    const svg = Tassel.plot(host, {
      ariaLabel: `${caption(panel)}. ${rows.map(row => `${row.label}, ${row.value}`).join("; ")}.`,
      height: rows.length * 52 + 16,
      marginTop: 16,
      marginBottom: 0,
      marginLeft: 6,
      marginRight: 8,
      x: { axis: null, domain: isStudy ? [0, 100] : name === "exam" ? [-127, 0] : [0, 127] },
      y: { axis: null, domain: rows.map(row => row.label) },
      marks: [
        isStudy
          ? Plot.ruleY(rows.filter(row => row.high !== undefined), {
              y: "label", x1: "low", x2: "high", strokeWidth: 8,
              stroke: row => color(row.id === name ? row : {}),
            })
          : Plot.barX(rows.filter(row => row.end !== undefined), {
              y: "label", x: "end", fill: color, insetTop: 16, insetBottom: 16,
            }),
        isStudy && Plot.dot(rows.filter(row => row.high === undefined), {
          x: "low", y: "label", r: 4, fill: row => color(row.id === name ? row : {}),
        }),
        Plot.text(rows, { y: "label", text: "label", frameAnchor: "left", dy: -15 }),
        Plot.text(rows, { y: "label", text: "value", frameAnchor: "right", dy: -15, fontWeight: 700 }),
      ].filter(Boolean),
    });

    // Keep the annotation on the reported exam drop, with the qualitative result above it.
    if (name === "exam" && window.rough) {
      const bar = svg.querySelector('[aria-label="bar"] rect');
      if (bar) {
        const { x, y, width, height } = bar.getBBox();
        Tassel.annotate(svg, { x: x + width / 2 - 18, y, width: 36, height }, "underline");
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
  new ResizeObserver(() => {
    const host = story.querySelector(".survey-panel:not([hidden]) .survey-plot:not([hidden])");
    if (host && host.clientWidth !== renderedWidth) show(scene);
  }).observe(story.querySelector(".chart-stage"));
})();
