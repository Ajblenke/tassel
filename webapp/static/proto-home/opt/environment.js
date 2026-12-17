const scenes = [...document.querySelectorAll(".environment img")];
const stops = [...document.querySelectorAll("main > .chapter:not(#start)")];
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
const wideScreen = matchMedia("(min-width: 761px)");
let frame = 0;

function paintEnvironment() {
  frame = 0;
  if (!wideScreen.matches) return;

  // The scene settles as its chapter header reaches the reading area.
  const readingLine = Math.min(innerHeight * .23, 180);
  const fadeDistance = Math.min(innerHeight * .29, 240);
  const positions = stops.map(stop => stop.getBoundingClientRect().top);
  const current = Math.max(0, positions.findLastIndex(top => top <= readingLine));
  const next = current + 1;
  const progress = next < scenes.length && !reducedMotion.matches
    ? Math.max(0, Math.min(1, 1 - (positions[next] - readingLine) / fadeDistance))
    : 0;
  const blend = progress * progress * (3 - 2 * progress);

  scenes.forEach((scene, index) => {
    scene.style.opacity = index === current ? 1 : index === next ? blend : 0;
  });
}

function queueEnvironment() {
  if (!frame) frame = requestAnimationFrame(paintEnvironment);
}

addEventListener("scroll", queueEnvironment, { passive: true });
addEventListener("resize", queueEnvironment);
addEventListener("load", queueEnvironment);
reducedMotion.addEventListener("change", queueEnvironment);
const layout = new ResizeObserver(queueEnvironment);
layout.observe(document.querySelector("main"));
stops.forEach(stop => layout.observe(stop));
paintEnvironment();

const options = [...document.querySelectorAll(".environment-switch a")];
const currentOption = options.findIndex(option => option.hasAttribute("aria-current"));

function keepChapter(link) {
  const readingLine = Math.min(innerHeight * .23, 180);
  const current = [document.querySelector("#start"), ...stops]
    .findLast(stop => stop.getBoundingClientRect().top <= readingLine);
  link.hash = current && current.id !== "start" ? current.id : "";
}

options.forEach(option => option.addEventListener("click", () => keepChapter(option)));

addEventListener("keydown", event => {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey ||
      event.shiftKey || event.target.closest?.("input, textarea, select, button, [contenteditable], .tbl")) return;

  const direction = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
  if (!direction) return;
  event.preventDefault();
  options[(currentOption + direction + options.length) % options.length].click();
});
