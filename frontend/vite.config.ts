import { readFile } from "node:fs/promises";

import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/** Retain only the SIL OFL font families from Discord Mana. */
const OPEN_FONTS = new Set(["Noto Sans", "Source Code Pro"]);

function openFontsOnly(): Plugin {
  return {
    name: "open-fonts-only",
    enforce: "pre",
    async load(id) {
      const path = id.replaceAll("\\", "/").split("?", 1)[0];
      if (path.endsWith("/@discord-mana/icons/dist/artwork/displayNameFonts.js")) {
        // This asset index imports font binaries directly, outside the CSS.
        return "export const DISPLAY_NAME_FONTS = {};";
      }
      if (!/\/@discord-mana\/(?:tokens\/dist\/fonts|messages\/dist\/style)\.css$/.test(path)) {
        return null;
      }
      const css = await readFile(path, "utf8");
      return css.replace(/@font-face\s*\{[^}]*\}/g, (rule) => {
        const family = /font-family:\s*['"]?([^;'"}]+)/.exec(rule)?.[1]?.trim();
        return family && OPEN_FONTS.has(family) ? rule : "";
      });
    },
  };
}

const basePath = (process.env.VITE_BASE_PATH ?? "").replace(/\/+$/, "");

export default defineConfig({
  plugins: [openFontsOnly(), react()],
  // Litestar serves the build from /static/app; index.html is served for every page.
  base: `${basePath}/static/app/`,
  build: {
    outDir: "../src/app/static/app",
    emptyOutDir: true,
    target: "es2024",
    sourcemap: true,
    assetsInlineLimit: 0,
  },
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/auth": "http://127.0.0.1:8000",
    },
  },
});
