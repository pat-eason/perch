<script setup lang="ts">
import { useData, withBase } from "vitepress";
import DefaultTheme from "vitepress/theme-without-fonts";

// VitePress shows its footer only on pages without a sidebar; the guide's pages get the same line
// under their "next page" links.
const { theme } = useData();
</script>

<template>
  <DefaultTheme.Layout>
    <template #doc-after>
      <section class="credit" aria-label="Credits" v-html="theme.footer?.message" />
    </template>
    <template #not-found>
      <main class="lost">
        <img :src="withBase('/icon.webp')" alt="" width="88" height="88" />
        <p class="code">404</p>
        <h1>This page has flown off</h1>
        <p>It may have moved, or the link may be wrong.</p>
        <a class="home" :href="withBase('/')">Back to the start</a>
      </main>
    </template>
  </DefaultTheme.Layout>
</template>

<style scoped>
.credit {
  margin-top: 40px;
  padding-top: 20px;
  border-top: 1px solid var(--vp-c-divider);
  font-size: 14px;
  color: var(--vp-c-text-2);
  text-align: center;
}
.credit :deep(a) {
  color: var(--vp-c-brand-1);
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 3px;
}
.lost {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 96px 24px;
  text-align: center;
}
.lost img {
  border-radius: 24%;
  margin-bottom: 8px;
}
.lost .code {
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--vp-c-brand-1);
}
.lost h1 {
  font-family: var(--perch-font-display);
  font-weight: 400;
  font-size: 30px;
  line-height: 1.25;
}
.lost p {
  color: var(--vp-c-text-2);
}
.lost .home {
  margin-top: 16px;
  padding: 10px 22px;
  border-radius: 22px;
  background: var(--vp-button-brand-bg);
  color: var(--vp-button-brand-text);
  font-weight: 600;
  text-decoration: none;
}
</style>
