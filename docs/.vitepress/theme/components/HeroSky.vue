<script setup lang="ts">
// The flock behind the home page's hero: the same Vanta Birds on three.js r134 (both MIT) as the
// dashboard's login page, from the same files in src/perch/web/static, with the same settings.
// It loads after the page has drawn, and not at all with reduced motion, Save-Data or no WebGL:
// the faint wash behind it stays instead.
import { useData } from "vitepress";
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import threeUrl from "../../../../src/perch/web/static/three.min.js?url";
import vantaUrl from "../../../../src/perch/web/static/vanta.birds.min.js?url";

type Flock = { destroy(): void };
type Vanta = { BIRDS(options: Record<string, unknown>): Flock };
declare global {
  interface Window {
    THREE?: unknown;
    VANTA?: Vanta;
  }
}

const sky = ref<HTMLElement>();
const { isDark } = useData();
let flock: Flock | null = null;
let still: MediaQueryList | undefined;
let gone = false;

const load = (src: string) =>
  new Promise<void>((done, fail) => {
    if (document.querySelector(`script[src="${src}"]`)) return done();
    const s = document.createElement("script");
    s.src = src;
    s.onload = () => done();
    s.onerror = fail;
    document.head.append(s);
  });

// A theme colour as a number, as three.js wants it.
const colour = (token: string) => {
  const probe = document.createElement("i");
  probe.style.color = `var(${token})`;
  sky.value!.append(probe);
  const [r, g, b] = getComputedStyle(probe).color.match(/\d+/g)!.map(Number);
  probe.remove();
  return (r! << 16) | (g! << 8) | b!;
};

const stop = () => {
  flock?.destroy();
  flock = null;
};
const start = () => {
  stop();
  if (gone || !sky.value || !window.VANTA) return;
  const narrow = innerWidth < 640; // the scene doesn't scale with the screen, so birds would look big
  flock = window.VANTA.BIRDS({
    el: sky.value,
    THREE: window.THREE,
    mouseControls: true, // they keep clear of the pointer
    touchControls: false,
    gyroControls: false,
    backgroundColor: colour("--vp-c-bg"),
    backgroundAlpha: 0, // the page's own background shows through
    color1: colour("--vp-c-brand-1"),
    color2: colour("--perch-blue"),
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

// Without WebGL, Vanta and three.js would only log errors.
const canDraw = () => {
  try {
    return !!document.createElement("canvas").getContext("webgl");
  } catch {
    return false;
  }
};

const onMotionChange = () => {
  if (still?.matches) stop();
};

onMounted(() => {
  still = matchMedia("(prefers-reduced-motion: reduce)");
  const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;
  if (still.matches || saveData || !canDraw()) return;
  still.addEventListener("change", onMotionChange);
  const begin = () =>
    setTimeout(() => {
      load(threeUrl)
        .then(() => load(vantaUrl))
        .then(() => {
          if (!still!.matches) start();
        })
        .catch(() => {
          /* no flock: the wash stays */
        });
    }, 120);
  if (document.readyState === "complete") begin();
  else addEventListener("load", begin, { once: true });
});

// Recolour when the page switches between light and dark.
watch(isDark, () => {
  if (flock) requestAnimationFrame(start);
});

onBeforeUnmount(() => {
  gone = true;
  still?.removeEventListener("change", onMotionChange);
  stop();
});
</script>

<template>
  <div ref="sky" class="hero-sky" aria-hidden="true" />
</template>

<style scoped>
.hero-sky {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background:
    radial-gradient(42rem 30rem at 10% 85%, var(--perch-glow-b), transparent 64%),
    radial-gradient(38rem 28rem at 92% 30%, var(--perch-glow-a), transparent 64%);
}
.hero-sky :deep(canvas) {
  opacity: 0.55;
  animation: sky-in 1.6s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
@keyframes sky-in {
  from {
    opacity: 0;
  }
}
</style>
