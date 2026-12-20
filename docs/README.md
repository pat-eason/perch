# Perch docs site

The Perch website and user guide, built with [VitePress](https://vitepress.dev) and published to GitHub Pages at https://perch.pateason.dev. It's in the style of the Phyllo and Goober manuals: a landing page, then a guide with numbered screenshots.

```bash
cd docs
pnpm install           # once
pnpm dev               # http://localhost:5173, reloads as you edit
pnpm build             # the static site, in .vitepress/dist
pnpm preview           # serve the build
CHROME=/path/to/chrome pnpm cards   # draw the share cards into the build (see below)
CHROME=/path/to/chrome pnpm check   # check the build (see below)
```

`assembly/` is not part of VitePress: it's the printable picture instructions and their PDF, copied into the build as they are (`/assembly/`). Edit them as the main README says, under "Editing the picture instructions".

## What's where

| Path | What |
| --- | --- |
| `index.md` | The landing page. Its content is `.vitepress/theme/components/Landing.vue`. |
| `guide/` | Getting started and one page per dashboard page. |
| `build/` | Building the feeder. `shopping.md` and `assembly.md` include `../SHOPPING.md` and `../ASSEMBLY.md` from the repository, so there's one copy of each. Links in those files to other repository files are pointed at the site or GitHub by `siteLink()` in `.vitepress/config.ts`. |
| `reference/` | Commands, settings, files, troubleshooting. |
| `public/screenshots/` | Generated screenshots. Never edit them by hand. |
| `scripts/capture.py` | Makes the screenshots. |
| `scripts/check.mjs` | Checks the built site. |
| `.vitepress/theme/` | Perch's colours and fonts over VitePress's theme, the landing page, and the flock behind its hero. The fonts, icons and Vanta files are the dashboard's own, from `src/perch/web/static/`. |

## Screenshots

`scripts/capture.py` makes every screenshot from the simulator. It starts `perch sim` with a data folder of its own, sends birds, opens each page in a headless Chromium-based browser, draws the numbered callouts and saves `public/screenshots/<name>.webp` at twice the pixel size. Readings only a Pi has (uptime, memory, temperature, power, the SD card) are filled in with typical values from a Pi Zero 2 W, and the simulator's own buttons are hidden except on "Try it on your computer". It also takes the cover of the picture instructions.

```bash
.venv/bin/python docs/scripts/capture.py          # from the repository's folder; about five minutes
.venv/bin/python docs/scripts/capture.py camera   # only the shots whose names start with "camera"
.venv/bin/python docs/scripts/capture.py --check  # every screenshot is used, and every one used exists
```

Re-run it whenever the dashboard changes, and commit the new pictures with the change. `tests/test_docs.py` runs the check with the rest of the tests.

## Writing pages

- Number callouts in the order a reader's eye should move, then put the legend right under the picture, inside `<div class="callouts">` with blank lines around the list. Its numbers render as the same green-to-blue badges as the picture's. A legend that carries on from an earlier one can start at `4.`.

  ```md
  ![The Camera page with six numbered parts](/screenshots/camera.webp)

  <div class="callouts">

  1. **Live view**: …

  </div>
  ```

- Screenshots are shown no wider than their real size, so phone shots stay phone-sized. Put pictures to compare inside `<div class="side-by-side">`. An italic line straight after a picture is its caption.
- Name controls exactly as the dashboard labels them, and use `<kbd>` for keys.
- Every page needs a `description` in its front matter: the check fails without one. It's also what a link preview shows under the page's title.
- `card:` in the front matter names the screenshot on the page's share card. Pick a clean one (the `readme-*` shots have no callouts); without one, the card shows the icon.
- Be honest about what hasn't run on a Pi yet.

## Share cards

When someone shares a link, the preview shows the page's share card: a 1200 × 630 picture with the page's title, section and description in the site's fonts and colours, beside its `card:` screenshot or the icon. `pnpm cards` draws them with Chrome into `.vitepress/dist/cards/` after a build; they aren't kept in git, so they always match the pages. The tags that point to them (Open Graph, which X and most messaging apps read) are set in `transformPageData` in `.vitepress/config.ts`, and only when `PERCH_DOCS_URL` is set, since a preview needs the card's full address. Previews are cached by the apps: a changed card can take a while to show where a link was already shared.

## Checking

`pnpm check` reads the built site and opens every page in Chrome, on a desktop and a phone, in light and dark: links and pictures must exist, every page needs a description and share tags (and, when `PERCH_DOCS_URL` is set, its share card), no screenshot may go unused, no page may throw an error or scroll sideways, and none may fail [axe](https://github.com/dequelabs/axe-core)'s WCAG 2.1 AA checks. It uses Chrome from `$CHROME`, or the installed Google Chrome.

## Deploying

`.github/workflows/docs.yml` builds and checks the site on every pull request, and publishes it to GitHub Pages on every push to `main` that changes the site, SHOPPING.md, ASSEMBLY.md or the dashboard's static files. It sets `PERCH_DOCS_URL` to the site's address, https://perch.pateason.dev/, which the canonical links, the sitemap and the base path come from; locally the site is served from `/`. Pages is set to deploy from GitHub Actions under the repository's **Settings › Pages**, with `perch.pateason.dev` as its custom domain (a CNAME record at the DNS host points it to `pat-eason.github.io`). The old address, https://pat-eason.github.io/perch/, redirects there. If the domain ever changes, change it in both places together: a build for the wrong address loads without its styles.
