(() => {
  const story = document.querySelector("#built .ex-enhanced");
  if (!story) return;

  const stage = story.querySelector(".built-stage");
  const bar = story.querySelector(".built-app-bar");
  const stageScenes = story.querySelector(".built-scenes");
  const gallery = story.querySelector(".built-features");
  const galleryScreens = story.querySelector(".examples-stage");
  const steps = [...story.querySelectorAll("[data-built-scene]")];
  const panels = [...galleryScreens.querySelectorAll(".ex-p")];
  const descriptions = story.querySelector(".built-feature-copy");
  const courseLabel = bar.querySelector(".built-course");
  const viewLabel = bar.querySelector(".built-view");
  const narrow = matchMedia("(max-width: 760px)");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const galleryLabels = [
    ["MATH 221", "To Do"], ["MATH 221", "Chat"], ["MATH 221 / DATA 305", "AI policy"],
    ["DATA 305", "Chat"], ["MATH 221", "Files"], ["DATA 305 / MATH 221", "Homework"],
  ];

  // A scene built from chats already on the page; later chats add their turns to the first one.
  function reuseMock(name, course, selectors, focus) {
    const scene = document.createElement("div");
    scene.className = "built-scene";
    Object.assign(scene.dataset, { scene: name, course, view: "Chat" });
    const [first, ...rest] = selectors.map(selector => story.querySelector(selector).cloneNode(true));
    rest.forEach(mock => first.append(...mock.querySelectorAll(":scope > .turn")));
    first.removeAttribute("aria-label");
    first.querySelectorAll(focus).forEach(item => item.classList.add("built-focus"));
    scene.append(first);
    stageScenes.append(scene);
  }

  reuseMock("sources", "DATA 305", ["#ex-p4 .mock"], ".srcs");
  reuseMock("next", "MATH 221", ["#ex-p2 .mock", "#ex-p6 .homework-alt .mock"], ".nexts");

  const scenes = new Map([...stageScenes.children].map(scene => [scene.dataset.scene, scene]));
  const copy = panels.map(panel => {
    const description = panel.querySelector(".ex-text");
    description.id = panel.id + "-description";
    panel.setAttribute("aria-describedby", description.id);
    descriptions.append(description);
    return description;
  });

  let activeScene;
  let scrollFrame = 0;
  let fitFrame = 0;

  // Size the visible pane's text so its content fills the frame's height without scrolling.
  function fit() {
    fitFrame = 0;
    const pane = activeScene === "gallery" ? galleryScreens : stageScenes;
    if (pane.hidden || !pane.clientHeight) return;
    pane.style.setProperty("--air", "1");
    let low = 11;
    let high = narrow.matches ? 17 : 24;
    const cap = high;
    for (let i = 0; i < 9; i++) {
      const size = (low + high) / 2;
      pane.style.fontSize = size + "px";
      if (pane.scrollHeight <= pane.clientHeight + 1) low = size; else high = size;
    }
    pane.style.fontSize = Math.floor(low * 100) / 100 + "px";
    // A short screen that still has room at the largest size gets more space between its rows.
    let air = 1;
    let most = 3;
    if (pane.scrollHeight <= pane.clientHeight + 1 && low > cap - .5) {
      for (let i = 0; i < 7; i++) {
        const value = (air + most) / 2;
        pane.style.setProperty("--air", value);
        if (pane.scrollHeight <= pane.clientHeight + 1) air = value; else most = value;
      }
    }
    pane.style.setProperty("--air", Math.floor(air * 1000) / 1000);
  }

  function scheduleFit() {
    if (!fitFrame) fitFrame = requestAnimationFrame(fit);
  }

  const side = story.querySelector(".built-side");
  const composer = story.querySelector(".built-composer");

  // The bar names the class and view on screen, and the side list and message box follow them.
  function setBar(course, view) {
    courseLabel.textContent = course;
    viewLabel.textContent = view;
    side.querySelectorAll("[data-course]").forEach(item => {
      item.classList.toggle("built-on", course.includes(item.dataset.course));
    });
    side.querySelectorAll("[data-view]").forEach(item => {
      item.classList.toggle("built-on", view === item.dataset.view);
    });
    composer.hidden = view !== "Chat";
  }

  function syncGallery() {
    const index = panels.findIndex(panel => panel.classList.contains("ex-active"));
    copy.forEach((description, i) => { description.hidden = i !== index; });
    if (activeScene === "gallery" && index !== -1) setBar(...galleryLabels[index]);
    scheduleFit();
  }

  function show(name) {
    if (name === activeScene) return;
    activeScene = name;
    const inGallery = name === "gallery";
    story.classList.toggle("built-in-gallery", inGallery);
    galleryScreens.hidden = !inGallery;
    stageScenes.hidden = inGallery;
    steps.forEach(step => step.classList.toggle("built-active", step.dataset.builtScene === name));
    if (inGallery) {
      syncGallery();
      return;
    }
    scenes.forEach((scene, id) => { scene.hidden = id !== name; });
    const { course, view } = scenes.get(name).dataset;
    setBar(course, view);
    scheduleFit();
  }

  function syncScroll() {
    scrollFrame = 0;
    const line = narrow.matches ? Math.max(innerHeight * .58, stage.offsetHeight + 35) : innerHeight * .54;
    if (gallery.getBoundingClientRect().top <= line || gallery.contains(document.activeElement) ||
        galleryScreens.contains(document.activeElement)) {
      show("gallery");
    } else {
      const step = steps.findLast(item => item.getBoundingClientRect().top <= line) ?? steps[0];
      show(step.dataset.builtScene);
    }
  }

  function scheduleScroll() {
    if (!scrollFrame) scrollFrame = requestAnimationFrame(syncScroll);
  }

  const check = stageScenes.querySelector('input[type="checkbox"]');
  const status = stageScenes.querySelector(".built-check-status");
  check.addEventListener("change", () => {
    status.textContent = check.checked ? "Checked off. Next is the final exam on Dec 15." :
      "Problem set 10 is back on the To Do list.";
  });

  const observer = new MutationObserver(syncGallery);
  panels.forEach(panel => observer.observe(panel, { attributes: true, attributeFilter: ["class"] }));
  story.addEventListener("focusin", scheduleScroll);
  story.addEventListener("focusout", scheduleScroll);
  addEventListener("scroll", scheduleScroll, { passive: true });
  addEventListener("resize", () => { scheduleScroll(); scheduleFit(); });
  stage.querySelectorAll("details").forEach(item => item.addEventListener("toggle", scheduleFit));
  document.fonts?.ready.then(scheduleFit);
  motion.addEventListener("change", scheduleScroll);
  bar.hidden = false;
  side.hidden = false;
  story.classList.add("built-ready");
  syncGallery();
  syncScroll();
})();
