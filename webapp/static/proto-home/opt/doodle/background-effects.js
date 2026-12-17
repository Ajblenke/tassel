const sceneLines = {
  // Bus shelter, bench, sign and the first rays of sun.
  why: "M9 73q34 3 81-1M15 69l3-40 47-2 8 42M13 30l6-8 44-2 8 9M28 68l1-15 28-1 1 16M25 53l36-2M79 69l1-45m-6 0q-4-9 6-10 10 0 8 10zM28 13l-4-5m12 3V5m9 7 5-6",
  // First period: a chalkboard and a row of desks.
  built: "M15 17l68-1 1 35-68 2zM20 22l57-1 1 24-57 2zM31 38l8-11 8 10m5-2 15-1m-13 5 10-1M21 59l23-1 2 9-28 1zm1 9-1 9m22-10 2 9M56 59l24-1 2 9-28 1zm1 9-1 9m23-10 2 9",
  // A notebook of matrices and a pencil.
  how: "M10 23q19-6 37 3 17-10 37-7l5 43q-22-3-38 9-15-10-38-7zM47 27l4 43M23 35l-5 1 2 18 5-1m9-18 5-1 2 18-5 1m-9-13 2-1m-1 8 3-1M59 36l15-4m-14 12 15-4m-14 12 12-4M24 75l42-2 9 2-9 3-42 2z",
  // Study hall notice board with overlapping scraps.
  defenses: "M13 16l74-1 2 55-72 2zM18 20l64-1 2 47-63 1zM25 28l20-2 3 19-20 3zm29-4 22 5-5 19-22-4zM36 44l23 2-1 16-24-1zM31 33l9-1m-9 6 7-1m19-6 13 3m-14 3 8 2m-24 12 13 1",
  // Lab monitor with a hand-sketched plot.
  tests: "M15 18l68 1-2 43-67 1zM21 24l56 1-1 30-56 1zM43 63l-2 9m16-10 2 10M33 73l36-1M30 30l1 18 36-1m-34-2 10-8 10 4 13-12M13 77q39 2 75-1",
  // Library stacks with a ladder.
  future: "M14 12l65 1 1 60-66 1zM20 38l53-1m-51 26 50-1M26 36l-1-16 8-1 1 17m4 0 1-19 8 1-1 18m5 0 4-18 8 2-4 16M27 61l-2-18 9-1 2 19m7-1 1-15 9 1-1 14m8 1 1-18 8 1-2 17M64 76l17-39m-9 40 17-39m-17 21 7 1m-11 8 8 1m0-19 8 1",
  // Desk lamp, open book and a crescent over the window.
  demo: "M13 74q41 2 75-1M20 70l23-1M31 69l-6-28 17-16m-4 0 7-8 14 13-7 7zM39 41l-5 7m15-4-2 8m13-11 4 6M52 61q9-4 15 1 7-6 15-4l1 10q-9-2-16 2-7-4-15-1zM67 62v8M83 17q-11 8-19-5 0 17 14 14 5-2 5-9z",
};

const ns = "http://www.w3.org/2000/svg";
function svg(name, attributes) {
  const node = document.createElementNS(ns, name);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}
function sketch(id, attributes) {
  const picture = svg("svg", { viewBox: "0 0 100 83", ...attributes });
  picture.append(svg("path", { d: sceneLines[id], fill: "none", stroke: "currentColor",
    "stroke-width": 1.6, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  return picture;
}

const stops = Object.keys(sceneLines).map(id => document.getElementById(id));
if (document.body.matches(".background-a")) {
  const observer = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (isIntersecting) {
        target.classList.add("is-visible");
        observer.unobserve(target);
      }
    }
  }, { threshold: .12 });
  for (const stop of stops) {
    const scene = sketch(stop.id, { class: "margin-scene", "aria-hidden": "true", focusable: "false" });
    stop.prepend(scene);
    observer.observe(scene);
  }
}

if (document.body.matches(".background-c")) {
  const main = document.querySelector("main");
  const map = svg("svg", { class: "day-map", "aria-hidden": "true", focusable: "false" });
  const trail = svg("path", { class: "trail" });
  const landmarks = svg("g", {});
  const traveller = svg("image", { class: "traveller", href: "doodle/static/writeup-doodles.svg" });
  map.append(trail, landmarks, traveller);
  main.prepend(map);

  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let size;
  let top;
  let height;
  let knots = [];
  const sky = ["#fff5e2", "#fff0dc", "#fff8e9", "#f2f8fc", "#edf6fa",
    "#f5f1fa", "#faeced", "#ebe8f3"];

  function moveTraveller() {
    const y = Math.max(8, Math.min(height - 8, scrollY + innerHeight * .29 - top));
    if (reduced.matches) {
      const stop = knots.findLast(knot => knot.y <= y) || knots[0];
      placeTraveller(stop, 0);
      return;
    }
    const length = trail.getTotalLength();
    let lo = 0;
    let hi = length;
    // Sample by vertical reading position along the continuous path.
    for (let i = 0; i < 17; i++) {
      const mid = (lo + hi) / 2;
      if (trail.getPointAtLength(mid).y < y) lo = mid;
      else hi = mid;
    }
    placeTraveller(trail.getPointAtLength((lo + hi) / 2), Math.sin(y / 12) * 1.25);
  }

  function placeTraveller(point, step) {
    traveller.setAttribute("x", point.x - size / 2 + step);
    traveller.setAttribute("y", Math.max(0, point.y - size / 2 - Math.abs(step)));
  }

  function drawMap() {
    const narrow = innerWidth < 1120;
    const width = narrow ? 18 : Math.min(120, (innerWidth - 1080) / 2);
    const bounds = main.getBoundingClientRect();
    top = bounds.top + scrollY;
    height = main.offsetHeight;
    size = narrow ? 13 : 32;
    map.style.setProperty("--map-width", width + "px");
    map.setAttribute("height", height);
    traveller.setAttribute("width", size);
    traveller.setAttribute("height", size);
    landmarks.replaceChildren();
    knots = [{ x: width * .45, y: 18 }];
    stops.forEach((stop, index) => {
      const y = Math.min(height - 12, Math.round(stop.getBoundingClientRect().top - bounds.top + 52));
      const x = width * (narrow ? .5 : index % 2 ? .29 : .48);
      knots.push({ x, y });
      landmarks.append(svg("circle", { class: "map-pin", cx: x, cy: y, r: narrow ? 2.4 : 4 }));
      if (width >= 65) {
        landmarks.append(sketch(stop.id, { class: "map-scene", width: width - 14, height: (width - 14) * .83,
          x: 5, y: y + 14 }));
      }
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
    const colors = sky.map((color, index) => `${color} ${knots[index].y}px`);
    main.style.setProperty("--trail-sky", `linear-gradient(to bottom, ${colors.join(", ")})`);
    moveTraveller();
  }
  new ResizeObserver(drawMap).observe(main);
  addEventListener("resize", drawMap);
  reduced.addEventListener("change", moveTraveller);
  let pending = false;
  addEventListener("scroll", () => {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; moveTraveller(); });
  }, { passive: true });
  drawMap();
}
