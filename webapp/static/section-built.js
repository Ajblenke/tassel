(() => {
  const list = document.querySelector("#built .ex-enhanced .ex-tabs");
  if (!list) return;

  const tabs = [...list.querySelectorAll('[role="tab"]')];
  const narrow = matchMedia("(max-width: 760px)");

  // The shared examples use a vertical desktop list. This board uses a ledge.
  const orient = () => list.setAttribute("aria-orientation", "horizontal");
  narrow.addEventListener("change", orient);
  orient();

  list.addEventListener("keydown", event => {
    if (narrow.matches || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    const index = tabs.indexOf(event.target);
    if (index < 0) return;
    event.preventDefault();
    const direction = event.key === "ArrowRight" ? 1 : -1;
    const next = tabs[(index + direction + tabs.length) % tabs.length];
    next.click();
    next.focus({ preventScroll: true });
  });
})();
