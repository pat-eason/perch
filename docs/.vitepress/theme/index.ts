import mediumZoom, { type Zoom } from "medium-zoom";
import type { Theme } from "vitepress";
import { useRoute } from "vitepress";
import DefaultTheme from "vitepress/theme-without-fonts";
import { nextTick, onMounted, watch } from "vue";
import Landing from "./components/Landing.vue";
import Layout from "./components/Layout.vue";
import "./style.css";

export default {
  extends: DefaultTheme,
  Layout,
  enhanceApp({ app }) {
    app.component("Landing", Landing);
  },
  setup() {
    // Click a screenshot to see it bigger (as in the Phyllo manual).
    const route = useRoute();
    let zoom: Zoom | undefined;
    const attach = () => {
      zoom?.detach();
      zoom = mediumZoom(".vp-doc img.shot", { background: "var(--vp-c-bg)", margin: 16 });
    };
    onMounted(attach);
    watch(() => route.path, () => nextTick(attach));
  },
} satisfies Theme;
