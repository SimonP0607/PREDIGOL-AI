/// <reference types="bun" />
/**
 * A country is stored as the provider spells it («Spain», «Saudi-Arabia»): a reader sees it in their language, wherever it is
 * written (UX-468). The rule reads the reader's code: a place that paints the stored name goes through `countryLabel` or
 * `countryName` first.
 */
import { expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const SRC = join(import.meta.dir, "../..");

/** Its `country` is already the reader's word: `competitionOptions` (matches/model.ts) named it. */
const NAMED = new Set(["product/matches/Filters.tsx"]);

/** `${c.country}`, `· {c.country}`, `sub: x.country`, `const name = group.country ?? …` */
const PAINTED =
  /\$\{[\w.?]*\.country\}|[>·]\s*\{[\w.?]*\.country\}|\b(?:sub|sublabel|label|name)\s*[:=]\s*[\w.?]*\.country\b/g;

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

test("no page of the reader paints a country as it is stored", () => {
  const found = ["product", "components"]
    .flatMap((d) => files(join(SRC, d)))
    .map((path) => [relative(SRC, path).replace(/\\/g, "/"), readFileSync(path, "utf8")] as const)
    .filter(([path]) => !NAMED.has(path))
    .flatMap(([path, code]) => [...code.matchAll(PAINTED)].map((m) => `${path}: ${m[0]}`));
  expect(found).toEqual([]);
});
