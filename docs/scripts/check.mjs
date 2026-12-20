// Checks the built site: run `pnpm build` first (and `pnpm cards`, when PERCH_DOCS_URL is set).
//   links and pictures exist, every page has a description and share tags (with its share card, when
//   the site has an address), no screenshot is unused, nothing leaks a local path, and no page throws,
//   scrolls sideways or fails axe, on a desktop and a phone, light and dark.
// The browser is $CHROME, or the installed Google Chrome.
import { createServer } from "node:http";
import { readFile, readdir, stat } from "node:fs/promises";
import { createRequire } from "node:module";
import { join, relative } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const dist = fileURLToPath(new URL("../.vitepress/dist/", import.meta.url));
const base = process.env.PERCH_DOCS_URL ? new URL(process.env.PERCH_DOCS_URL.replace(/\/*$/, "/")).pathname : "/";
const problems = [];
const exists = (p) => stat(p).then((s) => s.isFile(), () => false);
const find = async (path) => {
  for (const p of [path, `${path}.html`, join(path, "index.html")]) if (await exists(join(dist, p))) return p;
};

const files = (await readdir(dist, { recursive: true, withFileTypes: true }))
  .filter((f) => f.isFile())
  .map((f) => relative(dist, join(f.parentPath, f.name)));
// The picture instructions (assembly/) are their own page, copied in as they are: link targets only.
const pages = files.filter((f) => f.endsWith(".html") && !f.startsWith("assembly/"));
const used = new Set();
const ids = {};
for (const page of files.filter((f) => f.endsWith(".html"))) {
  ids[page] = new Set([...(await readFile(join(dist, page), "utf8")).matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]));
}
for (const page of pages) {
  const html = await readFile(join(dist, page), "utf8");
  for (const [, raw] of html.matchAll(/(?:href|src)="([^"]+)"/g)) {
    const url = new URL(raw.replaceAll("&amp;", "&"), `http://x${base}${page}`);
    if (url.host !== "x") continue;
    if (!url.pathname.startsWith(base)) {
      problems.push(`${page}: ${raw} is outside ${base}`);
      continue;
    }
    const target = await find(decodeURIComponent(url.pathname.slice(base.length)) || "index.html");
    if (!target) problems.push(`${page}: ${raw} leads nowhere`);
    else {
      used.add(target);
      if (url.hash && target.endsWith(".html") && !ids[target].has(decodeURIComponent(url.hash.slice(1)))) {
        problems.push(`${page}: ${raw} has no such heading`);
      }
    }
  }
  if (page !== "404.html" && !/<meta name="description" content="[^"]{40,}/.test(html)) problems.push(`${page}: needs a description`);
  const meta = (key) => html.match(new RegExp(`<meta (?:property|name)="${key}" content="([^"]*)"`))?.[1];
  // VitePress builds the 404 page without transformPageData, and nobody shares one.
  for (const key of ["og:title", "og:description", "twitter:card"]) if (page !== "404.html" && !meta(key)) problems.push(`${page}: needs ${key}`);
  if (process.env.PERCH_DOCS_URL && page !== "404.html") {
    const card = meta("og:image");
    if (!card) problems.push(`${page}: needs og:image`);
    else if (!card.startsWith(new URL(base, process.env.PERCH_DOCS_URL).href)) problems.push(`${page}: og:image ${card} isn't on this site`);
    else if (!(await exists(join(dist, decodeURIComponent(new URL(card).pathname.slice(base.length)))))) {
      problems.push(`${page}: its share card ${card} isn't there (run pnpm cards)`);
    }
    if (!meta("og:image:alt")) problems.push(`${page}: needs og:image:alt`);
  }
}
// Screenshots used only by the landing page are in its script, not its HTML.
const scripts = await Promise.all(files.filter((f) => f.endsWith(".js")).map((f) => readFile(join(dist, f), "utf8")));
for (const f of files) {
  if (f.startsWith("screenshots/") && !used.has(f) && !scripts.some((s) => s.includes(`/${f}`))) problems.push(`${f} isn't used on any page`);
}
for (const f of files) {
  if (/\.(html|js|css|txt)$/.test(f) && /\/Users\/|\/private\/tmp\//.test(await readFile(join(dist, f), "utf8"))) {
    problems.push(`${f} mentions a local path`);
  }
}

const types = { html: "text/html", js: "text/javascript", css: "text/css", svg: "image/svg+xml", webp: "image/webp", png: "image/png", woff2: "font/woff2", json: "application/json", pdf: "application/pdf" };
const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
  const hit = path.startsWith(base) && (await find(path.slice(base.length) || "index.html"));
  const file = hit || "404.html";
  res.writeHead(hit ? 200 : 404, { "content-type": types[file.split(".").pop()] ?? "text/plain" }).end(await readFile(join(dist, file)));
});
await new Promise((done) => server.listen(0, "127.0.0.1", done));
const root = `http://127.0.0.1:${server.address().port}${base}`;
const axe = await readFile(createRequire(import.meta.url).resolve("axe-core/axe.min.js"), "utf8");
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: "chrome" });
const looks = [
  // One pass with motion on, so the landing page's flock runs too.
  { width: 1440, height: 900, theme: "light", motion: true },
  { width: 1440, height: 900, theme: "dark" },
  { width: 390, height: 844, theme: "light" },
  { width: 390, height: 844, theme: "dark" },
];
for (const { width, height, theme, motion } of looks) {
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: motion ? "no-preference" : "reduce", bypassCSP: true });
  await context.addInitScript((t) => localStorage.setItem("vitepress-theme-appearance", t), theme);
  for (const file of pages) {
    const page = await context.newPage();
    const where = `${file} at ${width} in ${theme}`;
    page.on("pageerror", (e) => problems.push(`${where}: ${e.message}`));
    page.on("console", (m) => m.type() === "error" && !/404/.test(file) && problems.push(`${where}: ${m.text()}`));
    await page.goto(root + file.replace(/(index)?\.html$/, ""), { waitUntil: "networkidle" });
    // The flock needs WebGL, which a browser on a server may not have: then the page must just stay quiet.
    if (motion && file === "index.html" && (await page.evaluate(() => !!document.createElement("canvas").getContext("webgl")))) {
      const flying = await page.waitForSelector(".hero-sky canvas", { timeout: 8000 }).then(() => true, () => false);
      if (!flying) problems.push(`${where}: the flock didn't start`);
    }
    const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    if (over > 1) problems.push(`${where}: ${over}px wider than the screen`);
    await page.evaluate(axe);
    const { violations } = await page.evaluate(() => axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21aa", "best-practice"] }));
    for (const v of violations) problems.push(`${where}: ${v.impact} ${v.id}: ${v.help} (${v.nodes.length}) ${v.nodes[0].target}`);
    await page.close();
  }
  await context.close();
}
await browser.close();
server.close();

console.log(`${pages.length} pages checked`);
if (problems.length) {
  console.error([...new Set(problems)].join("\n"));
  process.exit(1);
}
console.log("no problems");
