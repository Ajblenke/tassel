// Enhance the results figures from the values already present in their HTML.
(() => {
  const color = row => `var(--data-${row.tone})`;
  const context = "var(--mark-context)";

  for (const story of document.querySelectorAll(".results-story")) {
    const figure = story.querySelector(".results-figure");
    const table = story.nextElementSibling.querySelector("table");
    Tassel.tableToggle(figure, table);

    const host = figure.querySelector(".results-plot");
    const metrics = [...figure.querySelectorAll(".results-metric")];
    const rows = host ? [...host.querySelectorAll(".results-bar")].map((row, index) => ({
      index,
      label: row.querySelector("span").textContent,
      value: row.querySelector("meter").value,
      total: row.querySelector("meter").max,
      display: row.querySelector("data").textContent,
      focus: row.dataset.focus,
      tone: row.dataset.tone,
    })) : [];
    let active;
    let lastWidth;

    function render() {
      for (const metric of metrics) {
        metric.classList.toggle("results-context", Boolean(active && metric.dataset.focus !== active));
      }
      if (!host) return;

      const width = host.clientWidth;
      if (!width) return;
      lastWidth = width;
      const max = Number(host.dataset.max);
      const length = host.hasAttribute("data-proportions") ? row => row.value / row.total : "value";
      const fill = row => !active || row.focus === active ? color(row) : context;
      const nonzero = rows.filter(row => row.value > 0);
      const zero = rows.filter(row => row.value === 0);
      const svg = Tassel.plot(host, {
        height: 46 * rows.length,
        marginLeft: 5,
        marginRight: 5,
        marginTop: 4,
        marginBottom: 4,
        x: { domain: [0, max], axis: null },
        y: { domain: rows.map(row => row.index), axis: null, padding: 0 },
        color: { type: "identity" },
        ariaLabel: rows.map(row => `${row.label}, ${row.display}`).join("; "),
        marks: [
          Plot.barX(nonzero, {
            x: length, y: "index", fill, insetTop: 24, insetBottom: 8,
          }),
          Plot.dot(zero, { x: 0, y: "index", dy: 8, r: 3, fill }),
          Plot.text(rows, {
            x: 0, y: "index", text: "label", textAnchor: "start", dy: -10,
          }),
          Plot.text(rows, {
            x: max, y: "index", text: "display", textAnchor: "end", dy: -10, fontWeight: 700,
          }),
        ],
      });

      const focused = nonzero.filter(row => row.focus === active);
      if (focused.length === 1) {
        const mark = svg.querySelectorAll('[aria-label="bar"] > rect')[nonzero.indexOf(focused[0])];
        if (mark) Tassel.annotate(svg, mark.getBBox(), "underline");
      }
    }

    Tassel.steps(story, ({ element }) => {
      active = story.classList.contains("is-scrolling") ? element.dataset.focus : undefined;
      render();
    });
    if (host && window.ResizeObserver) {
      const observer = new ResizeObserver(() => {
        if (host.clientWidth !== lastWidth) render();
      });
      observer.observe(host);
    }
  }
})();
