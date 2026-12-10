(() => {
  const story = document.querySelector("#defenses .layer-story");
  if (!story || !window.Tassel) return;

  const figure = story.querySelector("figure");
  const rows = [...figure.querySelectorAll(".layer-row")];
  const table = document.querySelector("#defenses .layer-evidence table");

  Tassel.tableToggle(figure, table);
  Tassel.steps(story, ({ index }) => {
    const scrolling = story.classList.contains("is-scrolling");
    rows.forEach((row, position) => {
      if (scrolling && position === index) {
        row.setAttribute("aria-current", "step");
      } else {
        row.removeAttribute("aria-current");
      }
    });
  });
})();
