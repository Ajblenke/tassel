// Show all examples until enhancement runs, including in printed copies.
for (const group of document.querySelectorAll("[data-switch]")) {
  const buttons = [...group.querySelectorAll("button:not(.nodes button)")];
  const panels = [...group.querySelectorAll("[data-panel]")];
  const nodes = group.querySelectorAll(".nodes button");
  const seats = group.querySelector(".seats");
  if (seats) {
    group.querySelector(".auditorium").hidden = false;
    for (let i = 0; i < 100; i++) seats.append(document.createElement("i"));
  }
  function select(index) {
    buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
    panels.forEach((panel, i) => panel.hidden = i !== index);
    nodes.forEach((node, i) => node.setAttribute("aria-pressed", String(i === index)));
    if (seats) {
      const count = Number(buttons[index].dataset.count);
      [...seats.children].forEach((seat, i) => seat.classList.toggle("occupied", i < count));
      group.querySelector(".seat-key").textContent = count + " highlighted · Each seat represents 1%";
    }
  }
  function followLink() {
    const index = panels.findIndex(p => p.id === location.hash.slice(1));
    if (index >= 0) {
      select(index);
      group.scrollIntoView({block: "start"});
    }
  }
  buttons.forEach((button, i) => button.addEventListener("click", () => select(i)));
  nodes.forEach((button, i) => button.addEventListener("click", () => select(i)));
  // Arrow through related choices without taking them out of the tab order.
  for (const choices of [buttons, nodes]) {
    choices.forEach((button, i) => button.addEventListener("keydown", event => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
      const next = {ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1,
        ArrowUp: i - 1, Home: 0, End: choices.length - 1}[event.key];
      if (!Number.isInteger(next)) return;
      event.preventDefault();
      const index = (next + choices.length) % choices.length;
      select(index);
      choices[index].focus();
    }));
  }
  select(0);
  addEventListener("hashchange", followLink);
  followLink();
}
