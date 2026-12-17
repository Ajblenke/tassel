// Browser driver for capture.py. Every screenshot comes from the live URL.
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const assert = require("node:assert/strict");

const live = "http://127.0.0.1:8325/";
const output = process.argv[2];
const cache = path.join(os.homedir(), ".npm", "_npx");

function loadPlaywright() {
  if (process.env.PLAYWRIGHT_MODULE) return require(process.env.PLAYWRIGHT_MODULE);
  try {
    return require("playwright");
  } catch (error) {
    if (error.code !== "MODULE_NOT_FOUND") throw error;
    for (const folder of fs.existsSync(cache) ? fs.readdirSync(cache) : []) {
      const modulePath = path.join(cache, folder, "node_modules", "playwright");
      if (fs.existsSync(modulePath)) return require(modulePath);
    }
    throw new Error("Install Playwright or set PLAYWRIGHT_MODULE to its path.");
  }
}

function chromiumPath(chromium) {
  if (process.env.CHROMIUM_PATH) return process.env.CHROMIUM_PATH;
  const installed = path.join(os.homedir(), ".cache", "ms-playwright");
  const shells = fs.existsSync(installed) ? fs.readdirSync(installed) : [];
  for (const folder of shells.filter(name => name.startsWith("chromium_headless_shell-")).sort().reverse()) {
    const executable = path.join(installed, folder, "chrome-headless-shell-linux64", "chrome-headless-shell");
    if (fs.existsSync(executable)) return executable;
  }
  return chromium.executablePath();
}

const labels = {
  use: "Weekly AI use", daily: "Daily AI use", worry: "Critical thinking",
  policy: "Unclear course policies",
};

async function inventory(page) {
  return page.evaluate(labels => {
    const targets = [];
    const names = {
      start: "Opening", why: "Why it matters", built: "What we built",
      how: "How it works", defenses: "Defenses", tests: "How we tested it", demo: "Demo",
    };
    const text = node => node?.textContent.trim().replace(/\s+/g, " ");
    const slug = value => value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    const identify = node => {
      const id = node.dataset.reviewTarget || "review-target-" + (targets.length + 1);
      node.dataset.reviewTarget = id;
      return `[data-review-target="${id}"]`;
    };
    function add(node, id, label, extra = {}) {
      const chapter = node.closest(".chapter");
      const title = node.querySelector("h2,h3,b");
      const sectionAnchor = "#" + chapter.id;
      const fragment = title && text(title) && title.getClientRects().length
        ? ":~:text=" + encodeURIComponent(text(title)).replace(/-/g, "%2D")
        : "";
      const anchor = node.id ? "#" + node.id : sectionAnchor + fragment;
      targets.push({
        id, section: names[chapter.id] || chapter.id, label, anchor,
        selector: identify(node), ...extra,
      });
    }
    function staticItem(selector, id, label, options = {}) {
      const node = document.querySelector(selector);
      if (!node) throw new Error("Missing live target " + selector);
      add(node, id, label, options);
    }
    function story(section) {
      const container = document.querySelector(`#${section} .story`);
      const steps = [...container.querySelectorAll("[data-scene]")];
      if (!steps.length) throw new Error("No live story steps in " + section);
      steps.forEach((node, index) => {
        const scene = node.dataset.scene;
        const heading = labels[scene] || text(node.querySelector("h3,b")) || scene;
        add(node, section + "-" + scene, `Step ${index + 1} · ${heading}`, {
          anchor: "#" + (node.id || section), step: index + 1,
          filename: section + "-step-" + (index + 1),
        });
      });
    }

    staticItem("#start .hero-frame", "hero", "Chalkboard hero", {anchor: "#start"});
    staticItem("#start .hero-handout", "handout", "Pinned handout", {anchor: "#start"});
    staticItem("#start .beliefs", "belief-cards", "Belief cards");
    document.querySelectorAll("#start .beliefs li").forEach(node => {
      const title = text(node.querySelector("b"));
      add(node, "belief-" + slug(title), title);
    });
    story("why");
    staticItem("#built .choices", "design-choices", "The main design choices");
    for (const tab of document.querySelectorAll("#built [role=tab]")) {
      const panel = document.getElementById(tab.getAttribute("aria-controls"));
      if (!panel) throw new Error("Missing example panel for " + tab.id);
      add(panel, "example-" + slug(text(tab)), "Example · " + text(tab), {
        anchor: "#" + tab.id, tab: tab.id,
      });
    }
    story("how");
    staticItem("#defenses .layers", "layers", "Five layers between a file and an action", {anchor: "#layers-cap"});
    staticItem("#defenses .limits", "limits-table", "Limits, and why we kept each layer");
    staticItem("#tests .score", "scorecard", "Results scorecard");
    for (const card of document.querySelectorAll("#tests .score .sc")) {
      const heading = text(card.querySelector("h3"));
      add(card, "score-" + slug(heading), heading);
      if (card.querySelector("details table")) {
        add(card, "accuracy-table", "Accuracy table alternative", {details: true});
      }
    }
    story("tests");
    staticItem("#tests .figs", "test-summary", "Testing summary figures");
    staticItem("#tests .loop", "test-loop", "Run, judge, review, fix");
    staticItem("#tests .numgrid .tbl", "run-history-table", "Test run history table");
    staticItem("#tests .bars", "failure-types", "Failure types chart");
    for (const result of document.querySelectorAll("#results .res:has(table)")) {
      const heading = text(result.querySelector("h3"));
      add(result, "result-" + slug(heading), heading);
    }
    staticItem("#demo", "demo", "Try it on five synthetic classes");
    // Number filenames independently of IDs so recapture can reorder without moving feedback.
    return targets.map((target, index) => {
      const stem = String(index + 1).padStart(2, "0") + "-" + (target.filename || target.id);
      return {...target, desktop: stem + ".png", mobile: stem + "-mobile.png"};
    });
  }, labels);
}

async function storyScreenshot(page, locator, target, destination) {
  const stage = locator.locator("xpath=ancestor::div[contains(concat(' ', normalize-space(@class), ' '), ' story ')]").locator(".stage");
  await locator.evaluate(step => {
    const top = scrollY + step.getBoundingClientRect().top;
    window.scrollTo({top, behavior: "instant"});
  });
  await stage.locator(".fig-step").filter({hasText: new RegExp(`^Step ${target.step} of `)}).waitFor();
  await page.waitForTimeout(150);
  const rect = await stage.boundingBox();
  // Trim the empty space under the stage's last visible child.
  const bottom = await stage.evaluate(node => Math.max(...[...node.querySelectorAll("*")]
    .filter(child => child.getClientRects().length && getComputedStyle(child).visibility !== "hidden")
    .map(child => child.getBoundingClientRect().bottom)));
  if (Number.isFinite(bottom) && bottom > rect.y) rect.height = Math.min(rect.height, bottom - rect.y + 16);
  const viewport = page.viewportSize();
  assert(rect && rect.y >= 0 && rect.y + rect.height <= viewport.height + 1, `Stage is offscreen: ${target.id} ${JSON.stringify(rect)}`);
  // A viewport screenshot leaves the sticky stage in the position reached by scrolling.
  await page.screenshot({
    path: destination,
    clip: {x: rect.x, y: rect.y, width: rect.width, height: Math.min(rect.height, viewport.height - rect.y)},
  });
}

async function capture(browser, width, height, size) {
  const page = await browser.newPage({
    viewport: {width, height}, deviceScaleFactor: 2, colorScheme: "light",
    reducedMotion: "reduce", isMobile: size === "mobile", hasTouch: size === "mobile",
  });
  try {
    const response = await page.goto(live, {waitUntil: "load"});
    assert(response.ok(), "Live write-up returned " + response.status());
    await page.evaluate(() => document.fonts.ready);
    const items = await inventory(page);
    for (const item of items) {
      const target = page.locator(item.selector).first();
      const destination = path.join(output, item[size]);
      if (item.step) {
        await storyScreenshot(page, target, item, destination);
      } else {
        if (item.tab) {
          const tab = page.locator("#" + item.tab);
          await tab.click();
          assert.equal(await tab.getAttribute("aria-selected"), "true");
        }
        if (item.details) await target.locator("summary").click();
        await target.screenshot({path: destination, animations: "disabled", style: "header.top { visibility: hidden; }"});
        if (item.details) await target.locator("summary").click();
      }
      console.log(size, item.id);
    }
    return items.map(({selector, step, tab, details, filename, ...item}) => item);
  } finally {
    await page.close();
  }
}

(async () => {
  const {chromium} = loadPlaywright();
  const browser = await chromium.launch({executablePath: chromiumPath(chromium)});
  try {
    const desktop = await capture(browser, 1280, 1000, "desktop");
    const mobile = await capture(browser, 390, 844, "mobile");
    assert.deepEqual(desktop, mobile, "The live inventory changed during capture. Please retry.");
    fs.writeFileSync(path.join(output, "items.json"), JSON.stringify(desktop));
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
