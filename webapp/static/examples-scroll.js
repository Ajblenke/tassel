(() => {
  const examples = document.querySelector(".ex");
  const nav = examples.querySelector(".ex-tabs");
  const stage = examples.querySelector(".examples-stage");
  const links = [...nav.querySelectorAll("a")];
  const panels = links.map(link => document.getElementById(link.hash.slice(1)));
  const scenes = [...stage.querySelectorAll(".policy-scene")];
  const steps = panels.flatMap(panel => panel.matches(".policy-example")
    ? scenes.map(scene => ({ panel, scene }))
    : [{ panel }]);
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

  examples.style.setProperty("--examples-count", steps.length);
  examples.classList.remove("on");
  examples.classList.add("examples-scroll");

  let current = -1;
  let frame = 0;

  function scrollPosition() {
    const track = getComputedStyle(examples, "::after");
    return {
      start: scrollY + examples.getBoundingClientRect().top - parseFloat(getComputedStyle(nav).top),
      interval: parseFloat(track.height) / steps.length,
    };
  }

  function update() {
    frame = 0;
    const { start, interval } = scrollPosition();
    const index = Math.min(steps.length - 1, Math.max(0, Math.floor((scrollY - start) / interval)));
    if (index === current) return;
    current = index;
    const { panel, scene } = steps[index];
    const focused = document.activeElement;
    if (panels.some(candidate => candidate !== panel && candidate.contains(focused))) {
      links[panels.indexOf(panel)].focus({ preventScroll: true });
    }
    panels.forEach((candidate, i) => {
      const active = candidate === panel;
      candidate.classList.toggle("examples-current", active);
      candidate.inert = !active;
      if (active) links[i].setAttribute("aria-current", "step");
      else links[i].removeAttribute("aria-current");
    });
    scenes.forEach(candidate => {
      candidate.classList.toggle("examples-current", candidate === scene);
      candidate.inert = candidate !== scene;
    });
  }

  function scheduleUpdate() {
    if (!frame) frame = requestAnimationFrame(update);
  }

  function jump(index, behavior) {
    const { start, interval } = scrollPosition();
    window.scrollTo({ top: start + (index + .1) * interval, behavior });
  }

  links.forEach((link, i) => {
    link.addEventListener("click", event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      jump(steps.findIndex(step => step.panel === panels[i]), reducedMotion.matches ? "instant" : "smooth");
    });
  });

  new ResizeObserver(() => {
    examples.style.setProperty("--examples-nav-height", `${nav.offsetHeight}px`);
    scheduleUpdate();
  }).observe(nav);

  window.addEventListener("scroll", scheduleUpdate, { passive: true });
  window.addEventListener("resize", scheduleUpdate);
  update();

  const target = document.getElementById(location.hash.slice(1));
  const targetIndex = steps.findIndex(({ panel, scene }) => panel === target || scene === target);
  if (targetIndex >= 0) window.addEventListener("load", () => jump(targetIndex, "instant"), { once: true });
})();
