#!/usr/bin/env python3
"""Make the docs site's screenshots from the simulator.

    .venv/bin/python docs/scripts/capture.py                 # every screenshot (about 5 minutes)
    .venv/bin/python docs/scripts/capture.py clip camera     # only shots whose names start with these
    .venv/bin/python docs/scripts/capture.py --data-dir var/guide   # keep the data, reuse it next time
    .venv/bin/python docs/scripts/capture.py --check         # every picture is used, every used one exists

Screenshots are generated, never edited by hand. This starts `perch sim` with a data folder of
its own, sends birds until there are a few real clips, copies them back over the past week so
Activity has something to show, then opens the dashboard in a headless Chromium-based browser,
draws numbered callouts and saves docs/public/screenshots/<name>.webp at twice the pixel size.
It also takes the cover of the picture instructions (docs/assembly/index.html).

The browser is the first of: $CHROME; Google Chrome, Chromium or Microsoft Edge in
/Applications; google-chrome, chromium or chromium-browser on the PATH; Playwright's Chrome for
Testing or chrome-headless-shell; Brave. It's driven over the DevTools protocol on a pipe
(--remote-debugging-pipe), as Playwright does, so this needs nothing beyond Perch itself.

Parts that only the simulator has (Send a bird, the simulator's notes and controls) are hidden,
since a real Perch never shows them, except in the two shots for "Try it on your computer". Readings only a Pi has (uptime, memory, temperature, power, the SD
card, Wi-Fi signal, the data folder and the Spaces endpoint) are filled in with typical values
from a Pi Zero 2 W, and clips are marked as recorded by the Pi camera with a synced clock. Re-run
this whenever the dashboard changes, and commit the new pictures with the change.
"""

from __future__ import annotations

import argparse
import base64
import fcntl
import json
import os
import random
import re
import secrets
import select
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from perch.clips import NewClip, Storage, choose_name, clip_name, insert_clip, name_taken
from perch.db import DB_FILE, connect

DOCS = Path(__file__).resolve().parent.parent
REPO = DOCS.parent
SHOTS = DOCS / "public" / "screenshots"
PERCH = Path(sys.executable).parent / "perch"

DESKTOP = (1280, 800)
PHONE = (390, 844)
COVER = (900, 1200)  # the picture instructions' cover sheet, about the shape of a printed page
REAL_CLIPS = 8  # birds sent to the simulator; each visit takes about 20 s
# Earlier visits, copied from the real clips: days ago, then the times of day (busiest in the morning).
HISTORY = [
    (1, ["06:58", "07:41", "08:15", "09:02", "12:37", "16:20"]),
    (2, ["07:20", "08:44", "11:10", "17:05"]),
    (3, ["06:45", "07:12", "07:58", "09:31", "10:06", "15:48", "17:22"]),
    (4, ["08:03", "13:15", "16:40"]),
    (5, ["07:05", "07:50", "09:12", "12:01", "17:35"]),
    (6, ["06:52", "08:30", "10:44", "16:10"]),
]

# Runs in every page before the dashboard's own scripts: hides what only the simulator shows (unless
# Page.show_sim turned it on for this tab), and the text cursor.
PAGE_SETUP = """
document.addEventListener("DOMContentLoaded", () => {
  const style = document.createElement("style");
  const sim = sessionStorage.getItem("guide-show-sim") ? "" : `
    .callout-sim, .panel-sim, form[action="/sim/bird"] { display: none !important; }`;
  style.textContent = sim + `
    *, *::before, *::after { caret-color: transparent !important; }
  `;
  document.head.append(style);
});
"""

# Numbered callouts over the page, in the style of the Phyllo manual: an outline with a white halo
# around each target, a numbered badge, and the rest of the page dimmed. Outlines and badges use the
# dashboard's own green-to-blue gradient (its --primary to --blue, as on the avatar and progress bar;
# the docs' legend badges match). Both ends keep white numbers above WCAG AA contrast.
INK = ("#13704d", "#1b5fb5")
ANNOTATE = r"""
(marks, dim, ink) => {
  document.getElementById("guide-annotations")?.remove();
  const find = (m) => {
    const all = [...document.querySelectorAll(m.sel)].filter((e) => !m.text || e.textContent.includes(m.text));
    const el = all[m.nth || 0];
    if (!el) throw new Error("No element for " + m.sel + (m.text ? " containing " + m.text : ""));
    return el;
  };
  const W = innerWidth, H = innerHeight, ns = "http://www.w3.org/2000/svg";
  const rect = (m) => {
    const rs = [].concat(m.sel).map((sel) => find({ ...m, sel }).getBoundingClientRect());
    const x = Math.min(...rs.map((r) => r.left)), y = Math.min(...rs.map((r) => r.top));
    return { x, y, width: Math.max(...rs.map((r) => r.right)) - x, height: Math.max(...rs.map((r) => r.bottom)) - y };
  };
  const boxes = marks.map((m, i) => {
    const r = rect(m), p = m.pad ?? 5;
    return { x: r.x - p, y: r.y - p, w: r.width + 2 * p, h: r.height + 2 * p,
             rx: m.rx ?? 12, label: m.label ?? String(i + 1), badge: m.badge || "tl" };
  });
  const svg = document.createElementNS(ns, "svg");
  svg.id = "guide-annotations";
  svg.setAttribute("width", W);
  svg.setAttribute("height", H);
  svg.setAttribute("style", "position:fixed;inset:0;z-index:2147483647;pointer-events:none");
  const el = (name, attrs, parent = svg) => {
    const n = document.createElementNS(ns, name);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    parent.append(n);
    return n;
  };
  const defs = el("defs", {});
  const grad = el("linearGradient", { id: "guide-ink", x1: 0, y1: 0, x2: 1, y2: 1 }, defs);
  ink.forEach((c, i) => el("stop", { offset: i, "stop-color": c }, grad));
  if (dim) {
    const mask = el("mask", { id: "guide-spot" }, defs);
    el("rect", { x: 0, y: 0, width: W, height: H, fill: "white" }, mask);
    for (const b of boxes) el("rect", { x: b.x, y: b.y, width: b.w, height: b.h, rx: b.rx, fill: "black" }, mask);
    el("rect", { x: 0, y: 0, width: W, height: H, fill: "rgba(12,20,17,0.38)", mask: "url(#guide-spot)" });
  }
  for (const b of boxes) {
    el("rect", { x: b.x, y: b.y, width: b.w, height: b.h, rx: b.rx, fill: "none", stroke: "white", "stroke-width": 6 });
    el("rect", { x: b.x, y: b.y, width: b.w, height: b.h, rx: b.rx, fill: "none", stroke: "url(#guide-ink)", "stroke-width": 3 });
  }
  const r = 13, clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  for (const b of boxes) {
    const right = b.x + b.w, bottom = b.y + b.h, midX = b.x + b.w / 2, midY = b.y + b.h / 2;
    const spots = {
      tl: [b.x, b.y], tr: [right, b.y], bl: [b.x, bottom], br: [right, bottom],
      left: [b.x - r - 6, midY], right: [right + r + 6, midY], top: [midX, b.y - r - 6], bottom: [midX, bottom + r + 6],
    };
    const [x0, y0] = spots[b.badge];
    const cx = clamp(x0, r + 2, W - r - 2), cy = clamp(y0, r + 2, H - r - 2);
    el("circle", { cx, cy, r: r + 2, fill: "white" });
    el("circle", { cx, cy, r, fill: "url(#guide-ink)" });
    el("text", { x: cx, y: cy, fill: "white", "font-family": "Pontano Sans, system-ui, sans-serif",
                 "font-size": b.label.length > 1 ? 12 : 14, "font-weight": 700,
                 "text-anchor": "middle", "dominant-baseline": "central" }).textContent = b.label;
  }
  document.body.append(svg);
}
"""

# What a Pi Zero 2 W shows where the simulator has nothing, or this computer's own details.
PI_READINGS = r"""
(() => {
  const row = (label, html) => {
    const dt = [...document.querySelectorAll("dt")].find((d) => d.textContent.trim() === label);
    if (dt) dt.nextElementSibling.innerHTML = html;
  };
  const stat = (label, html) => {
    const s = [...document.querySelectorAll(".stat")].find((d) => d.textContent.includes(label));
    if (s) s.querySelector(".stat-value").innerHTML = html;
  };
  stat("Disk free", "84<small>%</small>");
  stat("CPU temperature", "47<small> °C</small>");
  row("Disk", "24.3 GB free of 28.9 GB");
  row("Data folder", '<code class="small">/var/lib/perch</code>');
  row("Spaces", '<code class="small">perch-clips</code> at <code class="small">https://nyc3.digitaloceanspaces.com</code>');
  row("Uptime", "9 h 41 min");
  row("Load (1 min)", "0.38");
  row("Memory", "186 MB used of 427 MB");
  row("Power", '<span class="badge badge-ok">OK</span> No undervoltage or throttling reported');
  row("Wi-Fi", "Backyard, -58 dBm");
  row("Clock", "Synced");
  for (const a of document.querySelectorAll('a[href^="http://127.0.0.1"]')) {
    a.href = "http://perch.local";
    a.textContent = "http://perch.local";
  }
})()
"""

# Fonts, the pictures in view, and a moment for anything that redraws after load.
SETTLE = """
(async () => {
  await document.fonts.ready;
  const inView = [...document.images].filter((i) => {
    const r = i.getBoundingClientRect();
    return !i.hidden && r.bottom > 0 && r.top < innerHeight;
  });
  await Promise.all(inView.map((i) => i.complete ? null : new Promise((done) => {
    i.addEventListener("load", done, { once: true });
    i.addEventListener("error", done, { once: true });
    setTimeout(done, 5000);
  })));
  await new Promise((done) => setTimeout(done, 300));
})()
"""


# ---------------------------------------------------------------- browser


def find_browser() -> str:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for app in (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ):
        if os.access(app, os.X_OK):
            return app
    for cmd in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if found := shutil.which(cmd):
            return found
    caches = [Path.home() / "Library/Caches/ms-playwright", Path.home() / ".cache/ms-playwright"]
    for pattern in (
        "chromium-*/chrome-*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        "chromium-*/chrome-linux*/chrome",
        "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
    ):
        found = sorted((p for c in caches for p in c.glob(pattern)), key=lambda p: str(p))
        if found:
            return str(found[-1])
    brave = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
    if os.access(brave, os.X_OK):
        return brave
    sys.exit("No Chromium-based browser found. Set CHROME to one.")


class Browser:
    """A headless browser driven over the DevTools protocol on a pipe: JSON messages, each ended by NUL."""

    def __init__(self, exe: str, profile: Path):
        to_browser, self._out = os.pipe()
        self._in, from_browser = os.pipe()

        def pipes_on_3_and_4() -> None:  # the browser reads commands on fd 3 and writes on fd 4
            a = fcntl.fcntl(to_browser, fcntl.F_DUPFD, 10)
            b = fcntl.fcntl(from_browser, fcntl.F_DUPFD, 10)
            os.dup2(a, 3)
            os.dup2(b, 4)

        headless = "--headless" if "headless-shell" in exe else "--headless=new"
        self.proc = subprocess.Popen(
            [exe, headless, "--remote-debugging-pipe", f"--user-data-dir={profile}", "--no-first-run",
             "--no-default-browser-check", "--hide-scrollbars", "--mute-audio", "--force-color-profile=srgb",
             "--disable-features=Translate,MediaRouter", "about:blank"],
            preexec_fn=pipes_on_3_and_4, close_fds=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        os.close(to_browser)
        os.close(from_browser)
        self._buf = b""
        self._id = 0
        self.events: list[dict[str, Any]] = []

    def _message(self, timeout: float) -> dict[str, Any]:
        while b"\0" not in self._buf:
            ready, _, _ = select.select([self._in], [], [], max(timeout, 0.05))
            if not ready:
                raise TimeoutError("the browser stopped answering")
            chunk = os.read(self._in, 1 << 20)
            if not chunk:
                raise RuntimeError("the browser closed")
            self._buf += chunk
        raw, _, self._buf = self._buf.partition(b"\0")
        return json.loads(raw)

    def call(self, method: str, params: dict | None = None, session: str | None = None, timeout: float = 60) -> dict:
        self._id += 1
        mid = self._id
        msg: dict[str, Any] = {"id": mid, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        data = json.dumps(msg).encode() + b"\0"
        while data:
            data = data[os.write(self._out, data):]
        deadline = time.monotonic() + timeout
        while True:
            m = self._message(deadline - time.monotonic())
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error'].get('message')}")
                return m.get("result", {})
            if "method" in m:
                self.events.append(m)

    def wait_event(self, method: str, session: str, timeout: float = 30) -> dict:
        deadline = time.monotonic() + timeout
        while True:
            for i, e in enumerate(self.events):
                if e["method"] == method and e.get("sessionId") == session:
                    return self.events.pop(i)
            m = self._message(deadline - time.monotonic())
            if "method" in m:
                self.events.append(m)

    def close(self) -> None:
        try:
            self.call("Browser.close", timeout=5)
        except Exception:
            pass
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()


class Page:
    def __init__(self, browser: Browser, base: str, only: list[str]):
        self.b = browser
        self.base = base
        self.only = only
        target = browser.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.session = browser.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        self.call("Page.enable")
        self.call("Page.addScriptToEvaluateOnNewDocument", {"source": PAGE_SETUP})
        self.scheme = "light"
        self.size(*DESKTOP)

    def call(self, method: str, params: dict | None = None) -> dict:
        return self.b.call(method, params, self.session)

    def size(self, width: int, height: int, mobile: bool = False) -> None:
        self.call("Emulation.setDeviceMetricsOverride",
                  {"width": width, "height": height, "deviceScaleFactor": 2, "mobile": mobile})
        self.call("Emulation.setTouchEmulationEnabled", {"enabled": mobile, "maxTouchPoints": 5})
        self.theme(self.scheme)

    def theme(self, scheme: str) -> None:
        self.scheme = scheme
        self.call("Emulation.setEmulatedMedia", {"features": [
            {"name": "prefers-color-scheme", "value": scheme},
            {"name": "prefers-reduced-motion", "value": "reduce"},  # no entrance animations or transitions
        ]})

    def eval(self, js: str) -> Any:
        r = self.call("Runtime.evaluate", {"expression": js, "awaitPromise": True, "returnByValue": True})
        if "exceptionDetails" in r:
            detail = r["exceptionDetails"]
            raise RuntimeError(detail.get("exception", {}).get("description") or detail.get("text"))
        return r.get("result", {}).get("value")

    def _navigating(self, start: Callable[[], Any]) -> None:
        self.b.events = [e for e in self.b.events if e.get("sessionId") != self.session]
        start()
        self.b.wait_event("Page.loadEventFired", self.session)
        self.eval(SETTLE)

    def goto(self, path: str) -> None:
        """Open a dashboard page, or any address that starts with a scheme."""
        url = path if "://" in path else self.base + path
        self._navigating(lambda: self.call("Page.navigate", {"url": url}))

    def show_sim(self, on: bool) -> None:
        """Show the simulator's own buttons and notes from the next page on (they're hidden by default)."""
        self.eval(f"sessionStorage.{'setItem' if on else 'removeItem'}('guide-show-sim', '1')")

    def submit(self, js: str) -> None:
        """Run `js`, which submits a form or follows a link, and wait for the next page."""
        self._navigating(lambda: self.eval(js))

    def fill(self, values: dict[str, str]) -> str:
        """JS that fills form fields by name."""
        return "".join(f"document.querySelector('[name={k}]').value = {json.dumps(v)};" for k, v in values.items())

    def wait_until(self, js: str, timeout: float = 30, what: str = "the page") -> None:
        deadline = time.monotonic() + timeout
        while not self.eval(js):
            if time.monotonic() > deadline:
                raise TimeoutError(f"waited too long for {what}")
            time.sleep(0.25)

    def scroll_to(self, sel: str, top: int = 88) -> None:
        self.eval(f"scrollTo(0, document.querySelector({json.dumps(sel)}).getBoundingClientRect().top + scrollY - {top})")
        self.eval(SETTLE)

    def annotate(self, marks: list[dict], dim: bool = True, pi: bool = True) -> None:
        if pi:
            self.eval(PI_READINGS)
        self.eval(f"({ANNOTATE})({json.dumps(marks)}, {json.dumps(dim)}, {json.dumps(INK)})")

    def clear(self) -> None:
        self.eval('document.getElementById("guide-annotations")?.remove()')

    def save(self, name: str, crop: list[str] | None = None, margin: int = 24, pi: bool = True) -> None:
        """Save the viewport, or the area around the elements in `crop`, as screenshots/<name>.webp.
        `pi` fills in the readings only a Pi has; leave it off for pages that aren't the dashboard."""
        if self.only and not any(name.startswith(o) for o in self.only):
            self.clear()
            return
        if pi:
            self.eval(PI_READINGS)
        params: dict[str, Any] = {"format": "webp", "quality": 88}
        if crop:
            x, y, w, h = self.eval(f"""(() => {{
                const rs = {json.dumps(crop)}.map((s) => document.querySelector(s).getBoundingClientRect());
                const m = {margin}, l = Math.max(0, Math.min(...rs.map((r) => r.left)) - m);
                const t = Math.max(0, Math.min(...rs.map((r) => r.top)) - m);
                const r = Math.min(innerWidth, Math.max(...rs.map((r) => r.right)) + m);
                const b = Math.min(innerHeight, Math.max(...rs.map((r) => r.bottom)) + m);
                return [l + scrollX, t + scrollY, r - l, b - t];
            }})()""")
            params["clip"] = {"x": x, "y": y, "width": w, "height": h, "scale": 1}
        data = self.call("Page.captureScreenshot", params)["data"]
        SHOTS.mkdir(parents=True, exist_ok=True)
        (SHOTS / f"{name}.webp").write_bytes(base64.b64decode(data))
        print(f"  saved screenshots/{name}.webp")
        self.clear()


# ---------------------------------------------------------------- the simulator and its data


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def perch(*args: str) -> None:
    subprocess.run([str(PERCH), *args], check=True, stdout=subprocess.DEVNULL)


def wait_for(check: Callable[[], bool], timeout: float, what: str) -> None:
    deadline = time.monotonic() + timeout
    while not check():
        if time.monotonic() > deadline:
            raise TimeoutError(f"waited too long for {what}")
        time.sleep(0.5)


def query(data: Path, sql: str, *args: Any) -> Any:
    with sqlite3.connect(data / DB_FILE, timeout=15) as conn:
        return conn.execute(sql, args).fetchone()[0]


def start_of_today() -> float:
    return datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def send_birds(page: Page, data: Path, wanted: int) -> None:
    """Send birds one at a time until there are `wanted` clips from today."""
    today = start_of_today()
    have = query(data, "SELECT count(*) FROM clips WHERE started_at >= ?", today)
    if have < wanted:
        print(f"Sending {wanted - have} birds, one at a time (about 20 s each)")
    while have < wanted:
        page.eval("fetch('/sim/bird', { method: 'POST' }).then((r) => r.status)")
        wait_for(lambda: query(data, "SELECT count(*) FROM clips WHERE started_at >= ?", today) > have, 120, "a clip")
        have += 1
        time.sleep(2)  # so the next bird makes a clip of its own


def copy_history(data: Path) -> None:
    """Copy today's clips back over the past week, at the times in HISTORY. Once per data folder."""
    today = start_of_today()
    if query(data, "SELECT count(*) FROM clips WHERE started_at < ?", today):
        return
    conn = connect(data / DB_FILE)
    storage = Storage(data)
    sources = conn.execute("SELECT * FROM clips WHERE started_at >= ? ORDER BY started_at", (today,)).fetchall()
    rng = random.Random(7)
    midnight = datetime.fromtimestamp(today).astimezone()
    for days_ago, times in HISTORY:
        for hhmm in times:
            src = sources[rng.randrange(len(sources))]
            h, m = map(int, hhmm.split(":"))
            day = (midnight - timedelta(days=days_ago)).replace(tzinfo=None)
            start = day.replace(hour=h, minute=m, second=rng.randrange(60)).astimezone()
            end = start + timedelta(seconds=src["ended_at"] - src["started_at"])
            name = choose_name(clip_name(start, end), lambda n: name_taken(conn, storage, n))
            shutil.copytree(storage.clip_dir(src["name"]), storage.clip_dir(name))
            meta_file = storage.clip_dir(name) / "meta.json"
            meta = json.loads(meta_file.read_text())
            meta.update(name=name, started_at=start.isoformat(), ended_at=end.isoformat(),
                        started_ts=start.timestamp(), ended_ts=end.timestamp())
            meta_file.write_text(json.dumps(meta, indent=2))
            synced = None if src["time_synced"] is None else bool(src["time_synced"])
            insert_clip(conn, NewClip(name, start.timestamp(), end.timestamp(), src["size_bytes"],
                                      src["motion_score"], synced))
    conn.close()
    print(f"Copied {sum(len(t) for _, t in HISTORY)} visits over the past {len(HISTORY)} days")


def as_on_a_pi(data: Path) -> None:
    """Mark every clip as recorded by the Pi camera, with the clock synced (the simulator says neither)."""
    storage = Storage(data)
    for meta_file in storage.clips_dir.glob("*/meta.json"):
        meta = json.loads(meta_file.read_text())
        meta["camera"] = {**meta.get("camera", {}), "backend": "picamera2", "width": 1920, "height": 1080,
                          "framerate": 30.0, "source": "camera"}
        meta["time_synced"] = True
        meta_file.write_text(json.dumps(meta, indent=2))
    with sqlite3.connect(data / DB_FILE, timeout=15) as conn:
        conn.execute("UPDATE clips SET time_synced = 1")


def local_zone() -> str | None:
    """This computer's IANA time zone, such as America/New_York, from /etc/localtime."""
    try:
        target = os.path.realpath("/etc/localtime")
    except OSError:
        return None
    return target.split("zoneinfo/", 1)[1] if "zoneinfo/" in target else None


# ---------------------------------------------------------------- the shots


def shots(page: Page, data: Path) -> None:
    login(page)
    send_birds(page, data, REAL_CLIPS)
    copy_history(data)
    as_on_a_pi(data)
    wait_for(lambda: query(data, "SELECT count(*) FROM clips WHERE upload_status = 'pending'") == 0, 120, "uploads")

    # Tour, with the default-password warning a new Perch shows.
    page.goto("/")
    page.annotate([
        {"sel": ".brand", "badge": "bl"},
        {"sel": ".nav", "badge": "tl"},
        {"sel": ".menu > summary", "pad": 6, "rx": 30, "badge": "left"},
        {"sel": ".callout", "text": "default password", "pad": 3, "badge": "tl"},
        {"sel": ".page-head", "pad": 3, "badge": "tl"},
    ])
    page.save("tour")

    page.size(*PHONE, mobile=True)
    page.goto("/")
    page.annotate([
        {"sel": ".nav", "pad": 2, "rx": 0, "badge": "top"},
        {"sel": ".menu > summary", "pad": 6, "rx": 30, "badge": "left"},
    ])
    page.save("tour-phone")
    page.size(*DESKTOP)

    page.goto("/")
    page.eval("document.querySelector('.menu > summary').click()")
    page.eval(SETTLE)
    page.annotate([
        {"sel": ".menu-who", "pad": 2, "badge": "left"},
        {"sel": ".menu-theme", "pad": 2, "rx": 22, "badge": "left"},
        {"sel": ".menu-item[href='/account']", "pad": 1, "badge": "left"},
        {"sel": ".menu-panel form .menu-item", "pad": 1, "badge": "left"},
    ], dim=False)
    page.save("menu", crop=[".menu > summary", ".menu-panel"], margin=40)

    page.goto("/account")
    page.annotate([
        {"sel": ".panel:has([name=current])", "badge": "tl"},
        {"sel": ".theme-options", "badge": "tl"},
        {"sel": "form.panel-actions[action='/logout']", "badge": "left"},
    ])
    page.save("account")

    # Change the password, as everyone should, which also clears the warning from the other shots.
    password = secrets.token_urlsafe(12)
    page.submit(page.fill({"current": "perchPassword", "new": password, "confirm": password})
                + "document.querySelector('[name=current]').form.submit()")

    # Clips, with a fresh visit arriving while the page is open.
    page.size(1280, 900)
    page.goto("/")
    page.eval("fetch('/sim/bird', { method: 'POST' })")
    page.wait_until("!document.getElementById('new-clips').hidden", 120, "the new-clips button")
    page.eval(SETTLE)
    page.annotate([
        {"sel": ".day-picker", "badge": "tl"},
        {"sel": "#new-clips", "rx": 24, "badge": "left"},
        {"sel": ".group-title", "badge": "left"},
        {"sel": ".card .thumb", "badge": "tl"},
        {"sel": ".card .card-body", "nth": 1, "badge": "tl"},
    ])
    page.save("clips")
    page.size(*DESKTOP)

    names = page.eval("[...document.querySelectorAll('.card')].map((a) => a.getAttribute('href'))")
    page.size(1280, 1000)
    page.goto(names[1])
    page.annotate([
        {"sel": ".crumbs", "badge": "left"},
        {"sel": ".clip-nav", "badge": "tl"},
        {"sel": ".player", "badge": "tl"},
        {"sel": "dd", "text": "Uploaded", "pad": 3, "badge": "tr"},
        {"sel": ".panel-actions a[download]", "badge": "tl"},
        {"sel": ".panel-actions .btn-danger", "badge": "tr"},
    ])
    page.save("clip")

    page.size(1280, 1080)
    page.goto("/activity?days=7")
    page.annotate([
        {"sel": ".page-head .segmented", "rx": 24, "badge": "left"},
        {"sel": ".stats", "badge": "tl"},
        {"sel": ".panel:has(.bars-days)", "badge": "tl"},
        {"sel": ".two-col > .panel", "nth": 0, "badge": "tl"},
        {"sel": ".two-col > .panel", "nth": 1, "badge": "tl"},
    ])
    page.save("activity")

    page.size(1280, 980)
    page.goto("/camera")
    page.wait_until("(() => { const i = document.getElementById('preview-img'); return !i.hidden && i.complete && i.naturalWidth > 0; })()",
                    30, "the live view")
    page.eval(SETTLE)
    page.annotate([
        {"sel": "#preview", "badge": "tl"},
        {"sel": ".focus-reading", "badge": "left"},
        {"sel": ".panel:has(#focus-title) .check", "badge": "left"},
        {"sel": ["#focus", ".range-ends"], "pad": 6, "badge": "left"},
        {"sel": ".region-row", "badge": "left"},
        {"sel": "#motion-form .with-unit", "badge": "left"},
    ])
    page.save("camera")

    # Wi-Fi, on the home network.
    page.size(1280, 1340)
    page.goto("/wifi")
    page.submit("document.getElementById('scan-form').submit()")
    page.annotate([
        {"sel": "section[aria-labelledby='status-title']", "badge": "tl"},
        {"sel": ".hero-action .btn", "rx": 30, "badge": "left"},
        {"sel": "#join button[form=scan-form]", "rx": 30, "badge": "left"},
        {"sel": "#join .net-list", "badge": "left"},
        {"sel": "#join .field", "badge": "left"},
        {"sel": "#join details.more", "badge": "left"},
        {"sel": "#join .join-btn", "rx": 30, "badge": "left"},
    ])
    page.save("wifi")
    page.size(*DESKTOP)
    page.goto("/wifi")
    page.scroll_to(".three-col")
    page.annotate([
        {"sel": ".three-col > .panel", "nth": 0, "badge": "tl"},
        {"sel": ".three-col > .panel", "nth": 1, "badge": "tl"},
        {"sel": ".three-col > .panel", "nth": 2, "badge": "tl"},
    ])
    page.save("wifi-more", crop=[".three-col"])

    page.size(1280, 960)
    page.goto("/system")
    page.annotate([
        {"sel": ".stats", "badge": "tl"},
        {"sel": ".two-col > .panel", "nth": 0, "badge": "tl"},
        {"sel": ".two-col > .panel", "nth": 1, "badge": "tl"},
    ])
    page.save("system")
    page.size(*DESKTOP)

    # Plain pictures for the README and the Appearance section, light and dark.
    page.goto("/")
    page.save("readme-clips-light")
    page.theme("dark")
    page.goto("/")
    page.save("readme-clips-dark")
    page.theme("light")
    page.goto(names[1])
    page.save("readme-clip")
    page.goto("/activity")
    page.save("readme-activity")
    page.goto("/camera")
    page.wait_until("!document.getElementById('preview-img').hidden", 30, "the live view")
    page.eval(SETTLE)
    page.save("readme-camera")
    page.goto("/wifi")
    page.save("readme-wifi")

    # The simulator, with its own buttons, for "Try it on your computer".
    page.show_sim(True)
    page.goto("/")
    page.annotate([
        {"sel": "form[action='/sim/bird']", "nth": 0, "pad": 4, "rx": 24, "badge": "left"},
        {"sel": ".callout-sim", "pad": 3, "badge": "tl"},
        {"sel": ".card", "nth": 0, "badge": "tl"},
    ])
    page.save("sim")
    page.goto("/wifi")
    page.scroll_to(".panel-sim", top=96)
    page.annotate([
        {"sel": [".panel-sim tr:first-child td:first-child strong", ".panel-sim tr:first-child .badge"], "pad": 10, "badge": "left"},
        {"sel": ".panel-sim tr form", "nth": 0, "pad": 4, "rx": 22, "badge": "left"},
        {"sel": ".panel-sim .panel-actions button", "pad": 4, "rx": 26, "badge": "right"},
    ])
    page.save("sim-wifi", crop=[".panel-sim"], margin=40)
    page.show_sim(False)

    # Setup mode, as a phone joined to Perch's hotspot sees it.
    page.size(*PHONE, mobile=True)
    page.eval("fetch('/sim/wifi/button', { method: 'POST' })")
    page.goto("/wifi")
    page.wait_until("!!document.querySelector('.hero-wait')", 30, "setup mode")
    page.annotate([
        {"sel": ".hero-wait", "badge": "tl"},
        {"sel": ".steps", "badge": "tl"},
        {"sel": ".setup-more", "badge": "tl"},
    ])
    page.save("setup-phone")
    page.eval("document.querySelector('#join input[value=Backyard]').click()")
    page.eval(page.fill({"password": "birdseed"}))  # the simulator's pretend router
    page.scroll_to("#join .net-list", top=76)
    page.annotate([
        {"sel": "#join .net-list", "badge": "tl"},
        {"sel": "#join .field", "badge": "tl"},
        {"sel": "#join .join-btn", "rx": 30, "badge": "tl"},
    ])
    page.save("setup-join-phone")
    page.submit("document.getElementById('join').submit()")
    page.save("setup-switching-phone")

    # The cover of the picture instructions, for the home page and the instructions page.
    page.size(*COVER)
    page.goto((REPO / "docs" / "assembly" / "index.html").as_uri())
    page.save("instructions-cover", crop=["#cover"], margin=0, pi=False)


def login(page: Page) -> None:
    page.goto("/login")
    page.annotate([
        {"sel": "[name=username]", "badge": "left"},
        {"sel": ".reveal", "rx": 10, "badge": "right"},
        {"sel": ".login-card .btn-primary", "rx": 30, "badge": "left"},
    ], dim=False)
    page.save("login", crop=[".login-card"], margin=48)
    page.submit(page.fill({"username": "perchAdmin", "password": "perchPassword"})
                + "document.querySelector('[name=username]').form.submit()")


# ---------------------------------------------------------------- check


def check() -> int:
    """Every screenshot is used by a page, and every one a page uses exists."""
    used: dict[str, list[str]] = {}
    pages = [REPO / "README.md"] + sorted(
        p for p in [*DOCS.rglob("*.md"), *(DOCS / ".vitepress").rglob("*.vue")] if "node_modules" not in p.parts
    )
    for page in pages:
        for name in re.findall(r"screenshots/([\w.-]+\.webp)", page.read_text()):
            used.setdefault(name, []).append(page.relative_to(REPO).as_posix())
    have = {p.name for p in SHOTS.glob("*.webp")}
    problems = [f"missing: screenshots/{n} (used in {', '.join(sorted(set(used[n])))})" for n in sorted(set(used) - have)]
    problems += [f"unused: screenshots/{n}" for n in sorted(have - set(used))]
    for p in problems:
        print(p)
    print("Screenshots OK" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


# ---------------------------------------------------------------- main


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("only", nargs="*", help="save only the shots whose names start with these")
    parser.add_argument("--data-dir", type=Path, help="keep the simulator's data here and reuse it (default: a temporary folder)")
    parser.add_argument("--check", action="store_true", help="check that every screenshot is used and every used one exists")
    args = parser.parse_args()
    if args.check:
        return check()

    temp = None if args.data_dir else tempfile.mkdtemp(prefix="perch-guide-")
    data = (args.data_dir or Path(temp)).resolve()
    profile = Path(tempfile.mkdtemp(prefix="perch-guide-browser-"))
    sim = None
    browser = None
    try:
        data.mkdir(parents=True, exist_ok=True)
        # The default login (a kept data folder has a changed password from last time), a name for
        # the device, and the camera set up as on the Camera page.
        perch("--data-dir", str(data), "reset-password")
        perch("--data-dir", str(data), "set", "device_id", "backyard-perch")
        perch("--data-dir", str(data), "set", "lens_position", "8.5")
        if zone := local_zone():
            perch("--data-dir", str(data), "set", "timezone", zone)
        perch("--data-dir", str(data), "set", "motion_region", "[0.12, 0.3, 0.76, 0.55]")

        port, s3_port = free_port(), free_port()
        base = f"http://127.0.0.1:{port}"
        log = open(data / "capture-sim.log", "w")
        sim = subprocess.Popen(
            [str(PERCH), "--data-dir", str(data), "sim", "--port", str(port), "--s3-port", str(s3_port),
             "--bird-interval", "0"],
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )

        def up() -> bool:
            try:
                return urllib.request.urlopen(base + "/healthz", timeout=2).status == 200
            except OSError:
                return False

        wait_for(up, 60, f"the simulator (log: {data / 'capture-sim.log'})")
        exe = find_browser()
        print(f"Simulator on {base}; browser: {exe}")
        browser = Browser(exe, profile)
        shots(Page(browser, base, args.only), data)
    finally:
        if browser:
            browser.close()
        if sim and sim.poll() is None:
            os.killpg(sim.pid, signal.SIGINT)
            try:
                sim.wait(20)
            except subprocess.TimeoutExpired:
                os.killpg(sim.pid, signal.SIGKILL)
        shutil.rmtree(profile, ignore_errors=True)
        if temp:
            shutil.rmtree(temp, ignore_errors=True)
    return check()


if __name__ == "__main__":
    sys.exit(main())
