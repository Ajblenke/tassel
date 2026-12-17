const install = document.getElementById("install");
if (install) {
  const status = install.querySelector("#install-status");
  for (const button of install.querySelectorAll("[data-copy]")) {
    const command = document.getElementById(button.dataset.copy);
    button.addEventListener("click", async () => {
      status.textContent = "";
      try {
        await navigator.clipboard.writeText(command.value);
      } catch {
        command.focus({ preventScroll: true });
        command.select();
        if (!document.execCommand("copy")) {
          status.textContent = "Command selected. Copy it with your keyboard.";
          return;
        }
        command.setSelectionRange(0, 0);
        button.focus({ preventScroll: true });
      }
      status.textContent = "Command copied.";
    });
    button.disabled = false;
  }
}
