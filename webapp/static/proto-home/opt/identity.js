const day = document.querySelector(".day");
const status = document.querySelector(".status");

day.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && day.open) {
    day.open = false;
    day.querySelector("summary").focus();
  }
});
day.querySelectorAll("a").forEach((link) => {
  link.addEventListener("click", () => { day.open = false; });
});
document.addEventListener("click", (event) => {
  if (!day.contains(event.target)) day.open = false;
});

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const command = document.getElementById(button.dataset.copy);
    try {
      await navigator.clipboard.writeText(command.value);
      status.textContent = "Command copied.";
      return;
    } catch {
      command.focus({ preventScroll: true });
      command.select();
      if (document.execCommand("copy")) {
        button.focus({ preventScroll: true });
        status.textContent = "Command copied.";
      } else {
        status.textContent = "Command selected. Press Ctrl+C or Command+C to copy.";
      }
    }
  });
});
