<script setup lang="ts">
import { withBase } from "vitepress";
import sprite from "../../../../src/perch/web/static/icons.svg?url";
import HeroSky from "./HeroSky.vue";

// A screenshot's address with its content hash (worked out in config.ts), so a retaken picture is
// never shown from a stale cache.
declare const __PERCH_SHOTS__: Record<string, string>;
const shot = (src: string) => withBase(__PERCH_SHOTS__[src] ? `${src}?v=${__PERCH_SHOTS__[src]}` : src);

const icon = (name: string) => `${sprite}#${name}`;

const what = [
  {
    icon: "clips",
    title: "Every visit, on video",
    text: "A camera behind the seed window watches the perch. When a bird lands, Perch records a clip that starts three seconds before it arrived and ends five seconds after it leaves.",
  },
  {
    icon: "wifi",
    title: "Yours, on your Wi-Fi",
    text: "There's no app or account to sign up for. Open perch.local on your phone or laptop to watch clips and look after the feeder. Backups go to a storage bucket you own.",
  },
  {
    icon: "sun",
    title: "Made to run on sunshine",
    text: "Two small solar panels on the roof keep a 12 V battery topped up, and a USB-C port charges it after a grey week. No cable runs back to the house.",
  },
];

const steps = [
  {
    icon: "bird",
    title: "A bird lands",
    text: "Ten times a second, Perch looks at a small grey copy of the picture. Movement inside the area you drew around the perch, for a few frames in a row, means a visitor.",
  },
  {
    icon: "camera",
    title: "Perch records",
    text: "The last three seconds are always kept in memory, so the clip starts before the bird arrived. It goes to the SD card with a thumbnail when the movement stops.",
  },
  {
    icon: "cloud",
    title: "It's backed up",
    text: "Each clip uploads to your DigitalOcean Spaces bucket. Offline? Perch keeps recording and catches up later. After two weeks clips leave the SD card, and still play from Spaces.",
  },
  {
    icon: "play",
    title: "You watch",
    text: "Open the dashboard on your phone: every clip, when the birds come, a live view for focusing, Wi-Fi setup and the feeder's health. Species ID comes later.",
  },
];

const screens = [
  { src: "/screenshots/readme-clip.webp", title: "A clip", text: "Watch it, download it, or step to the next.", link: "/guide/clips" },
  { src: "/screenshots/readme-activity.webp", title: "Activity", text: "Visits per day and by hour.", link: "/guide/activity" },
  { src: "/screenshots/readme-camera.webp", title: "Camera", text: "Live view, focus and the motion area.", link: "/guide/camera" },
  { src: "/screenshots/readme-wifi.webp", title: "Wi-Fi", text: "Join a network, or set Perch up from a phone.", link: "/guide/wifi" },
];
</script>

<template>
  <main class="landing">
    <section class="hero">
      <HeroSky />
      <div class="hero-text">
        <img class="hero-icon" :src="withBase('/icon.webp')" alt="" width="88" height="88" />
        <p class="eyebrow">A DIY bird-feeder camera for Raspberry Pi</p>
        <h1>Perch</h1>
        <p class="tagline">See who's been at the feeder.</p>
        <p class="intro">
          Perch is a solar-powered bird feeder with a camera inside. Whenever a bird lands, it records a short clip, keeps it
          on the feeder and backs it up to your own cloud storage. Every visit waits for you on a dashboard on your home Wi-Fi.
        </p>
        <div class="ctas">
          <a class="btn brand" :href="withBase('/guide/')">Read the docs</a>
          <a class="btn" :href="withBase('/build/instructions')">Building instructions</a>
          <a class="btn" :href="withBase('/build/shopping')">Shopping list</a>
        </div>
        <p class="hint">
          No Pi yet? <a :href="withBase('/guide/try-it')">Try it on your computer</a> in a few minutes.
        </p>
      </div>
      <div class="hero-shot">
        <img class="light-only" :src="shot('/screenshots/readme-clips-light.webp')" width="2560" height="1600" alt="The Perch dashboard: today's bird visits as a grid of clips" />
        <img class="dark-only" :src="shot('/screenshots/readme-clips-dark.webp')" width="2560" height="1600" alt="The Perch dashboard in its dark theme: today's bird visits as a grid of clips" />
      </div>
    </section>

    <section class="band" aria-labelledby="what">
      <div class="wrap">
        <h2 id="what">What Perch is</h2>
        <p class="lede">
          A cedar feeder house on a pole, with a Raspberry Pi and a camera sealed inside, and a little website that only your home network
          can see. You build it, so you own all of it: the hardware, the clips and the code.
        </p>
        <div class="cards three">
          <article v-for="c in what" :key="c.title" class="card">
            <svg class="icon" aria-hidden="true"><use :href="icon(c.icon)" /></svg>
            <h3>{{ c.title }}</h3>
            <p>{{ c.text }}</p>
          </article>
        </div>
      </div>
    </section>

    <section class="band alt" aria-labelledby="how">
      <div class="wrap">
        <h2 id="how">How it works</h2>
        <ol class="steps">
          <li v-for="(s, i) in steps" :key="s.title" class="step">
            <span class="step-badge"><svg class="icon" aria-hidden="true"><use :href="icon(s.icon)" /></svg></span>
            <h3><span class="step-n">{{ i + 1 }}.</span> {{ s.title }}</h3>
            <p>{{ s.text }}</p>
          </li>
        </ol>
        <p class="more">
          Under the hood: three small services on the Pi, for the camera, the uploads and the dashboard, that share one folder.
          <a :href="withBase('/guide/#how-it-works')">How the pieces fit</a>
        </p>
      </div>
    </section>

    <section class="band" aria-labelledby="inside">
      <div class="wrap split">
        <div>
          <h2 id="inside">Inside the feeder</h2>
          <ul class="parts">
            <li><strong>A Raspberry Pi Zero 2 W and a Camera Module 3 Wide</strong>, in a sealed bay, looking out through the seed window at the perch 12 cm away.</li>
            <li><strong>Two 20 W solar panels</strong> on the roof slopes, a Victron solar charger and a 12 V 12 Ah LiFePO4 battery.</li>
            <li><strong>A Witty Pi 4</strong> that powers the Pi from the battery and keeps the time.</li>
            <li><strong>A clear-lidded service box</strong> on the back: BATT, POWER and SETUP buttons, PWR and ACT lights, and a USB-C charging port.</li>
          </ul>
          <a class="text-link" :href="withBase('/build/')">What it takes to build one</a>
        </div>
        <a class="cover" :href="withBase('/build/instructions')">
          <img :src="shot('/screenshots/instructions-cover.webp')" width="1800" height="994" loading="lazy" alt="The cover of Perch's picture instructions: a drawing of the gabled feeder house with solar panels on its roof" />
        </a>
      </div>
    </section>

    <section class="band alt" aria-labelledby="dashboard">
      <div class="wrap">
        <h2 id="dashboard">The dashboard</h2>
        <p class="lede">Made for a phone in one hand. It follows your light or dark setting, and works the same on a laptop.</p>
        <div class="screens">
          <a v-for="s in screens" :key="s.src" class="screen" :href="withBase(s.link)">
            <img :src="shot(s.src)" width="2560" height="1600" loading="lazy" :alt="`The ${s.title} page`" />
            <span class="screen-title">{{ s.title }}</span>
            <span class="screen-text">{{ s.text }}</span>
          </a>
        </div>
        <p class="more"><a :href="withBase('/guide/tour')">Take the tour</a></p>
      </div>
    </section>

    <section class="band" aria-labelledby="build">
      <div class="wrap">
        <h2 id="build">Build your own</h2>
        <p class="lede">Everything is written down: what to buy, how to put it together, and how to get the software on it.</p>
        <div class="cards three">
          <article class="card cta">
            <svg class="icon" aria-hidden="true"><use :href="icon('list')" /></svg>
            <h3>Shopping list</h3>
            <p>Two lists: electronics (about $370) and the hardware store (about $330). About $700 in all, plus tools if you need them.</p>
            <a class="btn brand" :href="withBase('/build/shopping')">See the shopping list</a>
          </article>
          <article class="card cta">
            <svg class="icon" aria-hidden="true"><use :href="icon('leaf')" /></svg>
            <h3>Picture instructions</h3>
            <p>Step-by-step drawings for cutting, drilling, building the house and fitting the electronics. Print them for the workshop.</p>
            <a class="btn brand" :href="withBase('/build/instructions')">Building instructions</a>
            <a class="btn" :href="withBase('/assembly/perch-assembly.pdf')" target="_self" download>
              <svg class="icon" aria-hidden="true"><use :href="icon('download')" /></svg>Printable PDF
            </a>
          </article>
          <article class="card cta">
            <svg class="icon" aria-hidden="true"><use :href="icon('system')" /></svg>
            <h3>Wiring and software</h3>
            <p>Bench-test the Pi and the solar power before anything goes in a box, then install Perch with one command.</p>
            <a class="btn brand" :href="withBase('/build/assembly')">Wiring and bench tests</a>
            <a class="btn" :href="withBase('/guide/install')">Install the software</a>
          </article>
        </div>
      </div>
    </section>

    <section class="band alt" aria-labelledby="status">
      <div class="wrap narrow">
        <h2 id="status">Where it's at</h2>
        <p>
          Perch is a work in progress. The software is built and tested from end to end in a simulator on a computer: the camera's
          motion detection and clips, the uploads, the dashboard and Wi-Fi setup. The Raspberry Pi parts are written and tested
          against stand-ins, but haven't run on a real Pi yet, and nobody has built the feeder. Species ID and the power manager come next.
        </p>
        <div class="ctas left">
          <a class="btn brand" href="https://github.com/pat-eason/perch">The code on GitHub</a>
        </div>
      </div>
    </section>
  </main>
</template>

<style scoped>
.landing {
  --wrap: 1152px;
  overflow-x: clip;
}
.icon {
  width: 24px;
  height: 24px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
  flex: none;
}
.icon :deep(.fill) {
  fill: currentColor;
  stroke: none;
}

/* ---------------------------------------------------------------- hero */

.hero {
  position: relative;
  isolation: isolate;
  padding: clamp(48px, 9vw, 96px) 24px 0;
  text-align: center;
}
.hero-text {
  position: relative;
  z-index: 1;
  max-width: 720px;
  margin: 0 auto;
  animation: rise 0.3s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
.hero-icon {
  display: block;
  margin: 0 auto 20px;
  border-radius: 24%;
  box-shadow: var(--perch-shadow);
}
.eyebrow {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--vp-c-brand-1);
}
h1 {
  margin: 6px 0 0;
  font-family: var(--perch-font-display);
  font-weight: 400;
  font-size: clamp(56px, 12vw, 104px);
  line-height: 1.05;
  letter-spacing: 0;
  background: linear-gradient(120deg, var(--vp-c-brand-1) 10%, var(--perch-blue) 90%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.tagline {
  margin: 10px 0 0;
  font-family: var(--perch-font-display);
  font-size: clamp(20px, 3.4vw, 28px);
  line-height: 1.3;
  color: var(--vp-c-text-1);
}
.intro {
  margin: 20px auto 0;
  max-width: 620px;
  font-size: 18px;
  line-height: 1.65;
  color: var(--vp-c-text-2);
}
.ctas {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
  margin-top: 28px;
}
.ctas.left {
  justify-content: flex-start;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 44px;
  padding: 0 22px;
  border-radius: 22px;
  border: 1px solid var(--vp-c-border);
  background: var(--perch-glass);
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
  color: var(--vp-c-text-1);
  font-size: 16px;
  font-weight: 600;
  text-decoration: none;
  transition: border-color 0.2s, background-color 0.2s, transform 0.15s;
}
.btn:hover {
  border-color: var(--vp-c-brand-1);
}
.btn:active {
  transform: scale(0.98);
}
.btn.brand {
  border-color: var(--vp-button-brand-bg);
  background: var(--vp-button-brand-bg);
  color: var(--vp-button-brand-text);
}
.btn.brand:hover {
  background: var(--vp-button-brand-hover-bg);
}
.btn .icon {
  width: 18px;
  height: 18px;
}
.hint {
  margin: 18px 0 0;
  font-size: 15px;
  color: var(--vp-c-text-2);
}
a:not(.btn):not(.screen):not(.cover) {
  color: var(--vp-c-brand-1);
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.hero-shot {
  position: relative;
  z-index: 1;
  max-width: 1040px;
  margin: clamp(40px, 7vw, 64px) auto 0;
  padding: 10px 10px 0;
  border: 1px solid var(--vp-c-divider);
  border-bottom: 0;
  border-radius: 22px 22px 0 0;
  background: var(--perch-glass);
  -webkit-backdrop-filter: saturate(1.4) blur(14px);
  backdrop-filter: saturate(1.4) blur(14px);
  box-shadow: var(--perch-shadow);
  animation: rise 0.3s 0.08s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
.hero-shot img {
  display: block;
  width: 100%;
  height: auto;
  border-radius: 12px 12px 0 0;
}
.dark .light-only,
html:not(.dark) .dark-only {
  display: none;
}

@keyframes rise {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
}

/* ---------------------------------------------------------------- sections */

.band {
  position: relative;
  z-index: 1;
  padding: clamp(56px, 9vw, 96px) 24px;
  background: var(--vp-c-bg);
}
.band.alt {
  background: var(--vp-c-bg-alt);
}
.wrap {
  max-width: var(--wrap);
  margin: 0 auto;
}
.wrap.narrow {
  max-width: 760px;
}
h2 {
  margin: 0;
  font-family: var(--perch-font-display);
  font-weight: 400;
  font-size: clamp(28px, 4.4vw, 38px);
  line-height: 1.2;
  letter-spacing: 0;
  color: var(--vp-c-text-1);
}
h3 {
  margin: 0;
  font-size: 19px;
  font-weight: 700;
  line-height: 1.35;
  color: var(--vp-c-text-1);
}
p {
  margin: 0;
  line-height: 1.65;
  color: var(--vp-c-text-2);
}
.band p:not(.lede):not(.more) {
  font-size: 16px;
}
.lede {
  max-width: 720px;
  margin-top: 14px;
  font-size: 18px;
}
.wrap.narrow p {
  margin-top: 14px;
  font-size: 17px;
}
.more {
  margin-top: 28px;
  font-size: 16px;
}

.cards {
  display: grid;
  gap: 20px;
  margin-top: 36px;
}
.cards.three {
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
}
.card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 26px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 20px;
  background: var(--perch-surface);
  box-shadow: var(--perch-shadow);
}
.card > .icon {
  width: 44px;
  height: 44px;
  padding: 10px;
  margin-bottom: 4px;
  border-radius: 14px;
  color: var(--vp-c-brand-1);
  background: var(--vp-c-brand-soft);
}
.card.cta p {
  flex: 1;
}
.card.cta .btn {
  align-self: stretch;
}
.card.cta .btn:not(.brand) {
  background: transparent;
}

.steps {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
  gap: 28px;
  margin: 40px 0 0;
  padding: 0;
  list-style: none;
}
.step {
  position: relative;
}
.step-badge {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  margin-bottom: 16px;
  border-radius: 16px;
  color: #fff;
  background: linear-gradient(135deg, #13704d, #1b5fb5);
  box-shadow: var(--perch-shadow);
}
.dark .step-badge {
  color: #05271b;
  background: linear-gradient(135deg, #4cc794, #7db6f5);
}
.step h3 {
  margin-bottom: 8px;
}
.step-n {
  color: var(--vp-c-brand-1);
}

.split {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 0.9fr);
  gap: clamp(32px, 6vw, 72px);
  align-items: center;
}
.parts {
  margin: 24px 0 24px;
  padding: 0;
  list-style: none;
}
.parts li {
  position: relative;
  padding-left: 28px;
  font-size: 16px;
  line-height: 1.6;
  color: var(--vp-c-text-2);
}
.parts li + li {
  margin-top: 12px;
}
.parts li::before {
  content: "";
  position: absolute;
  left: 4px;
  top: 0.55em;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--vp-c-brand-1), var(--perch-blue));
}
.parts strong {
  color: var(--vp-c-text-1);
}
.cover {
  display: block;
  justify-self: center;
  width: 100%;
  max-width: 560px;
  border-radius: 16px;
  overflow: hidden;
  border: 1px solid var(--vp-c-divider);
  box-shadow: var(--perch-shadow);
  transition: transform 0.2s cubic-bezier(0.2, 0.8, 0.2, 1);
}
.cover:hover {
  transform: translateY(-3px);
}
.cover img {
  display: block;
  width: 100%;
  height: auto;
}

.screens {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 20px;
  margin-top: 36px;
}
.screen {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 10px 16px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 18px;
  background: var(--perch-surface);
  box-shadow: var(--perch-shadow);
  color: inherit;
  text-decoration: none;
  transition: transform 0.2s cubic-bezier(0.2, 0.8, 0.2, 1), border-color 0.2s;
}
.screen:hover {
  transform: translateY(-3px);
  border-color: var(--vp-c-brand-1);
}
.screen img {
  display: block;
  width: 100%;
  height: auto;
  margin-bottom: 10px;
  border-radius: 10px;
  border: 1px solid var(--vp-c-divider);
}
.screen-title {
  padding: 0 6px;
  font-weight: 700;
  color: var(--vp-c-text-1);
}
.screen-text {
  padding: 0 6px;
  font-size: 15px;
  color: var(--vp-c-text-2);
}

@media (max-width: 760px) {
  .split {
    grid-template-columns: 1fr;
  }
  .hero-shot {
    padding: 6px 6px 0;
    border-radius: 14px 14px 0 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .hero-text,
  .hero-shot {
    animation: none;
  }
  .screen,
  .cover,
  .btn {
    transition: none;
  }
}
</style>
