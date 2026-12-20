// Draws each page's share card, the 1200 × 630 picture a link preview shows (its og:image), into the
// built site: run `pnpm build` first. A card has the page's title, section and description in the
// site's fonts and colours, beside the screenshot named by the page's `card:` front matter, or the
// icon when there is none. The cards go in .vitepress/dist/cards/, where config.ts points og:image.
// The browser is $CHROME, or the installed Google Chrome.
import { mkdir, readFile, readdir } from "node:fs/promises";
import { dirname, join, relative } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const docs = fileURLToPath(new URL("../", import.meta.url));
const dist = join(docs, ".vitepress", "dist");
const statics = fileURLToPath(new URL("../../src/perch/web/static/", import.meta.url));
const site = process.env.PERCH_DOCS_URL ? new URL(process.env.PERCH_DOCS_URL) : null;
const domain = site ? (site.pathname === "/" ? site.host : `${site.host}${site.pathname.replace(/\/$/, "")}`) : "perch.pateason.dev";
const SIZE = { width: 1200, height: 630 };

const sections = { guide: "User guide", build: "Build your own", reference: "Reference" };
const dataUrl = async (file, type) => `data:${type};base64,${(await readFile(file)).toString("base64")}`;
const escape = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const unescape = (s) =>
  s.replace(/&(amp|lt|gt|quot|#39|#x27);/g, (_, e) => ({ amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'", "#x27": "'" })[e]);

// What a page's card says, from its source: the front matter and the first heading.
async function pageInfo(md) {
  const text = await readFile(join(docs, md), "utf8");
  const front = text.match(/^---\n([\s\S]*?)\n---/)?.[1] ?? "";
  const field = (name) => {
    const v = front.match(new RegExp(`^${name}:\\s*(.+)$`, "m"))?.[1]?.trim();
    return v?.replace(/^(["'])(.*)\1$/, "$2").replace(/\\"/g, '"');
  };
  return {
    title: field("title") ?? text.match(/^# (.+)$/m)?.[1]?.trim() ?? "Perch",
    description: field("description") ?? "",
    picture: field("card"),
  };
}

// Small birds in the flock's colours, as on the home page's hero.
const birds = (spots) =>
  spots
    .map(([x, y, s, r, c, o]) => {
      const fill = c ? "#1b5fb5" : "#13704d";
      return `<path transform="translate(${x} ${y}) rotate(${r}) scale(${s})" d="M-20 -9 L-6 -2 L0 3 L6 -2 L20 -9 L0 -3 Z" fill="${fill}" opacity="${o}"/>`;
    })
    .join("");

async function card({ home, title, section, description, picture }) {
  const fonts = {
    sans: await dataUrl(join(statics, "pontano-sans-latin.woff2"), "font/woff2"),
    display: await dataUrl(join(statics, "stint-ultra-expanded-latin.woff2"), "font/woff2"),
  };
  const icon = await dataUrl(join(docs, "public", "icon.webp"), "image/webp");
  const shot = picture ? await dataUrl(join(docs, "public", picture), "image/webp") : null;
  const wide = !shot;
  return `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: "Pontano Sans"; font-weight: 300 700; src: url(${fonts.sans}) format("woff2"); }
@font-face { font-family: "Stint Ultra Expanded"; src: url(${fonts.display}) format("woff2"); }
* { box-sizing: border-box; margin: 0; }
html, body { width: ${SIZE.width}px; height: ${SIZE.height}px; overflow: hidden; }
body {
  position: relative;
  font-family: "Pontano Sans", sans-serif;
  color: #11231f;
  background:
    radial-gradient(circle at 88% 8%, rgb(19 112 77 / 0.2), transparent 42%),
    radial-gradient(circle at 4% 104%, rgb(27 95 181 / 0.16), transparent 46%),
    #f8fbfa;
}
.sky { position: absolute; inset: 0; }
.text {
  position: absolute; left: 72px; top: 60px; bottom: 56px; width: ${wide ? 700 : home ? 560 : 520}px;
  display: flex; flex-direction: column;
}
.brand { display: flex; align-items: center; gap: 14px; font-family: "Stint Ultra Expanded", serif; font-size: 30px; }
.brand img, .home-icon { width: 52px; height: 52px; border-radius: 13px; box-shadow: 0 2px 6px rgb(27 55 44 / 0.12), 0 8px 20px rgb(27 55 44 / 0.1); }
.home-icon { width: 76px; height: 76px; border-radius: 19px; }
.main { margin: auto 0; display: flex; flex-direction: column; gap: 18px; }
.eyebrow { color: #13704d; font-size: 19px; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; }
h1 { font-family: "Stint Ultra Expanded", serif; font-weight: 400; line-height: 1.12; font-size: 60px; }
.home h1 {
  font-size: 128px; line-height: 1;
  background: linear-gradient(120deg, #13704d 10%, #1b5fb5 90%); -webkit-background-clip: text; background-clip: text; color: transparent;
}
.tagline { font-family: "Stint Ultra Expanded", serif; font-size: 31px; line-height: 1.25; }
.description {
  color: #4a5d57; font-size: 25px; line-height: 1.42;
  display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: ${wide ? 3 : 4}; overflow: hidden;
}
.domain { display: flex; align-items: center; gap: 10px; color: #4a5d57; font-size: 21px; font-weight: 600; }
.domain::before { content: ""; width: 10px; height: 10px; border-radius: 50%; background: linear-gradient(135deg, #13704d, #1b5fb5); }
.shot {
  position: absolute; left: ${home ? 676 : 640}px; width: 640px; top: 50%; transform: translateY(-50%);
  border-radius: 18px; overflow: hidden; background: #fff; border: 1px solid rgb(17 35 31 / 0.08);
  box-shadow: 0 1px 2px rgb(27 55 44 / 0.06), 0 6px 14px rgb(27 55 44 / 0.08), 0 18px 40px rgb(27 55 44 / 0.12), 0 40px 80px rgb(27 55 44 / 0.1);
}
.shot img { display: block; width: 100%; }
.mark {
  position: absolute; right: 86px; top: 50%; width: 236px; height: 236px; transform: translateY(-50%) rotate(-4deg);
  border-radius: 56px; box-shadow: 0 2px 6px rgb(27 55 44 / 0.1), 0 18px 44px rgb(27 55 44 / 0.16);
}
</style></head><body class="${home ? "home" : ""}">
<svg class="sky" viewBox="0 0 ${SIZE.width} ${SIZE.height}">${birds(
    wide
      ? [[880, 96, 1.4, -10, 0, 0.55], [1012, 150, 1.05, 8, 1, 0.5], [790, 178, 0.85, -16, 1, 0.4], [1110, 478, 1.15, 12, 0, 0.45], [850, 528, 0.95, -8, 1, 0.4], [1040, 574, 0.75, 4, 0, 0.35]]
      : [[700, 46, 1.2, -10, 0, 0.55], [842, 30, 0.85, 8, 1, 0.5], [978, 52, 1.05, -14, 0, 0.45], [1110, 30, 0.8, 10, 1, 0.45], [600, 588, 0.95, 12, 1, 0.4], [1140, 600, 0.85, -8, 0, 0.35]],
  )}</svg>
<div class="text">
  ${home ? `<img class="home-icon" src="${icon}" alt="">` : `<div class="brand"><img src="${icon}" alt="">Perch</div>`}
  <div class="main">
    ${section ? `<p class="eyebrow">${escape(section)}</p>` : ""}
    <h1>${escape(title)}</h1>
    ${home ? `<p class="tagline">See who's been at the feeder.</p>` : ""}
    ${description ? `<p class="description">${escape(description)}</p>` : ""}
  </div>
  <p class="domain">${escape(domain)}</p>
</div>
${shot ? `<div class="shot"><img src="${shot}" alt=""></div>` : `<img class="mark" src="${icon}" alt="">`}
</body></html>`;
}

// The pages, as the built site has them; their cards go at the same paths under cards/.
const pages = (await readdir(dist, { recursive: true }))
  .filter((f) => f.endsWith(".html") && !f.startsWith("assembly/") && f !== "404.html")
  .sort();
const browser = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : { channel: "chrome" });
const page = await browser.newPage({ viewport: SIZE, deviceScaleFactor: 1 });
for (const html of pages) {
  const path = html.replace(/\.html$/, "");
  const info = await pageInfo(`${path}.md`);
  const home = path === "index";
  const html_ = await card({
    home,
    title: home ? "Perch" : info.title,
    section: home ? "A DIY bird-feeder camera for Raspberry Pi" : sections[path.split("/")[0]],
    description: home ? "" : unescape(info.description),
    picture: info.picture,
  });
  await page.setContent(html_, { waitUntil: "load" });
  await page.evaluate(() => document.fonts.ready);
  // A long title gets smaller until it fits in two lines.
  await page.evaluate(() => {
    const h1 = document.querySelector("h1");
    let size = parseFloat(getComputedStyle(h1).fontSize);
    const lines = () => Math.round(h1.getBoundingClientRect().height / (size * 1.12));
    while (!document.body.classList.contains("home") && (lines() > 2 || h1.scrollWidth > h1.clientWidth) && size > 40) {
      size -= 2;
      h1.style.fontSize = `${size}px`;
    }
  });
  const out = join(dist, "cards", `${path}.jpg`);
  await mkdir(dirname(out), { recursive: true });
  await page.screenshot({ path: out, type: "jpeg", quality: 88 });
  console.log(`  ${relative(docs, out)}`);
}
await browser.close();
console.log(`${pages.length} cards`);
