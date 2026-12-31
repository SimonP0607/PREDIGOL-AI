/// <reference types="bun" />
/**
 * The first visit's pieces (UX-366): which one a module goes to, and that the piece every screen imports (`app`) depends on nothing a
 * deploy changes by itself. If it named the words or the entry, its own name would change with any text or any screen, and with it the
 * name of every other file: a returning reader would download the app again.
 */
import { describe, expect, test } from "bun:test";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { startupGroups, startupPiece } from "./chunkGroups";

const SRC = join(import.meta.dir, "..", "..");

/** What a module imports at once, among the web's own (the words too), without the types. */
function brings(path: string): string[] {
  const names = readFileSync(path, "utf8").matchAll(
    /^(?:import|export)\s+(?!type\b)(?:[^"';]*?\sfrom\s+)?"([^"]+)"/gm,
  );
  return [...names].flatMap(([, name]) => {
    const base = name?.startsWith("@/")
      ? join(SRC, name.slice(2))
      : name?.startsWith(".")
        ? join(dirname(path), name)
        : null;
    if (!base) return [];
    const files = [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts")];
    return files.find((file) => /\.(tsx?|json)$/.test(file) && existsSync(file)) ?? [];
  });
}

test("the icons that several screens draw come in one file (UX-621)", () => {
  const icons = startupGroups.at(-1)!;
  expect(icons).toMatchObject({ name: "icons", minShareCount: 2 });
  expect(icons.test("/app/web/node_modules/lucide-react/dist/esm/icons/flag.js")).toBe(true);
  expect(icons.test("/app/web/src/components/ui/button.tsx")).toBe(false);
});

describe("the first visit's pieces", () => {
  test("each module goes to its own", () => {
    const at = (path: string) => startupPiece(`/app/web/${path}`);
    expect(at("node_modules/react/jsx-runtime.js")).toBe("react");
    expect(at("node_modules/react-dom/cjs/react-dom-client.production.js")).toBe("react");
    expect(at("node_modules/scheduler/index.js")).toBe("react");
    expect(at("node_modules/@tanstack/react-query/build/modern/index.js")).toBe("libs");
    expect(at("node_modules/@tanstack/react-router/dist/esm/link.js")).toBe("libs");
    expect(at("node_modules/react-remove-scroll/dist/es2015/index.js")).toBe("libs");
    expect(at("node_modules/lucide-react/dist/esm/icons/house.js")).toBe("app");
    expect(at("src/components/layout/UserShell.tsx")).toBe("app");
    expect(at("src/lib/i18n/index.tsx")).toBe("app");
    expect(at("src/locales/es/common.json")).toBe("words");
    expect(at("src/locales/es/match.json")).toBe("words-match");
    expect(at("src/locales/es/records.json")).toBe("words-picks");
    // the entry: the framework's own, which imports the app, and what changes with every deploy
    for (const path of [
      "node_modules/@tanstack/react-start/dist/plugin/default-entry/client.tsx",
      "node_modules/@tanstack/start-client-core/dist/esm/client/hydrateStart.js",
      "src/router.tsx",
      "src/routeTree.gen.ts",
      "src/routes/__root.tsx",
      "src/start.ts",
      "src/lib/i18n/spanish.ts",
    ])
      expect(at(path)).toBeNull();
    // the same on Windows
    expect(startupPiece("C:\\web\\node_modules\\react-dom\\index.js")).toBe("react");
    expect(startupPiece("C:\\web\\src\\locales\\es\\nav.json")).toBe("words");
  });

  test("the libraries are taken first, and only what the first visit brings is grouped, but for the icons", () => {
    const order = [...startupGroups].sort((a, b) => b.priority - a.priority).map((g) => g.name);
    expect(order).toEqual(["react", "libs", "words-match", "words-picks", "words", "app", "icons"]);
    expect(startupGroups.filter((g) => !("tags" in g)).map((g) => g.name)).toEqual(["icons"]);
  });

  test("what every screen shares names neither the words nor the entry", () => {
    const queue = ["router.tsx", "routes/__root.tsx"].map((name) => join(SRC, name));
    const seen = new Set(queue);
    const wrong: string[] = [];
    let shared = 0;
    for (let path = queue.shift(); path; path = queue.shift()) {
      if (path.endsWith(".json")) continue;
      const piece = startupPiece(path);
      if (piece === "app") shared += 1;
      for (const next of brings(path)) {
        if (piece === "app" && startupPiece(next) !== "app")
          wrong.push(`${relative(SRC, path)} → ${relative(SRC, next)}`);
        if (seen.has(next) || next.endsWith("routeTree.gen.ts")) continue;
        seen.add(next);
        queue.push(next);
      }
    }
    expect(wrong).toEqual([]);
    expect(shared).toBeGreaterThan(50);
  });

  test("nor does any of it ask for a text while it loads: the entry puts the words in place after it", () => {
    // in a process of its own, where no other test has loaded the modules or the words
    const script = `
      const { CATALOGS } = await import("@/lib/i18n/catalogs");
      const asked = [];
      const none = { get: (_, key) => (typeof key === "string" && asked.push(key), undefined) };
      CATALOGS.es = new Proxy({}, none);
      CATALOGS.en = new Proxy({}, none);
      const { Route } = await import("@/routes/__root");
      console.log(JSON.stringify({ asked, loaded: Boolean(Route) }));
    `;
    const run = Bun.spawnSync([process.execPath, "-e", script], { cwd: join(SRC, "..") });
    expect(JSON.parse(run.stdout.toString() || run.stderr.toString())).toEqual({
      asked: [],
      loaded: true,
    });
  });
});
