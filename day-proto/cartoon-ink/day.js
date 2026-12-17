const sections = [...document.querySelectorAll("main section")];
const scenes = [...document.querySelectorAll(".scene")];
const moments = [465, 540, 660, 780, 900, 1020, 1260];
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const clock = document.querySelector("time");
const hourHand = document.querySelector("#hour");
const minuteHand = document.querySelector("#minute");

let stops = [];
let frame = 0;
let previousMinute = -1;

function draw() {
  frame = 0;
  const position = scrollY;
  const last = stops.length - 1;
  let from = 0;
  while (from < last - 1 && position >= stops[from + 1]) from++;
  const progress = Math.max(0, Math.min(1,
    (position - stops[from]) / (stops[from + 1] - stops[from])));
  const blend = reducedMotion.matches ? Math.round(progress) : progress;
  scenes.forEach((scene, index) => {
    scene.style.opacity = index <= from ? 1 : index === from + 1 ? blend : 0;
  });

  const minutes = Math.round(moments[from] + (moments[from + 1] - moments[from]) * blend);
  if (minutes === previousMinute) return;
  previousMinute = minutes;
  const format = value => String(value).padStart(2, "0");
  const readout = format(Math.floor(minutes / 60)) + ":" + format(minutes % 60);
  clock.textContent = readout;
  clock.dateTime = readout;
  hourHand.style.transform = `rotate(${minutes / 2}deg)`;
  minuteHand.style.transform = `rotate(${minutes * 6}deg)`;
}

function schedule() {
  if (!frame) frame = requestAnimationFrame(draw);
}

function measure() {
  const maximum = document.documentElement.scrollHeight - innerHeight;
  stops = sections.map(section => Math.min(maximum, section.offsetTop));
  schedule();
}

addEventListener("scroll", schedule, { passive: true });
reducedMotion.addEventListener("change", schedule);
const layout = new ResizeObserver(measure);
sections.forEach(section => layout.observe(section));
measure();
