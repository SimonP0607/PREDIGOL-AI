// @lovable.dev/vite-tanstack-config already includes the following — do NOT add them manually
// or the app will break with duplicate plugins:
//   - TanStack devtools (dev-only, first), tanstackStart, viteReact, tailwindcss, tsConfigPaths,
//     nitro (build-only using cloudflare as a default target), VITE_* env injection, @ path alias,
//     React/TanStack dedupe, error logger plugins, and sandbox detection (port/host/strictPort).
// You can pass additional config via defineConfig({ vite: { ... }, etc... }) if needed.
import { defineConfig } from "@lovable.dev/vite-tanstack-config";
import { startupGroups } from "./src/lib/perf/chunkGroups";

/**
 * The dev server also forwards the API, so the whole platform is ONE origin:
 * set VITE_API_BASE_URL to this server (http://localhost:5173) and the browser
 * never makes a cross-origin request. Embedded browsers that block requests to
 * a second local port, CORS and the API's own origin list stop mattering.
 * FBI_API_PROXY overrides where the API runs (default 127.0.0.1:8010).
 */
const API_TARGET = process.env["FBI_API_PROXY"] ?? "http://127.0.0.1:8010";

export default defineConfig({
  tanstackStart: {
    // Redirect TanStack Start's bundled server entry to src/server.ts (our SSR error wrapper).
    // nitro/vite builds from this
    server: { entry: "server" },
  },
  // The files leave the build already compressed, as small as they get: what every first visit waits for weighs a seventh less than
  // compressed on the way, and the server does not compress them again for each reader (UX-609). Nitro's own option; the types of this
  // package do not name it, and it is passed on as it is
  // (scripts/bundle-budget.ts fails when the build leaves one of the first files without its compressed copy).
  // The flags (UX-610) never change under the same name: another drawing goes in another folder, and a browser asks for each one once.
  nitro: {
    compressPublicAssets: { brotli: true, gzip: true },
    routeRules: {
      "/flags-1/**": { headers: { "cache-control": "public, max-age=31536000, immutable" } },
      // and neither do the public page's pictures (UX-624)
      "/landing-1/**": { headers: { "cache-control": "public, max-age=31536000, immutable" } },
      // what a chat shows under a link (UX-632): another picture goes in another folder
      "/share-1/**": { headers: { "cache-control": "public, max-age=31536000, immutable" } },
      // the crest and the name, in every page: without this each visit asked again whether they had changed (UX-620)
      "/brand/**": {
        headers: { "cache-control": "public, max-age=86400, stale-while-revalidate=2592000" },
      },
    },
  } as { preset?: string },
  vite: {
    environments: {
      // the browser's build: the first visit's JS in pieces that a deploy leaves as they were (UX-366)
      client: {
        build: { rolldownOptions: { output: { codeSplitting: { groups: startupGroups } } } },
      },
    },
    server: {
      // Playwright writes its traces (HTML snapshots among them) into e2e-results while a test runs: watched, each
      // new file made the dev server reload the page under test.
      watch: { ignored: ["**/e2e-results/**", "**/e2e-report/**"] },
      proxy: {
        "/api/v1": { target: API_TARGET, changeOrigin: true },
        "/health": { target: API_TARGET, changeOrigin: true },
      },
    },
  },
});
