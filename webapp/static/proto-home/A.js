// PROTOTYPE A: grow the stat bars once, when the figure scrolls into view. Without JS the bars show at full length.
document.documentElement.classList.add("js");
document.addEventListener("DOMContentLoaded", () => {
  const s = document.querySelector(".stats");
  if (!s || !("IntersectionObserver" in window)) { s && s.classList.add("in"); return; }
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { s.classList.add("in"); io.disconnect(); } }, { threshold: .3 });
  io.observe(s);
});
