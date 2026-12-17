const install = document.querySelector("dialog.install-card");
document.querySelector(".install-trigger")?.addEventListener("click", () => install.showModal());
install?.addEventListener("click", event => {
  if (event.target !== install) return;
  const box = install.getBoundingClientRect();
  if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) install.close();
});

const dropdowns = [...document.querySelectorAll(".section-menu, .install-drop")];
for (const dropdown of dropdowns) {
  dropdown.addEventListener("toggle", () => {
    if (dropdown.open) dropdowns.forEach(other => { if (other !== dropdown) other.open = false; });
  });
}
document.addEventListener("click", event => {
  dropdowns.forEach(dropdown => { if (!dropdown.contains(event.target)) dropdown.open = false; });
});
document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  for (const dropdown of dropdowns.filter(item => item.open)) {
    dropdown.open = false;
    dropdown.querySelector("summary").focus();
  }
});

for (const button of document.querySelectorAll("[data-copy]")) {
  button.addEventListener("click", async () => {
    const code = button.closest(".command").querySelector("code");
    const status = button.closest(".install-card").querySelector(".copy-status");
    try {
      await navigator.clipboard.writeText(code.textContent);
      status.textContent = "Command copied.";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      const copied = document.execCommand("copy");
      if (copied) selection.removeAllRanges();
      status.textContent = copied ? "Command copied." : "Command selected. Press Ctrl+C or ⌘C.";
    }
  });
}

// The standalone picker and file preview can show the full write-up's demo stop.
if (location.protocol === "file:" || location.port === "8324") {
  document.querySelector("[data-demo]").href = "background-a.html#demo";
}
