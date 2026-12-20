#!/usr/bin/env bash
# Render the picture instructions (docs/assembly/index.html) to
# docs/assembly/perch-assembly.pdf with a headless Chromium-based browser.
#
#   ./scripts/build-docs-pdf.sh [source.html [out.pdf]]
#
# The pre-commit hook (scripts/git-hooks/pre-commit) passes a copy of the
# staged index.html as the source.
#
# The browser is the first of: $CHROME; Google Chrome, Chromium or Microsoft
# Edge in /Applications; google-chrome, chromium or chromium-browser on the
# PATH; Playwright's chrome-headless-shell; Brave (last: its headless printing
# can hang). The drawings are made by the page's own JavaScript, so a plain
# HTML-to-PDF converter won't do. The browser gets 90 seconds.
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
src="${1:-$repo/docs/assembly/index.html}"
out="${2:-$repo/docs/assembly/perch-assembly.pdf}"
src=$(cd "$(dirname "$src")" && pwd)/$(basename "$src")

find_browser() {
  if [[ -n "${CHROME:-}" ]]; then echo "$CHROME"; return; fi
  local app
  for app in \
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    "/Applications/Chromium.app/Contents/MacOS/Chromium" \
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"; do
    if [[ -x "$app" ]]; then echo "$app"; return; fi
  done
  local cmd
  for cmd in google-chrome google-chrome-stable chromium chromium-browser; do
    if command -v "$cmd" >/dev/null 2>&1; then command -v "$cmd"; return; fi
  done
  local shell
  shell=$(ls -d "$HOME"/Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell \
               "$HOME"/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell 2>/dev/null | sort -V | tail -n 1 || true)
  if [[ -n "$shell" ]]; then echo "$shell"; return; fi
  app="/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
  if [[ -x "$app" ]]; then echo "$app"; return; fi
  return 1
}

browser=$(find_browser) || {
  echo "No Chromium-based browser found. Install Google Chrome, or set CHROME to a Chrome or Chromium binary." >&2
  exit 1
}

profile=$(mktemp -d)
tmp_pdf="$profile/out.pdf"
trap 'rm -rf "$profile"' EXIT

"$browser" --headless --disable-gpu --no-first-run --no-default-browser-check \
  --user-data-dir="$profile" --no-pdf-header-footer --run-all-compositor-stages-before-draw \
  --virtual-time-budget=15000 --print-to-pdf="$tmp_pdf" "file://$src" >/dev/null 2>&1 &
pid=$!
for _ in $(seq 90); do
  kill -0 "$pid" 2>/dev/null || break
  sleep 1
done
if kill -0 "$pid" 2>/dev/null; then
  kill "$pid" 2>/dev/null || true
  echo "The browser ($browser) took over 90 seconds and was stopped. Try another: CHROME=/path/to/chrome $0" >&2
  exit 1
fi
wait "$pid" 2>/dev/null || true

if [[ ! -s "$tmp_pdf" ]]; then
  echo "The browser ($browser) didn't write a PDF." >&2
  exit 1
fi
mv "$tmp_pdf" "$out"
echo "Wrote ${out#"$repo"/} ($(du -h "$out" | cut -f1 | tr -d ' '))"
