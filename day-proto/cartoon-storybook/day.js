const chapters = [...document.querySelectorAll('.chapter')];
const scenes = [...document.querySelectorAll('.scene')];
const stage = document.querySelector('.stage');
const clock = document.querySelector('.clock time');
const [hourHand, minuteHand] = document.querySelectorAll('.dial i');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const minutes = chapters.map(chapter => Number(chapter.dataset.minute));
const colors = chapters.map(chapter =>
  chapter.dataset.color.slice(1).match(/../g).map(channel => parseInt(channel, 16))
);

let stops = [];
let openingHold = 0;
let frame = 0;
let lastMinute = -1;

function paint() {
  frame = 0;
  const y = scrollY;
  const next = stops.findIndex(stop => stop > y);
  const start = next === -1 ? stops.length - 1 : Math.max(0, next - 1);
  const end = Math.min(start + 1, stops.length - 1);
  const from = start === 0 ? openingHold : stops[start];
  const span = stops[end] - from;
  const progress = span ? Math.max(0, Math.min(1, (y - from) / span)) : 0;
  const blend = reducedMotion.matches ? Math.round(progress) : progress;
  // The incoming scene covers the outgoing scene in stack order.
  scenes.forEach((scene, index) => {
    scene.style.opacity = index === start ? 1 : index === end ? blend : 0;
  });
  const channels = colors[start].map((channel, index) =>
    Math.round(channel + (colors[end][index] - channel) * blend)
  );
  stage.style.backgroundColor = `rgb(${channels.join(',')})`;

  const minute = Math.round(minutes[start] + (minutes[end] - minutes[start]) * blend);
  if (minute === lastMinute) return;
  lastMinute = minute;
  const parts = [Math.floor(minute / 60), minute % 60];
  const label = parts.map(part => String(part).padStart(2, '0')).join(':');
  clock.textContent = label;
  clock.dateTime = label;
  hourHand.style.transform = `rotate(${minute / 2}deg)`;
  minuteHand.style.transform = `rotate(${parts[1] * 6}deg)`;
}

function schedule() {
  if (!frame) frame = requestAnimationFrame(paint);
}

function measure() {
  const viewport = document.documentElement.clientHeight;
  const bottom = document.documentElement.scrollHeight - viewport;
  openingHold = Math.max(0, chapters[0].offsetHeight - viewport);
  stops = chapters.map((chapter, index) => {
    if (index === 0) return 0;
    if (index === chapters.length - 1) return bottom;
    return Math.min(bottom, chapter.offsetTop + Math.max(0, (chapter.offsetHeight - viewport) / 2));
  });
  schedule();
}

addEventListener('scroll', schedule, { passive: true });
addEventListener('resize', measure);
reducedMotion.addEventListener('change', schedule);
new ResizeObserver(measure).observe(document.querySelector('main'));
measure();
