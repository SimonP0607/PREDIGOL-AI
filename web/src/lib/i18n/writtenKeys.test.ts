/// <reference types="bun" />
/**
 * A text asked for by a key that no catalog has prints the key: «Comparar equipos» said «readchart.compareRadar.title» (UX-351).
 * This reads the sources and looks up every key written whole in a call, in both languages. And the other way round: a text no
 * code asks for travels to every reader for nothing - 248 of them weighed 7 KB of the bundle's budget (UX-483).
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const SRC = join(import.meta.dir, "..", "..");
const LANGUAGES = ["es", "en"] as const;

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "locales" ? [] : sources(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

const namespaces = readdirSync(join(SRC, "locales/es")).map((f) => f.replace(/\.json$/, ""));
const words = Object.fromEntries(
  LANGUAGES.map((language) => [
    language,
    Object.fromEntries(
      namespaces.map((ns) => [
        ns,
        JSON.parse(readFileSync(join(SRC, "locales", language, `${ns}.json`), "utf8")) as unknown,
      ]),
    ),
  ]),
) as Record<(typeof LANGUAGES)[number], unknown>;

/** Whether a catalog has a text under the key, or its singular and its plural. */
function has(root: unknown, key: string): boolean {
  let at = root;
  for (const name of key.split(".")) {
    if (typeof at !== "object" || at === null) return false;
    const names = at as Record<string, unknown>;
    at = names[name] ?? (names[`${name}_one`] && names[`${name}_other`]);
  }
  return typeof at === "string";
}

/** `t("ns.a.b")`, by any name the text function goes; not a permission (`can("admin.write")`). */
const CALL = new RegExp(
  `\\b(\\w+)\\(\\s*["'\`]((?:${namespaces.join("|")})(?:\\.\\w+)+)["'\`]`,
  "g",
);
const NOT_TEXTS = new Set(["can", "has", "hasKey", "translateOr"]);

describe("a key written whole in the code", () => {
  test("has its text in both languages", () => {
    let read = 0;
    const missing: string[] = [];
    for (const path of sources(SRC)) {
      const code = readFileSync(path, "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
      for (const [, fn, key] of code.matchAll(CALL)) {
        if (NOT_TEXTS.has(fn as string)) continue;
        read += 1;
        for (const language of LANGUAGES)
          if (!has(words[language], key as string))
            missing.push(`${path.slice(SRC.length + 1)}: ${fn}("${key}") · ${language}`);
      }
    }
    expect(read).toBeGreaterThan(5000);
    expect(missing).toEqual([]);
  });
});

/** The keys of a catalog, each to its last word. */
function leaves(node: unknown, prefix: string): string[] {
  if (typeof node !== "object" || node === null || Array.isArray(node)) return [prefix];
  return Object.entries(node).flatMap(([name, value]) => leaves(value, `${prefix}.${name}`));
}

describe("a text of the catalogs", () => {
  test("is asked for somewhere: by its key, by the group it is in or by a template", () => {
    const code = sources(SRC)
      .map((path) => readFileSync(path, "utf8"))
      .join("\n");
    const found = (re: RegExp) => new Set([...code.matchAll(re)].map((m) => m[1] as string));
    // «odds.board.fair», or «odds.board» handed to a function that adds the rest
    const written = found(/["'`]([A-Za-z][\w-]*(?:\.[\w-]+)*)["'`]/g);
    // `odds.board.${key}`, `${group}.title`, `${group}.title.${key}`
    const starts = [...found(/`([A-Za-z][\w.-]*)\.?\$\{/g)];
    const ends = [...found(/\}\.([\w.-]+)`/g)];
    const middles = [...found(/\}\.([\w.-]+)\.\$\{/g)];
    const nobody = namespaces.flatMap((ns) =>
      leaves((words.es as Record<string, unknown>)[ns], ns).filter((leaf) => {
        const key = leaf.replace(/_(one|other|zero|many)$/, "");
        const names = key.split(".");
        const groups = names.flatMap((_, i) => [
          ...(i > 0 ? [names.slice(0, i + 1).join(".")] : []),
          // a screen may add its own catalog's name: t(`truth.${path}`)
          ...(i > 1 ? [names.slice(1, i + 1).join(".")] : []),
        ]);
        return !(
          groups.some((g) => written.has(g)) ||
          starts.some((x) => x.length > ns.length && key.startsWith(x)) ||
          ends.some((x) => key.endsWith(`.${x}`)) ||
          middles.some((x) => key.includes(`.${x}.`))
        );
      }),
    );
    expect(nobody).toEqual([]);
  });
});
