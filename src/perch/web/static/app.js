// Perch dashboard: small behaviours shared by every page. No framework; loaded with defer.
// The theme itself is applied before first paint by the snippet in base.html's <head>.
(() => {
  "use strict";
  const root = document.documentElement;
  const THEME_KEY = "perch-theme";
  const FLASH_KEY = "perch-flash";
  const ICONS = document.querySelector('meta[name="perch-icons"]')?.content || "/static/icons.svg";
  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

  // ---- theme: Light / Dark / System ------------------------------------------------

  function storedTheme() {
    try {
      const t = localStorage.getItem(THEME_KEY);
      return t === "light" || t === "dark" ? t : "system";
    } catch (e) {
      return "system";
    }
  }

  function applyTheme(choice) {
    if (choice === "light" || choice === "dark") root.dataset.theme = choice;
    else delete root.dataset.theme;
    const dark = choice === "dark" || (choice === "system" && darkQuery.matches);
    // The browser's own chrome (address bar on phones) follows along.
    document.querySelectorAll('meta[name="theme-color"]').forEach((m) => {
      m.content = choice === "system" ? m.dataset.system : dark ? "#0b1412" : "#f2f7f5";
    });
    document.querySelectorAll("[data-theme-choice]").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.themeChoice === choice));
    });
  }

  function chooseTheme(choice) {
    try {
      if (choice === "system") localStorage.removeItem(THEME_KEY);
      else localStorage.setItem(THEME_KEY, choice);
    } catch (e) { /* private mode: still switch for this page */ }
    root.classList.add("theme-fade");
    applyTheme(choice);
    clearTimeout(chooseTheme.timer);
    chooseTheme.timer = setTimeout(() => root.classList.remove("theme-fade"), 320);
  }

  document.querySelectorAll('meta[name="theme-color"]').forEach((m) => { m.dataset.system = m.content; });
  applyTheme(storedTheme());
  darkQuery.addEventListener?.("change", () => applyTheme(storedTheme()));
  // Another tab changed it.
  window.addEventListener("storage", (e) => { if (e.key === THEME_KEY) applyTheme(storedTheme()); });

  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-theme-choice]");
    if (b) chooseTheme(b.dataset.themeChoice);
  });

  // ---- account menu (a <details>): animate closed; close on outside click and Escape ----

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  // A <details> hides its content the moment it closes, so play the exit first, then close.
  function closeMenu(d) {
    if (!d.open || d.classList.contains("is-closing")) return;
    const panel = d.querySelector(".menu-panel");
    if (reducedMotion.matches || !panel) { d.open = false; return; }
    d.classList.add("is-closing");
    const finish = () => {
      clearTimeout(d.closeTimer);
      panel.removeEventListener("animationend", onEnd);
      if (!d.classList.contains("is-closing")) return; // reopened meanwhile
      d.classList.remove("is-closing");
      d.open = false;
    };
    const onEnd = (e) => { if (e.target === panel) finish(); };
    panel.addEventListener("animationend", onEnd);
    d.closeTimer = setTimeout(finish, 300); // in case the animation never runs
  }

  document.addEventListener("click", (e) => {
    const summary = e.target.closest("details.menu > summary");
    if (summary) {
      const d = summary.parentElement;
      if (d.classList.contains("is-closing")) {
        // Clicked again while it was closing: keep it open; the panel plays its entrance again.
        e.preventDefault();
        clearTimeout(d.closeTimer);
        d.classList.remove("is-closing");
      } else if (d.open) {
        e.preventDefault();
        closeMenu(d);
      }
    }
    document.querySelectorAll("details.menu[open]").forEach((d) => {
      if (!d.contains(e.target)) closeMenu(d);
    });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    document.querySelectorAll("details.menu[open]").forEach((d) => {
      closeMenu(d);
      d.querySelector("summary")?.focus();
    });
  });

  // ---- acknowledge every action at once ----------------------------------------------

  function startLoading() {
    root.classList.add("is-loading");
    clearTimeout(startLoading.timer);
    // A download or a cancelled navigation never unloads the page; don't leave the bar running.
    startLoading.timer = setTimeout(() => root.classList.remove("is-loading"), 8000);
  }

  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.target || a.hasAttribute("download") || a.dataset.noProgress !== undefined) return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin) return;
    if (url.pathname === location.pathname && url.search === location.search && url.hash) return;
    startLoading();
  });

  // Forms: show a pending state on the button that was pressed, and refuse a second submit.
  document.addEventListener("submit", (e) => {
    const form = e.target;
    if (e.defaultPrevented) return;
    if (form.dataset.busy) {
      e.preventDefault();
      return;
    }
    form.dataset.busy = "1";
    const button = e.submitter || form.querySelector('[type="submit"]');
    if (button && form.method.toLowerCase() === "post") {
      button.dataset.idle = button.innerHTML;
      button.classList.add("is-busy");
      button.setAttribute("aria-disabled", "true");
      const label = document.createElement("span");
      label.textContent = button.dataset.busy || button.textContent.trim();
      const spin = document.createElement("span");
      spin.className = "spinner";
      spin.setAttribute("aria-hidden", "true");
      button.replaceChildren(spin, label);
    }
    if (form.dataset.done) {
      try {
        sessionStorage.setItem(FLASH_KEY, JSON.stringify({
          text: form.dataset.done,
          path: form.dataset.donePath || location.pathname,
          at: Date.now(),
        }));
      } catch (err) { /* no storage: no toast */ }
    }
    startLoading();
  });

  // Coming back with the Back button shows the page as it was left: undo the pending states.
  window.addEventListener("pageshow", (e) => {
    root.classList.remove("is-loading");
    if (!e.persisted) return;
    document.querySelectorAll("form[data-busy]").forEach((f) => { delete f.dataset.busy; });
    document.querySelectorAll(".btn.is-busy").forEach((b) => {
      b.innerHTML = b.dataset.idle || b.innerHTML;
      b.classList.remove("is-busy");
      b.removeAttribute("aria-disabled");
    });
  });

  // ---- page transitions ----------------------------------------------------------------
  // As a page is left with a view transition (style.css turns them on), work out what kind of
  // move it is, name the element that should carry over, and leave a note. The snippet in
  // base.html's <head> reads the note as the next page first draws.

  const VT_KEY = "perch-vt";
  let lastLink = null; // for browsers that don't say where a navigation goes
  document.addEventListener("click", (e) => {
    const a = e.target.closest?.("a[href]");
    if (a) lastLink = { href: a.href, at: Date.now() };
  }, true);
  document.addEventListener("submit", () => { lastLink = null; }, true);

  function where(url) {
    if (!url) return null;
    const u = new URL(url, location.href);
    if (u.origin !== location.origin) return null;
    const m = u.pathname.match(/^\/clips\/([^/]+)$/);
    return { path: u.pathname, list: u.pathname === "/", clip: m ? decodeURIComponent(m[1]) : null };
  }

  window.addEventListener("pageswap", (e) => {
    if (!e.viewTransition) return;
    e.viewTransition.ready.catch(() => {}); // rejects when the browser skips it, which isn't an error
    const recent = lastLink && Date.now() - lastLink.at < 5000 ? lastLink.href : null;
    const from = where(location.href);
    const to = where(e.activation?.entry?.url || recent);
    if (!to) return;
    let kind = "";
    let el = null;
    if (from.list && to.clip) {
      kind = "open"; // the card's thumbnail grows into the player
      el = document.querySelector(`.card[href="/clips/${CSS.escape(to.clip)}"] .thumb`);
    } else if (from.clip && to.list) {
      kind = "close"; // the player shrinks back into its card
      el = document.querySelector(".player");
    } else if (from.clip && to.clip && from.clip !== to.clip) {
      // Clip names start with the date and time, so they sort oldest first.
      kind = to.clip > from.clip ? "newer" : "older";
      el = document.querySelector(".page");
    }
    if (!kind) return;
    if (el) {
      el.style.viewTransitionName = el.matches(".page") ? "page" : "clip-media";
      // Unname it afterwards, in case this page comes back from the back/forward cache.
      const unname = () => { el.style.viewTransitionName = ""; };
      e.viewTransition.finished.then(unname, unname); // it rejects if the browser drops the transition
    }
    try {
      sessionStorage.setItem(VT_KEY, JSON.stringify({
        kind, clip: kind === "close" ? from.clip : to.clip, to: to.path, at: Date.now(),
      }));
    } catch (err) { /* no storage: a plain cross-fade */ }
  });

  // ---- toasts --------------------------------------------------------------------------

  function toast(text) {
    const box = document.getElementById("toasts");
    if (!box) return;
    const t = document.createElement("div");
    t.className = "toast";
    t.setAttribute("role", "status");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "icon");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
    use.setAttribute("href", ICONS + "#ok");
    svg.append(use);
    const span = document.createElement("span");
    span.textContent = text;
    t.append(svg, span);
    box.append(t);
    setTimeout(() => {
      t.classList.add("leaving");
      setTimeout(() => t.remove(), 300);
    }, 4200);
  }
  window.perchToast = toast;

  // A form marked data-done="…" leaves a note; show it once the page it led to has loaded.
  try {
    const raw = sessionStorage.getItem(FLASH_KEY);
    if (raw) {
      sessionStorage.removeItem(FLASH_KEY);
      const flash = JSON.parse(raw);
      const failed = document.querySelector(".alert-error") || document.body.dataset.page === "error";
      if (Date.now() - flash.at < 15000 && flash.path === location.pathname && !failed) toast(flash.text);
    }
  } catch (e) { /* ignore */ }

  // ---- small helpers -------------------------------------------------------------------

  // Show or hide a password while typing it on a phone.
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-reveal]");
    if (!b) return;
    const input = document.getElementById(b.getAttribute("aria-controls")) || b.parentElement.querySelector("input");
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    b.setAttribute("aria-pressed", String(show));
    b.setAttribute("aria-label", show ? "Hide password" : "Show password");
    b.querySelector("use")?.setAttribute("href", ICONS + (show ? "#eye-off" : "#eye"));
  });

  // Range sliders paint the part of the track before the thumb.
  function paintRange(r) {
    const min = parseFloat(r.min) || 0;
    const max = parseFloat(r.max) || 100;
    r.style.setProperty("--fill", ((parseFloat(r.value) - min) / (max - min)) * 100 + "%");
  }
  document.querySelectorAll('input[type="range"]').forEach(paintRange);
  document.addEventListener("input", (e) => { if (e.target.matches?.('input[type="range"]')) paintRange(e.target); });

  // A greeting by the time of day where the viewer is.
  document.querySelectorAll("[data-greeting]").forEach((el) => {
    const h = new Date().getHours();
    el.textContent = h < 5 ? "Good evening" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  });
})();
