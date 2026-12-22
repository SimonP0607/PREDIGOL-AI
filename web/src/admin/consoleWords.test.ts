/// <reference types="bun" />
/**
 * The console's words are not in a reader's first visit (UX-367): they come with the console's frame, and with what a match shows only to
 * the owner. A reader's screen that asked for one would print its key, so this walks the imports of every page outside /admin and says so.
 */
import { describe, expect, test } from "bun:test";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";

const SRC = join(import.meta.dir, "..");
/** A module that brings the words: what hangs from it may use them. */
const BRINGS = '"@/admin/words"';
/** A text of the console, not a permission (`can("admin.shadow_preview")`). */
const ASKS = /(?<!\b(?:can|has)\()["'`]admin\.[a-zA-Z_$]/;

const source = (path: string): string =>
  readFileSync(path, "utf8")
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/^\s*\/\/.*$/gm, "");

/** What a module imports, now or later (`import("…")`), but not the types. */
function imports(path: string, text: string): string[] {
  const names = text.matchAll(
    /(?:^(?:import|export)\s+(?!type\b)(?:[^"';]*?\sfrom\s+)?|\bimport\()"([^"]+)"/gm,
  );
  return [...names].flatMap(([, name]) => {
    const base = name?.startsWith("@/")
      ? join(SRC, name.slice(2))
      : name?.startsWith(".")
        ? join(dirname(path), name)
        : null;
    if (!base) return [];
    const files = [
      base,
      `${base}.ts`,
      `${base}.tsx`,
      join(base, "index.ts"),
      join(base, "index.tsx"),
    ];
    return files.find((file) => /\.tsx?$/.test(file) && existsSync(file)) ?? [];
  });
}

describe("the console's words", () => {
  test("no page of a reader asks for one", () => {
    const routes = readdirSync(join(SRC, "routes")).filter((name) =>
      /^(?!admin).*\.tsx$/.test(name),
    );
    expect(routes.length).toBeGreaterThan(30);
    const queue = [join(SRC, "router.tsx"), ...routes.map((name) => join(SRC, "routes", name))];
    const seen = new Set(queue);
    const asks: string[] = [];
    const brings: string[] = [];
    for (let path = queue.shift(); path; path = queue.shift()) {
      const text = source(path);
      if (text.includes(BRINGS)) {
        brings.push(relative(SRC, path));
        continue;
      }
      if (ASKS.test(text)) asks.push(relative(SRC, path));
      for (const next of imports(path, text)) {
        if (seen.has(next) || next.endsWith("routeTree.gen.ts")) continue;
        seen.add(next);
        queue.push(next);
      }
    }
    expect(asks).toEqual([]);
    expect(brings.sort()).toEqual([
      "components/layout/AdminShell.tsx",
      "product/match/AdvancedTab.tsx",
      "product/match/Postmortems.tsx",
    ]);
    // the walk saw the whole product, not a corner of it
    expect(seen.size).toBeGreaterThan(500);
  });
});
