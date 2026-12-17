# Tassel write-up style: clean charts in an enchanted forest

Every Codex worker on the write-up builds from this file and from `theme.css`.
If your part needs a rule that is not here, do not invent one: stop and report the question to the orchestrator with `hc send t8s`.
Joseph decides open questions, not the workers.

## The idea in one line

The charts are the subject, clean and modern; the forest is the light and the edges around them.

## Joseph's decisions so far

- Reading first: the forest is small touches only and never makes text harder to read.
- The background light changes through the day: dawn, day, evening, night.
- The text shares the background: no card, board, or box around prose.
- The charts carry the story and get the emphasis; the text walks the reader through them.
- The griffin appears only at a few stops, small, derpy, and cute; never inside a chart.
- The page ends in a night sky with Tassel asleep under its constellation.
- Pencil and marker drawing for illustration; clean flat marks for data.
- Every stop has its own light: dawn, morning, day, noon, afternoon, evening, night.
- The hero forest is strong at the edges and the top, with a calm area behind the text (2026-12-09).
- Fill the screen: no screen that is mostly empty (2026-12-09). For 07:45 Joseph chose a big sticky chart (about 60% of the width) with a side text column and steps about half a viewport apart, very large numbers, and small forest touches in the far margins. Each later section is decided with Joseph one at a time.

## Files

| File | What it holds | Who edits it |
| --- | --- | --- |
| `theme.css` | design tokens: section light, type, data colours, base chart look | the orchestrator only; ask for a change |
| `STYLE.md` | these rules | the orchestrator; the frame worker adds the Helpers section |
| `charts.js` | shared chart helpers on Plot, D3, Scrollama, and Rough.js | the frame worker |
| `vendor/` | pinned d3 7.9.0, Plot 0.6.17, Scrollama 3.2.0, Rough.js 4.6.6 | nobody; see `vendor/LICENSES.md` |
| `KIT.md`, `forest.css` | forest touches and griffin poses | reuse; do not change |

Load order in `writeup.html`: `theme.css` before the other style sheets, the vendor scripts with `defer` before `charts.js`, and each chart script after `charts.js`.

## Sections

- Each stop is one full-width band, edge to edge, with `data-sky`: hero and 07:45 `dawn`, 09:00 `morning`, 11:00 `day`, 13:00 `noon`, 15:00 `afternoon`, 17:00 `evening`, 21:00 `night`.
- Joseph decided (2026-12-09): every stop gets its own tint, so the light moves through the day.
- Bands blend into each other with a gradient of about 20vh at the join; no hard line, no beige gap.
- Prose sits on the band in a column no wider than `var(--measure)`, in `var(--ink)`.
- Where a forest touch sits close to text, keep at least 1.5rem between them, or give the text a soft local tint of its sky colour; never a bordered box.
- Objects of a place (the chalkboard, the cork board, the laptop) may stay where they show an app screen or a mockup; they are not containers for prose.

## Charts

- The sticky chart pattern: the chart sticks in view while short text steps scroll beside it on wide screens, and over it on phones; Scrollama fires the steps.
- Each step changes one thing: highlights a mark, adds a series, or moves a label.
- One focus per step, in its data colour or `var(--focus)`; every other mark is `var(--mark-context)`.
- Data colours keep one meaning on the whole page: `--data-design`, `--data-heldout`, `--data-pass`, `--data-fail`, `--data-other`.
- Flat marks, thin axes, light grid lines or none, no border or background box around a chart, no 3D, no shadows on marks.
- Text in charts uses `var(--font-text)`; big numbers use `var(--font-display)`.
- Label values directly on the marks where they fit; use a legend only when direct labels do not fit.
- Every number in a chart comes from the page text or its source doc, unchanged. Do not round, re-compute, or add numbers.
- Every chart has a text alternative: an `aria-label` or a caption that states the main result, and a "Show as a table" toggle with the full numbers.
- Without JavaScript, or with reduced motion, the reader sees the final state of the chart and all its text.

## Fantasy on charts

- Allowed: a hand-drawn arrow, circle, or underline from Rough.js in `var(--annotate)`, at most one per step, pointing at the focus; a short handwritten-style note next to it.
- Not allowed: sketchy marks for data, textures in bars, forest drawings inside the plot area, the griffin in a chart.

## Accessibility and checks

- Body text 4.5:1 on its sky; data marks 3:1; the tokens in `theme.css` already pass on their own sky.
- No horizontal overflow at 1600 px or 390 px wide.
- The local app sends `style-src 'self'`: inline `<style>` elements and `style="..."` attributes are blocked there; set styles through classes in a style sheet or through `element.style` in JavaScript, and check that Plot's own inline style element is not needed.
- Build with `UV_CACHE_DIR=.uv-cache uv run python scripts/build_site.py`; `.venv/bin/pytest -q` must pass.

## Helpers

### `Tassel.plot(el, options)`

Pass Observable Plot options and mount the result in a dedicated element inside a sky band.
The helper uses the host width, ink, type, and data colours and returns the mounted SVG or figure.
Use the CSS colour variables on individual marks when the series need a specific semantic assignment.

```js
const host = document.querySelector("#plot-host");
const marks = [Plot.dot(data, {x: "date", y: "score", fill: "var(--data-design)"})];
Tassel.plot(host, {marks, ariaLabel: mainResult});
```

### `Tassel.steps(container, onStep)`

A `.chart-story` contains a `.chart-stage` and `.chart-steps` with one `.chart-step` per reading.
On phones, wrap each step's prose in `.box` for the soft sky tint as the prose crosses the chart.
Keep the final figure and its text in the HTML for readers with scripts disabled.
The helper activates sticky scrolling with Scrollama or calls the final step with reduced motion or missing scroll support.
It returns a cleanup function.

```js
const story = document.querySelector(".chart-story");
const show = ({index}) => renderStep(index);
const stop = Tassel.steps(story, show);
```

### `Tassel.annotate(svg, target, kind)`

Pass a bounding rectangle in the outer SVG's coordinates and choose `"arrow"`, `"circle"`, or `"underline"`.
The helper replaces the previous annotation and returns the new SVG group.

```js
const svg = document.querySelector("#plot-host svg");
const target = svg.querySelector(".focus-mark").getBBox();
Tassel.annotate(svg, target, "circle");
```

### `Tassel.tableToggle(figure, table)`

Keep the full table in the HTML so it works with scripts disabled.
Use native `<details>` with a `Show as a table` summary if the toggle should also work without scripts.
The helper styles the existing toggle or wraps a standalone table in a new toggle just after the figure.

```js
const figure = document.querySelector("#results-figure");
const table = document.querySelector("#results-data");
Tassel.tableToggle(figure, table);
```
