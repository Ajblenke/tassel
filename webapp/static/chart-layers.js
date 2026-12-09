(() => {
  const story = document.querySelector("#defenses .layer-story");
  if (!story || !window.Tassel) return;

  const figure = story.querySelector("figure");
  const diagram = figure.querySelector(".layer-diagram");
  const rail = diagram.querySelector(".layer-rail");
  const rows = [...diagram.querySelectorAll(".layer-row")];
  const table = document.querySelector("#defenses .layer-table table");
  let focused = -1;

  function drawRail() {
    if (!window.Plot || !window.d3) return;

    const height = diagram.clientHeight;
    if (!height) return;

    const nodes = rows.map((row, index) => ({
      y: row.offsetTop + row.offsetHeight / 2,
      color: index === focused ? "var(--focus)" : "var(--mark-context)",
    }));
    const svg = Tassel.plot(rail, {
      height,
      margin: 0,
      x: { axis: null, domain: [0, 2] },
      y: { axis: null, domain: [height, 0] },
      color: { type: "identity" },
      marks: [
        Plot.ruleX([1], { stroke: "var(--mark-context)" }),
        Plot.dot(nodes, { x: 1, y: "y", fill: "color", r: 3.5 }),
      ],
    });

    const dot = d3.select(svg).selectAll("circle").nodes()[focused];
    if (dot && window.rough) Tassel.annotate(svg, dot.getBBox(), "circle");
  }

  Tassel.tableToggle(figure, table);
  Tassel.steps(story, ({ index }) => {
    focused = story.classList.contains("is-scrolling") ? index : -1;
    rows.forEach((row, position) => {
      row.classList.toggle("is-focus", position === focused);
      row.classList.toggle("is-muted", focused !== -1 && position !== focused);
    });
    drawRail();
  });

  if (window.ResizeObserver) new ResizeObserver(drawRail).observe(diagram);
})();
