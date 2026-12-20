import { createHash } from "node:crypto";
import { copyFileSync, mkdirSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";
import { defineConfig, type HeadConfig } from "vitepress";

// PERCH_DOCS_URL is the full address the site is served from, such as https://perch.pateason.dev/ or https://you.github.io/perch/
// (the Pages workflow sets it). Without it the site builds for "/", for `pnpm dev` and `pnpm preview`.
const site = process.env["PERCH_DOCS_URL"]?.replace(/\/*$/, "/");
const base = site ? new URL(site).pathname : "/";

const repo = "https://github.com/pat-eason/perch";
const root = fileURLToPath(new URL("../../", import.meta.url)); // the repository
const docs = fileURLToPath(new URL("../", import.meta.url));
const title = "Perch";
const description =
  "Perch is a DIY bird-feeder camera for Raspberry Pi: it records a clip whenever a bird lands, keeps it on the feeder, backs it up to the cloud and shows every visit on your home Wi-Fi.";
export const credit = `Made in Asheville, with ❤️, by <a href="https://github.com/pat-eason">Pat Eason</a>`;

// Width and height of a WebP screenshot, so the page doesn't jump as pictures load.
const sizes = new Map<string, [number, number] | null>();
// GitHub Pages lets browsers keep a file for 10 minutes, and a screenshot keeps its name when it's
// retaken. So each one's address carries a hash of its content, as the dashboard's own files do: a
// changed picture gets a new address, and nobody sees the old one.
const shotVersions: Record<string, string> = Object.fromEntries(
  readdirSync(join(docs, "public", "screenshots"))
    .filter((name) => name.endsWith(".webp"))
    .map((name) => {
      const hash = createHash("sha256").update(readFileSync(join(docs, "public", "screenshots", name)));
      return [`/screenshots/${name}`, hash.digest("hex").slice(0, 10)];
    }),
);
const versioned = (src: string) => (shotVersions[src] ? `${src}?v=${shotVersions[src]}` : src);

function webpSize(file: string): [number, number] | null {
  if (sizes.has(file)) return sizes.get(file)!;
  let size: [number, number] | null = null;
  try {
    const b = readFileSync(file);
    const chunk = b.toString("ascii", 12, 16);
    if (chunk === "VP8X") size = [1 + b.readUIntLE(24, 3), 1 + b.readUIntLE(27, 3)];
    else if (chunk === "VP8 ") size = [b.readUInt16LE(26) & 0x3fff, b.readUInt16LE(28) & 0x3fff];
    else if (chunk === "VP8L") {
      const bits = b.readUInt32LE(21);
      size = [1 + (bits & 0x3fff), 1 + ((bits >> 14) & 0x3fff)];
    }
  } catch {
    // a missing picture: `pnpm check` and capture.py --check report it
  }
  sizes.set(file, size);
  return size;
}

// Headings get GitHub's anchors, so links into ASSEMBLY.md (shown on /build/assembly) keep working.
function slugify(text: string): string {
  return text
    .trim()
    .toLowerCase()
    .replace(/<[^>]+>/g, "")
    .replace(/[^\p{L}\p{N}\s_-]/gu, "")
    .replace(/\s/g, "-");
}

// SHOPPING.md and ASSEMBLY.md are shown on the site as they are. Their links to other files in the
// repository go to the site's own copy where there is one, and to GitHub otherwise.
function siteLink(href: string): { href: string; self?: boolean } | null {
  const m = href.match(/^((?:[A-Z]+\.md)|(?:(?:docs|deploy|src|scripts|tests)\/[^#?]*))(#.*)?$/);
  if (!m) return null;
  const [, path, hash = ""] = m;
  if (path === "docs/assembly/perch-assembly.pdf") return { href: "/assembly/perch-assembly.pdf", self: true };
  if (path === "docs/assembly/index.html") return { href: "/assembly/", self: true };
  if (path === "SHOPPING.md") return { href: `/build/shopping${hash}` };
  if (path === "ASSEMBLY.md") return { href: `/build/assembly${hash}` };
  if (path === "README.md" && hash.startsWith("#on-the-raspberry-pi")) return { href: "/guide/install" };
  if (path === "SCOPE.md" && hash === "#status-light") return { href: "/guide/wifi#the-status-light" };
  return { href: `${repo}/blob/main/${path}${hash}` };
}

export default defineConfig({
  base,
  title,
  titleTemplate: ":title | Perch",
  description,
  lang: "en-GB",
  cleanUrls: true,
  srcExclude: ["README.md"],
  sitemap: site ? { hostname: site } : undefined,
  head: [
    ["link", { rel: "icon", type: "image/png", sizes: "64x64", href: `${base}favicon.png` }],
    // Home screens and Apple's link previews (the picture's corners are filled: iOS rounds them).
    ["link", { rel: "apple-touch-icon", sizes: "180x180", href: `${base}apple-touch-icon.png` }],
    ["meta", { name: "theme-color", content: "#13704d" }],
  ],
  // What a link preview shows (Open Graph, which X and most apps read too): a title that makes sense
  // on its own, the page's description, and its share card, drawn by scripts/cards.mjs after the build.
  transformPageData(page) {
    const path = page.relativePath.replace(/(^|\/)index\.md$/, "$1").replace(/\.md$/, "");
    const home = page.relativePath === "index.md";
    const lost = page.isNotFound || page.relativePath === "404.md";
    const heading: string = page.frontmatter["title"] ?? page.title ?? title;
    const shareTitle = home || lost ? `${title}: a DIY bird-feeder camera for Raspberry Pi` : `${heading} | ${title}`;
    const shareText = (!lost && page.description) || description;
    const head: HeadConfig[] = [
      ["meta", { property: "og:type", content: "website" }],
      ["meta", { property: "og:site_name", content: title }],
      ["meta", { property: "og:title", content: shareTitle }],
      ["meta", { property: "og:description", content: shareText }],
      ["meta", { name: "twitter:card", content: "summary_large_image" }],
    ];
    if (site) {
      const url = new URL(path, site).href;
      head.push(["link", { rel: "canonical", href: url }], ["meta", { property: "og:url", content: url }]);
      const card = new URL(`cards/${home || lost ? "index" : page.relativePath.replace(/\.md$/, "")}.jpg`, site).href;
      const picture: string | undefined = page.frontmatter["card"];
      const alt =
        home || lost
          ? "Perch, a DIY bird-feeder camera for Raspberry Pi: its cardinal logo beside the dashboard's grid of today's bird visits"
          : `${heading}, from Perch's docs, beside ${
              !picture
                ? "Perch's cardinal logo"
                : picture.includes("instructions-cover")
                  ? "the cover of the picture instructions"
                  : "a screenshot of Perch's dashboard"
            }`;
      head.push(
        ["meta", { property: "og:image", content: card }],
        ["meta", { property: "og:image:type", content: "image/jpeg" }],
        ["meta", { property: "og:image:width", content: "1200" }],
        ["meta", { property: "og:image:height", content: "630" }],
        ["meta", { property: "og:image:alt", content: alt }],
        ["meta", { name: "twitter:image:alt", content: alt }],
      );
    }
    page.frontmatter["head"] = [...(page.frontmatter["head"] ?? []), ...head];
  },
  // The picture instructions are their own page (printable, drawn by their own script), served as is.
  ignoreDeadLinks: [/^\/assembly\//],
  buildEnd({ outDir }) {
    mkdirSync(join(outDir, "assembly"), { recursive: true });
    for (const name of ["index.html", "perch-assembly.pdf"]) {
      copyFileSync(join(root, "docs/assembly", name), join(outDir, "assembly", name));
    }
  },
  vite: {
    // The theme uses the dashboard's own fonts and Vanta files from src/perch/web/static.
    server: { fs: { allow: [root] } },
    // The same hashes for the home page's pictures (see shot() in Landing.vue).
    define: { __PERCH_SHOTS__: JSON.stringify(shotVersions) },
  },
  markdown: {
    anchor: { slugify },
    // GitHub's high-contrast light theme and its default dark one: every colour passes WCAG AA on the
    // site's code background (the plain light and dark themes' comments don't).
    theme: { light: "github-light-high-contrast", dark: "github-dark-default" },
    config(md) {
      // Callout legends draw their numbers with a CSS counter, which ignores `<ol start>`. A legend that
      // continues an earlier one (`4. …`) carries its offset as a custom property instead.
      const list = md.renderer.rules.ordered_list_open ?? ((t, i, o, _e, s) => s.renderToken(t, i, o));
      md.renderer.rules.ordered_list_open = (tokens, idx, options, env, self) => {
        const start = Number(tokens[idx]?.attrGet("start") ?? 1);
        if (start > 1) tokens[idx]?.attrSet("style", `--callout-start: ${start - 1}`);
        return list(tokens, idx, options, env, self);
      };

      // A table whose first header is blank (`| | Estimate |` in SHOPPING.md) still names the column
      // for screen readers.
      const th = md.renderer.rules.th_open ?? ((t, i, o, _e, s) => s.renderToken(t, i, o));
      md.renderer.rules.th_open = (tokens, idx, options, env, self) => {
        const empty = tokens[idx + 1]?.type === "inline" && !tokens[idx + 1]?.content.trim();
        return th(tokens, idx, options, env, self) + (empty ? '<span class="sr-only">Item</span>' : "");
      };

      // Screenshots get their size (shown at most at their 1x width), load lazily, and carry their hash.
      const image = md.renderer.rules.image ?? ((t, i, o, _e, s) => s.renderToken(t, i, o));
      md.renderer.rules.image = (tokens, idx, options, env, self) => {
        const token = tokens[idx]!;
        const src = token.attrGet("src") ?? "";
        const size = src.startsWith("/screenshots/") ? webpSize(join(docs, "public", src)) : null;
        if (size) {
          token.attrSet("width", String(size[0]));
          token.attrSet("height", String(size[1]));
          token.attrSet("style", `--w: ${size[0] / 2}px`);
          token.attrSet("class", "shot");
          token.attrSet("loading", "lazy");
          token.attrSet("decoding", "async");
          token.attrSet("src", versioned(src));
        }
        return image(tokens, idx, options, env, self);
      };

      // Links from the included repository files (SHOPPING.md, ASSEMBLY.md), and links to the picture
      // instructions, which aren't a VitePress page: target="_self" lets the browser load them instead of
      // the router. VitePress leaves links with a target alone, so the base is added here.
      const link = md.renderer.rules.link_open ?? ((t, i, o, _e, s) => s.renderToken(t, i, o));
      md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
        const token = tokens[idx]!;
        const href = token.attrGet("href") ?? "";
        const to = siteLink(href) ?? (href.startsWith("/assembly/") ? { href, self: true } : null);
        if (to?.self) {
          token.attrSet("href", `${base}${to.href}`.replace(/\/+/g, "/"));
          token.attrSet("target", "_self");
        } else if (to) {
          token.attrSet("href", to.href);
        }
        return link(tokens, idx, options, env, self);
      };
    },
  },
  themeConfig: {
    logo: { src: "/icon.webp", alt: "" },
    siteTitle: "Perch",
    search: { provider: "local" },
    outline: { level: [2, 3] },
    nav: [
      { text: "Guide", link: "/guide/", activeMatch: "^/guide/" },
      { text: "Build", link: "/build/", activeMatch: "^/build/" },
      { text: "Reference", link: "/reference/commands", activeMatch: "^/reference/" },
    ],
    sidebar: {
      "/": [
        {
          text: "Getting started",
          items: [
            { text: "What Perch is", link: "/guide/" },
            { text: "Try it on your computer", link: "/guide/try-it" },
            { text: "Install on the Pi", link: "/guide/install" },
            { text: "Logging in and a tour", link: "/guide/tour" },
          ],
        },
        {
          text: "Using the dashboard",
          items: [
            { text: "Clips", link: "/guide/clips" },
            { text: "Activity", link: "/guide/activity" },
            { text: "Camera", link: "/guide/camera" },
            { text: "Wi-Fi and setup mode", link: "/guide/wifi" },
            { text: "System", link: "/guide/system" },
            { text: "Account and appearance", link: "/guide/account" },
          ],
        },
        {
          text: "Build your own",
          items: [
            { text: "Overview", link: "/build/" },
            { text: "Shopping list", link: "/build/shopping" },
            { text: "Picture instructions", link: "/build/instructions" },
            { text: "Wiring and bench tests", link: "/build/assembly" },
          ],
        },
        {
          text: "Reference",
          items: [
            { text: "Command line", link: "/reference/commands" },
            { text: "Settings", link: "/reference/settings" },
            { text: "Files and storage", link: "/reference/storage" },
            { text: "Troubleshooting", link: "/reference/troubleshooting" },
          ],
        },
      ],
    },
    socialLinks: [{ icon: "github", link: repo, ariaLabel: "Perch on GitHub" }],
    editLink: { pattern: `${repo}/edit/main/docs/:path`, text: "Fix something on this page" },
    footer: { message: credit },
  },
});
