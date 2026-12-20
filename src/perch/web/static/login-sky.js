// The login page's sky: a small, slow flock behind the glass card (Vanta Birds on three.js r134,
// both MIT, in this folder). It loads only after the page has drawn, so the form is usable at once,
// and not at all with reduced motion or Save-Data: the faint wash in style.css stays instead.
(() => {
  const sky = document.querySelector(".login-sky");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  if (!sky || still.matches || navigator.connection?.saveData) return;

  const version = new URL(document.currentScript.src).search; // ?v=… like this file's own link
  const load = (name) => new Promise((done, fail) => {
    const s = document.createElement("script");
    s.src = `/static/${name}${version}`;
    s.onload = done;
    s.onerror = fail;
    document.head.append(s);
  });

  // A theme colour as a number, as three.js wants it.
  const colour = (token) => {
    const probe = document.createElement("i");
    probe.style.color = `var(${token})`;
    sky.append(probe);
    const [r, g, b] = getComputedStyle(probe).color.match(/\d+/g).map(Number);
    probe.remove();
    return (r << 16) | (g << 8) | b;
  };

  let flock = null;
  const stop = () => {
    flock?.destroy();
    flock = null;
  };
  const start = () => {
    stop();
    const narrow = innerWidth < 640; // the scene doesn't scale with the screen, so birds would look big
    flock = window.VANTA.BIRDS({
      el: sky,
      THREE: window.THREE,
      mouseControls: true, // they keep clear of the pointer
      touchControls: false,
      gyroControls: false,
      backgroundColor: colour("--bg"),
      backgroundAlpha: 0, // the page's own background shows through
      color1: colour("--primary"),
      color2: colour("--blue"),
      colorMode: "lerp",
      quantity: 3, // 64 birds; Vanta's demo has 1,024
      birdSize: narrow ? 0.5 : 0.9,
      wingSpan: narrow ? 16 : 22,
      speedLimit: 2.5,
      separation: 60,
      alignment: 30,
      cohesion: 25,
    });
  };

  addEventListener("load", () => {
    setTimeout(() => {
      load("three.min.js")
        .then(() => load("vanta.birds.min.js"))
        .then(() => { if (!still.matches) start(); })
        .catch(() => { /* no sky: the wash stays */ });
    }, 120);
  }, { once: true });

  // Recolour when the computer switches between light and dark; stop if motion is turned off.
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (flock) start(); });
  still.addEventListener("change", () => { if (still.matches) stop(); });
})();
