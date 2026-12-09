// The tables are also the data source for the scrolling figures.
(() => {
  const story = document.querySelector("#review-story");
  if (!story) return;

  const figure = story.querySelector("figure");
  const host = document.querySelector("#review-plot");
  const title = document.querySelector("#review-title");
  const caption = document.querySelector("#review-caption");
  const key = document.querySelector("#review-key");
  const finalCaption = caption.textContent;
  const context = "var(--mark-context)";
  const pass = "var(--data-pass)";
  const fail = "var(--data-fail)";
  const ink = "var(--ink)";

  const tables = ["questions", "failures", "runs"].map(name => document.querySelector(`#review-${name}`));
  for (const table of tables) Tassel.tableToggle(figure, table);

  function rows(table) {
    return Array.from(table.tBodies[0].rows, row => Array.from(row.cells, cell =>
      Array.from(cell.childNodes)
        .filter(node => node.nodeType === Node.TEXT_NODE)
        .map(node => node.textContent).join("").trim()));
  }

  const questions = rows(tables[0]).map(([id, first, second, review, next]) => ({
    id, first, second, review, missing: next === "Yes",
  }));
  const failures = rows(tables[1]).map(([name, count]) => ({name, count: Number(count)}));
  const runs = rows(tables[2]).map(([run, , luna, opus]) => ({
    run: run.replace(", ", " · "), luna, opus,
  }));
  const verdicts = {"Pass": "✓", "Partial": "◐", "Fail": "×", "Read, not graded": "○"};

  function grid(step, width, ariaLabel) {
    const reviewing = step === 2;
    const columns = reviewing ? 4 : width < 470 ? 6 : 11;
    const data = (reviewing ? questions.filter(q => q.review !== "Not reviewed") : questions)
      .map((q, i) => {
        const verdict = reviewing ? q.review : step === 0 ? q.first : q.second;
        const changed = q.first !== q.second;
        const focus = step === 0 ? verdict === "Pass" : reviewing ? q.missing : changed;
        return {
          ...q, col: i % columns, row: Math.floor(i / columns),
          changed: step === 1 && changed, verdict: verdicts[verdict],
          color: focus ? reviewing || verdict === "Fail" ? fail : pass : context,
        };
      });
    return Tassel.plot(host, {
      ariaLabel,
      height: (data.at(-1).row + 1) * 40 + 10,
      margin: 5,
      x: {type: "band", domain: d3.range(columns), axis: null, padding: 0.15},
      y: {type: "band", axis: null, padding: 0.15},
      marks: [
        Plot.cell(data, {x: "col", y: "row", fill: "color", fillOpacity: 0.16, stroke: "color", rx: 3}),
        Plot.dot(data.filter(q => q.changed), {
          x: "col", y: "row", r: 17, stroke: "color", strokeWidth: 1.5,
        }),
        Plot.text(data, {x: "col", y: "row", text: "id", dy: -6, fill: ink}),
        Plot.text(data, {x: "col", y: "row", text: "verdict", dy: 8, fill: ink}),
      ],
    });
  }

  function bars(ariaLabel) {
    const svg = Tassel.plot(host, {
      ariaLabel, height: 320, marginLeft: 4, marginRight: 26, marginTop: 6, marginBottom: 4,
      x: {axis: null, domain: [0, failures[0].count]},
      y: {axis: null, domain: failures.map(d => d.name)},
      marks: [
        Plot.barX(failures, {
          x: "count", y: "name", insetTop: 22, insetBottom: 5,
          fill: (_, i) => i === 0 ? fail : context,
        }),
        Plot.text(failures, {x: 0, y: "name", dy: -9, text: "name", textAnchor: "start", fill: ink}),
        Plot.text(failures, {
          x: "count", y: "name", dx: 6, dy: 8, text: "count", textAnchor: "start", fill: ink,
        }),
      ],
    });
    const first = svg.querySelector('[aria-label="bar"] rect');
    if (first) Tassel.annotate(svg, first.getBBox(), "underline");
    return svg;
  }

  function scores(ariaLabel) {
    const judges = [
      {key: "luna", color: context, offset: 0},
      {key: "opus", color: pass, offset: 15},
    ];
    const points = runs.flatMap(run => judges.flatMap(judge =>
      run[judge.key] === "—" ? [] : [{
        ...judge, run: run.run, score: parseInt(run[judge.key], 10), label: run[judge.key],
      }]));
    return Tassel.plot(host, {
      ariaLabel, height: 286, marginLeft: 4, marginRight: 57, marginTop: 4, marginBottom: 7,
      x: {axis: null, domain: [0, Math.max(...points.map(point => point.score))]},
      y: {axis: null, domain: runs.map(run => run.run)},
      marks: [
        Plot.text(runs, {x: 0, y: "run", dy: -13, text: "run", textAnchor: "start", fill: ink}),
        ...judges.flatMap(judge => {
          const series = points.filter(p => p.key === judge.key);
          return [
            Plot.dot(series, {x: "score", y: "run", dy: judge.offset, r: 4, fill: judge.color}),
            Plot.text(series, {
              x: "score", y: "run", text: "label", dx: 8, dy: judge.offset, textAnchor: "start", fill: ink,
            }),
          ];
        }),
      ],
    });
  }

  const scenes = [
    ["Run 1 · 2026-12-04", "20 of 33 passed.", "GPT-5.6 Luna judge · ✓ Pass · × Fail"],
    ["Run 2 · 2026-12-05", "20 of 33 passed, and four questions changed result.", "GPT-5.6 Luna judge · ✓ Pass · × Fail · Circles show changed results"],
    ["Our review · 2026-12-05", "8 of 16 reviewed answers had no next step.", "✓ Pass · ◐ Partial · × Fail · ○ Read, not graded · Red tiles had no next step"],
    ["Failure types · 2026-12-05", "No next step for the student was the most common failure type.", ""],
    ["Scores over runs", finalCaption, "GPT-5.6 Luna above · Claude Opus 5.5 below"],
  ];

  let activeStep;
  let lastWidth;
  function render(index) {
    const width = host.clientWidth;
    if (index === activeStep && width === lastWidth) return;
    activeStep = index;
    lastWidth = width;
    const [heading, result, legend] = scenes[index];
    title.textContent = heading;
    caption.textContent = result;
    key.textContent = legend;
    key.hidden = !legend;
    if (index < 3) grid(index, width, result);
    else if (index === 3) bars(result);
    else scores(result);
  }

  Tassel.steps(story, ({index}) => render(index));
  if (window.ResizeObserver) {
    new ResizeObserver(() => {
      if (host.clientWidth !== lastWidth) requestAnimationFrame(() => render(activeStep));
    }).observe(host);
  }
})();
