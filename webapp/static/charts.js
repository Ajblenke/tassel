// Shared helpers for the write-up's vendored chart libraries.
window.Tassel = (() => {
  function plot(el, options) {
    const theme = getComputedStyle(el);
    const token = name => theme.getPropertyValue(name).trim();
    const chart = Plot.plot({
      width: el.clientWidth || undefined,
      ...options,
      color: {
        range: ["design", "heldout", "pass", "fail", "other"].map(name => token(`--data-${name}`)),
        ...options.color,
      },
      style: {
        color: token("--ink"),
        fontFamily: token("--font-text"),
        fontSize: token("--chart-font-size"),
        background: "none",
        ...options.style,
      },
    });
    // Plot emits scoped default styles. The theme and SVG attributes supply those styles.
    for (const style of chart.querySelectorAll("style")) style.remove();
    el.classList.add("chart");
    el.replaceChildren(chart);
    return chart;
  }

  function steps(container, onStep) {
    const items = [...container.querySelectorAll(".chart-step")];
    if (!items.length) return () => {};

    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const last = items.length - 1;
    let scroller;

    function show({ element, index, direction }) {
      for (const item of items) item.classList.toggle("current", item === element);
      onStep({ element, index, direction });
    }

    function stop() {
      scroller?.destroy();
      scroller = undefined;
      container.classList.remove("is-scrolling");
    }

    function setup() {
      stop();
      if (motion.matches || !window.scrollama || !window.IntersectionObserver || !window.ResizeObserver) {
        show({ element: items[last], index: last, direction: "down" });
        return;
      }

      container.classList.add("is-scrolling");
      const offset = 0.6;
      const index = Math.max(0, items.findLastIndex(item => item.getBoundingClientRect().top <= innerHeight * offset));
      show({ element: items[index], index, direction: "down" });
      scroller = window.scrollama().setup({ step: items, offset }).onStepEnter(show);
    }

    setup();
    motion.addEventListener("change", setup);
    return () => {
      motion.removeEventListener("change", setup);
      stop();
    };
  }

  function annotate(svg, { x, y, width, height }, kind) {
    svg.querySelector(".chart-annotation")?.remove();
    const pen = rough.svg(svg);
    const ink = getComputedStyle(svg).getPropertyValue("--annotate").trim();
    const options = { stroke: ink, strokeWidth: 1.5, seed: 1 };
    const center = x + width / 2;
    const bottom = y + height;
    let drawing;

    switch (kind) {
      case "circle":
        drawing = pen.ellipse(center, y + height / 2, width + 12, height + 12, options);
        break;
      case "underline":
        drawing = pen.line(x, bottom + 4, x + width, bottom + 4, options);
        break;
      case "arrow":
        drawing = pen.path(
          `M ${center - 22},${y - 22} L ${center},${y - 4} m -10,-2 l 10,2 l -4,-9`,
          options,
        );
        break;
      default:
        throw new RangeError(`Unknown chart annotation: ${kind}`);
    }

    drawing.classList.add("chart-annotation");
    drawing.setAttribute("aria-hidden", "true");
    svg.append(drawing);
    return drawing;
  }

  function tableToggle(figure, table) {
    let details = table.closest("details");
    if (!details) {
      details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "Show as a table";
      details.append(summary, table);
      figure.after(details);
    }
    details.querySelector("summary").classList.add("chart-table-toggle");
    return details;
  }

  return { plot, steps, annotate, tableToggle };
})();
