// 09:00 First class (#built): one frame for every tab's app screen, and type that fills it.
// On wide screens the frame takes most of the viewport height, every panel shares it, and each screen gets the largest
// font size at which its content still fits, so a short To Do list and a long chat both fill the same frame.
(() => {
  const ex = document.querySelector("#built .ex");
  const stage = ex && ex.querySelector(".examples-stage");
  if (!stage) return;
  const panels = [...stage.querySelectorAll(":scope > .ex-p")];
  const screens = panels.map(panel => panel.lastElementChild);
  const wide = matchMedia("(min-width: 761px)");
  const MIN = 13;
  const MAX = 32;
  const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
  const overflow = screen => screen.scrollHeight - screen.clientHeight;

  function reset() {
    stage.classList.remove("is-fitted");
    stage.style.height = "";
    screens.forEach(screen => { screen.style.fontSize = ""; });
  }

  function fit() {
    if (!wide.matches || !ex.classList.contains("ex-enhanced")) return reset();
    stage.classList.add("is-fitted");
    let height = Math.min(48 * rem(), Math.max(32 * rem(), innerHeight * 0.8));
    stage.style.height = `${height}px`;
    screens.forEach(screen => { screen.style.fontSize = `${MIN}px`; });
    const extra = Math.max(0, ...screens.map(overflow));
    if (extra > 1) {
      height += extra;
      stage.style.height = `${height}px`;
    }
    screens.forEach(screen => {
      let low = MIN;
      let high = MAX;
      while (high - low > 0.25) {
        const mid = (low + high) / 2;
        screen.style.fontSize = `${mid}px`;
        if (overflow(screen) > 1) high = mid;
        else low = mid;
      }
      screen.style.fontSize = `${low}px`;
    });
  }

  let frame = 0;
  const schedule = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(fit);
  };
  addEventListener("resize", schedule);
  wide.addEventListener("change", schedule);
  stage.addEventListener("toggle", schedule, true);
  if (document.fonts) document.fonts.ready.then(schedule);
  fit();
})();
