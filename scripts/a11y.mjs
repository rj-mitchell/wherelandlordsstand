// Accessibility check for CI (.github/workflows/ci.yml): loads one page of each kind in Chromium, light and dark, at
// desktop and phone widths, and fails on any serious or critical WCAG 2.2 AA problem axe finds, or a page that scrolls
// sideways. The filters on the list of areas and the home page's list (filter.js) are checked again in use, and must
// work. Needs playwright and axe-core. Usage: node scripts/a11y.mjs http://127.0.0.1:8000
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { chromium } from "playwright";

const require = createRequire(import.meta.url);
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const base = process.argv[2] ?? "http://127.0.0.1:8000";
const pages = ["/", "/landlords/abri-group/", "/landlords/birmingham-city-council/", "/areas/", "/areas/birmingham/",
  "/compare/?l=abri-group", "/rights/", "/method/", "/data/", "/corrections/", "/corrections/?kind=unfair", "/named/",
  "/privacy/", "/about/", "/terms/", "/accessibility/", "/press/", "/status/", "/no-such-page"];

// The filters in use: each must show only what matches, hide the letters with nothing left, and say how many it shows
const filters = {
  "/areas/": async (page) => {
    await page.getByLabel("Find a council area in this list").pressSequentially("bristol");
    await page.waitForFunction(() => document.getElementById("area-status").textContent);
    return page.evaluate(() => {
      const shown = [...document.querySelectorAll("main ul.az li")].filter((li) => li.checkVisibility());
      const letters = [...document.querySelectorAll("main h2")].filter((h) => h.checkVisibility()).map((h) => h.textContent);
      return shown.length === 1 && shown[0].textContent.startsWith("Bristol") && letters.join() === "B"
        && /^Showing 1 of \d+ council areas\.$/.test(document.getElementById("area-status").textContent);
    });
  },
  "/": async (page) => {
    await page.getByLabel("Councils").check();
    return page.evaluate(() => {
      const shown = [...document.querySelectorAll("main ul.az li")].filter((li) => li.checkVisibility());
      return shown.length > 100 && shown.every((li) => li.dataset.type === "council")
        && /^Showing \d+ of \d+ landlords\.$/.test(document.getElementById("type-status").textContent);
    });
  },
};

async function check(page, label) {
  await page.addScriptTag({ content: axe });
  const result = await page.evaluate(async () =>
    window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } }));
  let found = 0;
  for (const v of result.violations.filter((v) => v.impact === "serious" || v.impact === "critical")) {
    found++;
    console.log(`${label}: ${v.id} (${v.impact}) ${v.help}`);
    for (const n of v.nodes.slice(0, 3)) console.log(`    ${n.target.join(" ")}`);
  }
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  if (overflow > 1) {
    found++;
    console.log(`${label}: the page scrolls sideways by ${overflow}px`);
  }
  return found;
}

const browser = await chromium.launch();
let failures = 0;
for (const scheme of ["light", "dark"]) {
  for (const width of [1280, 390]) {
    const ctx = await browser.newContext({ viewport: { width, height: 1000 }, colorScheme: scheme, bypassCSP: true });
    const page = await ctx.newPage();
    for (const path of pages) {
      const response = await page.goto(base + path, { waitUntil: "networkidle" });
      if (!response || (response.status() >= 400 && path !== "/no-such-page")) {
        failures++;
        console.log(`${scheme} ${width}px ${path}: answered ${response?.status()}`);
        continue;
      }
      failures += await check(page, `${scheme} ${width}px ${path}`);
      if (filters[path]) {
        if (!(await filters[path](page))) {
          failures++;
          console.log(`${scheme} ${width}px ${path}: the filter did not show what it should`);
        }
        failures += await check(page, `${scheme} ${width}px ${path} (filtered)`);
      }
    }
    await ctx.close();
  }
}
await browser.close();
console.log(failures ? `${failures} accessibility problem(s) found` : `No serious accessibility problems on ${pages.length} pages`);
process.exit(failures ? 1 : 0);
