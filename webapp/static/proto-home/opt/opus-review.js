// Option pages (opus-review): step buttons stand in for the scroll steps.
// A .o-stage holds .o-steps buttons with data-step. Inside it:
//   [data-only="1 3"]  shown only at those steps
//   [data-from="2"]    shown from that step on (SVG parts fade in, HTML parts unhide)
//   [data-cur="2"]     gets .current at that step
//   .people[data-on="57,20,70,52"] 100 icons; the first N are .on at each step,
//     data-on2 "0,20,0,0" marks the first N of those as .on2, data-color "t,d,r,a" picks the colour.
{
  const NS = "http://www.w3.org/2000/svg";
  const COLORS = { t: "var(--teal)", d: "var(--teal-dark)", r: "var(--red)", a: "#9a6300", m: "#4f8f70" };
  const person = () => {
    const svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 20 24");
    svg.setAttribute("aria-hidden", "true");
    const g = document.createElementNS(NS, "g");
    g.setAttribute("class", "p");
    const head = document.createElementNS(NS, "circle");
    head.setAttribute("cx", "10"); head.setAttribute("cy", "6"); head.setAttribute("r", "4.6");
    const body = document.createElementNS(NS, "path");
    body.setAttribute("d", "M2 23v-4.5C2 14.4 5.6 12 10 12s8 2.4 8 6.5V23z");
    g.append(head, body); svg.append(g);
    return svg;
  };
  for (const grid of document.querySelectorAll(".people")) {
    for (let i = 0; i < 100; i++) grid.append(person());
  }
  const list = (el, name) => (el.dataset[name] || "").split(",").map(s => s.trim());

  for (const stage of document.querySelectorAll(".o-stage")) {
    const buttons = [...stage.querySelectorAll(".o-steps button")];
    const show = n => {
      buttons.forEach(b => b.setAttribute("aria-pressed", String(+b.dataset.step === n)));
      stage.querySelectorAll("[data-only]").forEach(el => { el.hidden = !el.dataset.only.split(" ").map(Number).includes(n); });
      stage.querySelectorAll("[data-from]").forEach(el => {
        const on = n >= +el.dataset.from;
        if (el instanceof SVGElement) el.classList.toggle("hide", !on); else el.hidden = !on;
      });
      stage.querySelectorAll("[data-fade-until]").forEach(el => el.classList.toggle("fade", n <= +el.dataset.fadeUntil));
      stage.querySelectorAll("[data-cur]").forEach(el => el.classList.toggle("current", el.dataset.cur.split(" ").map(Number).includes(n)));
      stage.querySelectorAll("[data-width]").forEach(el => { el.style.width = n >= +(el.dataset.from2 || 1) ? el.dataset.width + "%" : "0"; });
      for (const grid of stage.querySelectorAll(".people")) {
        const on = +list(grid, "on")[n - 1] || 0, on2 = +list(grid, "on2")[n - 1] || 0;
        grid.style.setProperty("--on", COLORS[list(grid, "color")[n - 1]] || COLORS.t);
        grid.querySelectorAll(".p").forEach((p, i) => { p.classList.toggle("on", i < on); p.classList.toggle("on2", i < on2); });
      }
      stage.dataset.step = n;
    };
    buttons.forEach(b => b.addEventListener("click", () => show(+b.dataset.step)));
    show(buttons.length ? 1 : 0);
  }
  document.querySelectorAll("[data-left]").forEach(el => { el.style.left = el.dataset.left + "%"; });
  // Widths set from data-width when no stage drives them.
  document.querySelectorAll(".static [data-width]").forEach(el => { el.style.width = el.dataset.width + "%"; });
}
