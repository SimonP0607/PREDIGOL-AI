/// <reference types="bun" />
/**
 * The words that travel with their screen (`addCatalog`, `textsOf`; UX-349) are not in the first visit's JS, so whoever asks for one
 * has to bring its text file: otherwise the page would print the key. This reads the sources and checks it, namespace by namespace.
 */
import { describe, expect, test } from "bun:test";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, normalize } from "node:path";

const SRC = join(import.meta.dir, "..", "..");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "locales" ? [] : sources(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

const first = new Set(
  [
    ...readFileSync(join(SRC, "lib/i18n/spanish.ts"), "utf8").matchAll(/locales\/es\/(\w+)\.json/g),
  ].map((m) => m[1] as string),
);
/** The console's words come with its frame, for all its pages at once: src/admin/consoleWords.test.ts checks that no reader asks for one. */
const CONSOLE = "admin";
const lazy = readdirSync(join(SRC, "locales/es"))
  .map((f) => f.replace(/\.json$/, ""))
  .filter((namespace) => !first.has(namespace) && namespace !== CONSOLE);

const text = new Map(sources(SRC).map((path) => [path, readFileSync(path, "utf8")]));

/** The file an import names, among the web's own. */
function resolve(from: string, spec: string): string | null {
  const base = spec.startsWith("@/")
    ? join(SRC, spec.slice(2))
    : spec.startsWith(".")
      ? normalize(join(dirname(from), spec))
      : null;
  if (!base) return null;
  return (
    [`${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")].find(
      existsSync,
    ) ?? null
  );
}

const adds = (path: string, namespace: string): boolean =>
  (text.get(path) ?? "").includes(`locales/es/${namespace}.json`);

const imports = (path: string): string[] =>
  [...(text.get(path) ?? "").matchAll(/from\s+"([^"]+)"/g)].flatMap(
    (m) => resolve(path, m[1] as string) ?? [],
  );

/** Models that only name a key: whoever shows it brings the words. */
const NAMES_ONLY = new Set(["live/topicsModel.ts"]);

describe("the words that travel with their screen", () => {
  test("there are some, and the first visit does not have them", () => {
    expect(lazy).toContain("ai");
    expect(lazy).toContain("matchsheets");
    expect(first.has("common")).toBe(true);
  });

  test("whoever uses one brings its text file", () => {
    const missing: string[] = [];
    for (const [path, source] of text) {
      const name = path.slice(SRC.length + 1);
      if (NAMES_ONLY.has(name) || name.startsWith("lib/api/")) continue;
      for (const namespace of lazy) {
        const asks = new RegExp(`["'\`]${namespace}\\.[a-zA-Z_$]`).test(
          source.replace(/\/\*[\s\S]*?\*\//g, ""),
        );
        if (!asks || adds(path, namespace)) continue;
        if (!imports(path).some((file) => adds(file, namespace)))
          missing.push(`${name}: ${namespace}`);
      }
    }
    expect(missing).toEqual([]);
  });

  test("the plain `t` is not asked for one", () => {
    const plain: string[] = [];
    for (const [path, source] of text) {
      const names = [...source.matchAll(/import\s*\{([^}]*)\}\s*from\s*"@\/lib\/i18n"/g)]
        .flatMap((m) => (m[1] as string).split(","))
        .map((part) => part.trim())
        .filter((part) => /^(t|translate|translateOr|hasKey)\b/.test(part))
        .map((part) => part.split(/\s+as\s+/).at(-1) as string);
      for (const fn of names)
        for (const namespace of lazy)
          if (
            !adds(path, namespace) &&
            new RegExp(`\\b${fn}\\(\\s*["'\`]${namespace}\\.`).test(source)
          )
            plain.push(`${path.slice(SRC.length + 1)}: ${fn}("${namespace}.…")`);
    }
    expect(plain).toEqual([]);
  });
});
