#!/usr/bin/env node
/* Optional browser smoke test. Set PUPPETEER_MODULE and CHROME_PATH to local installations. */

import { createReadStream, existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import http from "node:http";
import { extname, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const required = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is required`);
  return value;
};

const puppeteer = (await import(pathToFileURL(required("PUPPETEER_MODULE")).href)).default;
const root = resolve(".");
const knowledge = JSON.parse(readFileSync(resolve("data/knowledge.json"), "utf8"));
const entryCount = knowledge.entries.length;
const lastPageCount = entryCount % 6 || 6;
const publicEntryCount = new Set(knowledge.entries.filter((entry) => entry.sources.some((source) => source.url)).map((entry) => entry.id)).size;
const publicSources = knowledge.entries.flatMap((entry) => entry.sources.filter((source) => source.url).map((source) => ({ entryId: entry.id, ...source })));
const publicSourceUrls = publicSources.map((source) => source.url);
const coveredEntryCount = knowledge.entries.filter((entry) => entry.cover).length;
const mime = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".ttf": "font/ttf", ".md": "text/plain; charset=utf-8" };
const server = http.createServer((request, response) => {
  const pathname = decodeURIComponent(new URL(request.url, "http://127.0.0.1").pathname);
  const file = resolve(root, `.${pathname}`);
  if (!file.startsWith(`${root}/`) || !existsSync(file) || !statSync(file).isFile()) {
    response.writeHead(404); response.end("not found"); return;
  }
  response.writeHead(200, { "content-type": mime[extname(file)] || "application/octet-stream" });
  createReadStream(file).pipe(response);
});
await new Promise((resolveListen) => server.listen(0, "127.0.0.1", resolveListen));
const baseUrl = `http://127.0.0.1:${server.address().port}/`;
const browser = await puppeteer.launch({ executablePath: required("CHROME_PATH"), headless: true });
const output = resolve(".test-output");
mkdirSync(output, { recursive: true });
const url = `${baseUrl}local.html`;
const checks = [];
const errors = [];
const externalRequests = [];

function assert(condition, label, detail = "") {
  if (!condition) throw new Error(`${label}${detail ? `: ${detail}` : ""}`);
  checks.push(label);
}

async function setInput(page, selector, value) {
  await page.$eval(selector, (element, nextValue) => {
    element.value = nextValue;
    element.dispatchEvent(new Event("input", { bubbles: true }));
  }, value);
}

async function visibleCards(page) {
  return page.$$eval(".entry-card", (cards) => cards.filter((card) => !card.hidden).map((card) => ({
    id: card.id,
    category: card.dataset.category,
    title: card.dataset.title
  })));
}

try {
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 900 });
  await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => {
    if (/^https?:/.test(request.url()) && !request.url().startsWith(baseUrl)) externalRequests.push(request.url());
  });
  await page.goto(url, { waitUntil: "load" });

  assert((await page.title()).includes("个人知识库"), "document title");
  assert(await page.$$eval('label[for="hero-search-input"], label[for="catalog-search-input"]', (labels) => labels.length === 2 && labels.every((label) => label.getBoundingClientRect().height > 0)), "search fields have visible labels");
  await page.focus("#catalog-search-input");
  assert(await page.$eval("#catalog-search-input", (input) => {
    const style = getComputedStyle(input);
    return style.outlineStyle !== "none" && style.outlineWidth !== "0px";
  }), "search input has a visible keyboard focus ring");
  assert(await page.$$eval(".entry-card", (cards, expected) => cards.length === expected, entryCount), `all ${entryCount} records are in static HTML`);
  assert(await page.$$eval(".featured-entry", (cards) => cards.length === 3), "three real covered projects are featured");
  assert(await page.$$eval('.featured-entry[data-entry-id="ACE-PROJECT"] .featured-actions .entry-action', (links) => links.length === 2 && links[0].textContent.includes("打开网站") && links[0].href === "https://pierrechueng.github.io/ace-offline/" && links[1].textContent.includes("查看源码") && links[1].href === "https://github.com/Pierrechueng/ace-offline"), "featured selection includes a directly accessible public project");
  assert(await page.$eval(".hero-outcome-link", (link) => link.href === "https://pierrechueng.github.io/ace-offline/" && link.target === "_blank" && link.rel.includes("noopener")), "hero exposes the verified Ace website directly");
  assert(await page.$$eval("#entry-GAME-MAZE-HUNT .entry-actions .entry-action", (links) => links.length === 2 && links[0].href === "https://pierrechueng.github.io/maze-hunt/" && links[1].href === "https://github.com/Pierrechueng/maze-hunt"), "the public maze game exposes its verified website and repo");
  assert(await page.$$eval("#entry-ACE-PROJECT, #entry-ACE-OFFLINE", (cards) => cards.every((card) => !card.querySelector("details").open && card.querySelectorAll(":scope > .entry-actions .entry-action").length === 2)), "Ace cards show public outcomes without expanding details");
  assert(await page.$$eval(".entry-card", (cards, expected) => cards.filter((card) => card.dataset.publicOutcome === "true").length === expected && cards.filter((card) => card.dataset.publicOutcome === "false").every((card) => !card.querySelector(".entry-actions")), publicEntryCount), "only records with public sources show outcome actions");
  assert(await page.$$eval(".entry-card", (cards, expected) => cards.filter((card) => card.dataset.hasCover === "true").length === expected && cards.filter((card) => card.dataset.hasCover === "true").every((card) => Boolean(card.querySelector(".entry-cover"))), coveredEntryCount), "covered records show artwork without expanding details");
  assert((await visibleCards(page)).length === 6, "first page shows six records");
  assert(await page.$eval("#pagination", (element) => !element.hidden), "pagination is available");
  assert(await page.$$eval("#page-buttons button", (buttons) => buttons.length === 4), `${entryCount} records produce four pages`);

  await setInput(page, "#catalog-search-input", "Ace");
  const aceResults = await visibleCards(page);
  assert(aceResults.length === 3, "Ace search returns three relevant records", JSON.stringify(aceResults));
  assert(await page.$eval("#hero-search-input", (input) => input.value === "Ace"), "search inputs stay synchronized");

  await setInput(page, "#catalog-search-input", "迷宫");
  const mazeResults = await visibleCards(page);
  assert(mazeResults.length === 1 && mazeResults[0].id === "entry-GAME-MAZE-HUNT", "the newly added public maze is searchable");
  await setInput(page, "#catalog-search-input", "");
  await page.click('[data-category="invest"]');
  const investmentResults = await visibleCards(page);
  assert(investmentResults.length === 3 && investmentResults.every((card) => card.category === "invest"), "category filter returns investment records");

  await setInput(page, "#catalog-search-input", "录音");
  assert((await visibleCards(page)).length === 1, "category and keyword filters combine");

  await setInput(page, "#catalog-search-input", "绝对不存在的条目xyz");
  assert((await visibleCards(page)).length === 0, "unknown keyword returns no cards");
  assert(await page.$eval("#empty-state", (element) => !element.hidden), "empty state is visible");
  await page.click("[data-clear-filters]");
  assert((await visibleCards(page)).length === 6, "empty-state reset restores the catalog");

  const firstCardId = (await visibleCards(page))[0].id;
  await page.click(`#${firstCardId} summary`);
  assert(await page.$eval(`#${firstCardId} details`, (details) => details.open) && await page.$eval('.filter-button.is-active', (button) => button.dataset.category === "all"), "opening card details does not trigger a category filter");
  await page.$eval(`#${firstCardId} .source-link`, (link) => link.addEventListener("click", (event) => event.preventDefault(), { once: true }));
  await page.click(`#${firstCardId} .source-link`);
  assert((await visibleCards(page)).length === 6 && await page.$eval('.filter-button.is-active', (button) => button.dataset.category === "all"), "clicking a card source does not change filters or pagination");
  await page.click(`#${firstCardId} summary`);

  await page.evaluate(() => {
    window.__scrollBehaviors = [];
    Element.prototype.scrollIntoView = function (options) {
      window.__scrollBehaviors.push(options && options.behavior);
    };
  });
  await page.click("#page-buttons button:nth-child(4)");
  assert((await visibleCards(page)).length === lastPageCount, `last page contains remaining ${lastPageCount} records`);
  assert(await page.evaluate(() => document.activeElement.getAttribute("aria-current") === "page" && document.activeElement.textContent === "4"), "pagination moves keyboard focus to the new current page");
  assert(await page.evaluate(() => window.__scrollBehaviors.length > 0 && window.__scrollBehaviors.every((behavior) => behavior === "auto")), "reduced-motion preference disables JavaScript smooth scrolling");
  await page.click("#previous-page");
  assert((await visibleCards(page)).length === 6, "previous-page control works");
  await page.click("#next-page");
  assert((await visibleCards(page)).length === lastPageCount, "next-page control works");

  await page.select("#sort-select", "title");
  const titles = (await visibleCards(page)).map((card) => card.title);
  const sorted = titles.slice().sort(new Intl.Collator("zh-CN", { numeric: true, sensitivity: "base" }).compare);
  assert(JSON.stringify(titles) === JSON.stringify(sorted), "title sorting is applied to visible records");

  await page.click('.featured-main[href="#entry-ACE-PROJECT"]');
  const featuredState = await page.evaluate(() => ({ hidden: document.querySelector("#entry-ACE-PROJECT").hidden, hash: location.hash, visible: [...document.querySelectorAll(".entry-card:not([hidden])")].map((card) => card.id), active: document.querySelector(".filter-button.is-active")?.dataset.category }));
  assert(await page.$eval("#entry-ACE-PROJECT", (element) => !element.hidden), "featured link reveals its record within pagination", JSON.stringify(featuredState));
  await page.click('#entry-ACE-PROJECT summary');
  await page.click('#entry-ACE-PROJECT a[href="#entry-VID-20261204-ACE"]');
  assert(await page.$eval("#entry-VID-20261204-ACE", (element) => !element.hidden), "cross-category related link keeps its target visible after event bubbling");
  await page.waitForFunction(() => document.activeElement.id === "entry-VID-20261204-ACE");
  assert(true, "related-record navigation moves keyboard focus to the revealed record");

  await setInput(page, "#hero-search-input", "世界杯");
  await page.$eval("#hero-search-form", (form) => form.requestSubmit());
  const worldCupResults = await visibleCards(page);
  assert(worldCupResults.length === 1 && worldCupResults[0].id === "entry-VID-20261201-WORLDCUP", "hero search finds the World Cup record");

  await page.click("#clear-filters");
  await page.evaluate(() => document.activeElement.blur());
  await page.keyboard.press("/");
  assert(await page.evaluate(() => document.activeElement.id === "catalog-search-input"), "slash key focuses catalog search");
  await setInput(page, "#catalog-search-input", "视频");
  await page.keyboard.press("Escape");
  assert(await page.$eval("#catalog-search-input", (input) => input.value === ""), "Escape clears the active search");
  await page.click('[data-topic-link="invest"]');
  const topicResults = await visibleCards(page);
  assert(topicResults.length === 3 && topicResults.every((card) => card.category === "invest"), "topic links set the catalog category");
  await page.click("#clear-filters");

  await page.evaluate(() => {
    document.querySelectorAll("img").forEach((image) => { image.loading = "eager"; });
  });
  await page.waitForFunction(() => [...document.images].every((image) => image.complete), { timeout: 10000 });
  const brokenImages = await page.$$eval("img", (images) => images.filter((image) => !image.naturalWidth).map((image) => image.src));
  assert(brokenImages.length === 0, "all cover images load", brokenImages.join(", "));
  assert(await page.$$eval(".source-link", (links) => links.length > 20 && links.every((link) => /^(file:|https?:)/.test(link.href))), "all records expose source links");

  for (const width of [1440, 1024, 768, 390, 320]) {
    await page.setViewport({ width, height: width >= 1024 ? 900 : 844 });
    await page.goto(url, { waitUntil: "load" });
    const dimensions = await page.evaluate(() => ({
      viewport: innerWidth,
      documentWidth: document.documentElement.scrollWidth,
      bodyWidth: document.body.scrollWidth,
      offenders: [...document.querySelectorAll("body *")].map((element) => {
        const rect = element.getBoundingClientRect();
        return { tag: element.tagName, id: element.id, class: typeof element.className === "string" ? element.className : "", left: Math.round(rect.left), right: Math.round(rect.right), width: Math.round(rect.width) };
      }).filter((item) => item.width > 0 && (item.right > innerWidth + 1 || item.left < -1)).slice(0, 16)
    }));
    assert(dimensions.documentWidth <= width + 1 && dimensions.bodyWidth <= width + 1, `no horizontal overflow at ${width}px`, JSON.stringify(dimensions));
    if (width === 390) assert((await visibleCards(page)).length === 2, "phone catalog shows two records per page");
    await page.screenshot({ path: resolve(output, `page-${width}.png`), fullPage: true });
  }

  await page.setViewport({ width: 1280, height: 800 });
  await page.goto(url, { waitUntil: "load" });
  const primaryAction = await page.$eval("#hero-search-form", (element) => {
    const rect = element.getBoundingClientRect();
    return { top: rect.top, bottom: rect.bottom };
  });
  assert(primaryAction.top >= 0 && primaryAction.bottom <= 800, "hero search is visible at 1280 by 800", JSON.stringify(primaryAction));

  const noScript = await browser.newPage();
  await noScript.setJavaScriptEnabled(false);
  await noScript.setViewport({ width: 390, height: 844 });
  await noScript.goto(url, { waitUntil: "load" });
  const noScriptVisible = await noScript.$$eval(".entry-card", (cards) => cards.filter((card) => !card.hidden).length);
  assert(noScriptVisible === entryCount, "all records remain readable without JavaScript");
  await noScript.close();

  const publicPage = await browser.newPage();
  await publicPage.setViewport({ width: 1440, height: 900 });
  await publicPage.goto(`${baseUrl}index.html`, { waitUntil: "load" });
  assert(await publicPage.$$eval(".entry-card", (cards, expected) => cards.length === expected, entryCount), `public page contains all ${entryCount} records`);
  assert(await publicPage.evaluate(() => !document.documentElement.innerHTML.includes("/Users/") && !document.documentElement.innerHTML.includes("file:///")), "public HTML contains no private local paths");
  assert(await publicPage.$$eval(".source-link", (links, expected) => links.length === expected && links.every((link) => link.protocol === "https:"), publicSourceUrls.length), "public page exposes only verified HTTPS sources");
  assert(await publicPage.$$eval("#entry-grid .entry-action", (links, expected) => links.length === expected && links.every((link) => link.protocol === "https:" && link.target === "_blank" && link.rel.includes("noopener")), publicSourceUrls.length), "public cards render every verified source as a direct safe action");
  await publicPage.close();

  const filePage = await browser.newPage();
  await filePage.goto(pathToFileURL(resolve("index.html")).href, { waitUntil: "load" });
  await setInput(filePage, "#catalog-search-input", "Ace");
  assert((await visibleCards(filePage)).length === 3, "direct file opening retains basic search without a server");
  await filePage.close();

  assert(errors.length === 0, "no browser JavaScript errors", errors.join(" | "));
  assert(externalRequests.length === 0, "page makes no external network requests", externalRequests.join(" | "));

  console.log(JSON.stringify({ status: "passed", checks: checks.length, details: checks, screenshots: output }, null, 2));
} finally {
  await browser.close();
  server.close();
}
