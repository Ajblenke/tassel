// Chapter navigation and deep links.
(() => {
  // The installed server also uses this page as the entrance to the local app.
  if (["127.0.0.1", "localhost"].includes(location.hostname) &&
      ["/", "/index.html"].includes(location.pathname)) {
    const launch = document.querySelector(".actions .try");
    launch.href = "demo";
    launch.textContent = "Open Tassel →";
  }
  // Open the relevant appendix when following a link to a result or example.
  function reveal() {
    const target = document.getElementById(location.hash.slice(1));
    if (!target) return;
    let parent = target.closest("details");
    while (parent) {
      parent.open = true;
      parent = parent.parentElement.closest("details");
    }
    target.scrollIntoView();
  }
  addEventListener("hashchange", reveal);
  reveal();

  // Include the full evidence in print and restore the reader's place afterwards.
  let closed = [];
  addEventListener("beforeprint", () => {
    closed = [...document.querySelectorAll("details:not([open])")];
    closed.forEach(detail => detail.open = true);
  });
  addEventListener("afterprint", () => {
    closed.forEach(detail => detail.open = false);
    closed = [];
  });

})();
