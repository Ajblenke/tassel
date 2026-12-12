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
  select(0);
  addEventListener("hashchange", followLink);
  followLink();
}
