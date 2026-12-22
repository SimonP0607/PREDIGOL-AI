/// <reference types="bun" />
/**
 * UX-346: a table for a screen reader is hidden by the box around it, never by itself. A `<table>` keeps the width of its content
 * whatever `sr-only` says (it takes neither the 1 px nor the clipping), so a long caption made the page wider than a phone:
 * «Estadísticas» of a club measured 430 px at 390 in production (22-dic-2026).
 */
import { expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const ROOT = join(import.meta.dir, "..");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.tsx$/.test(name) && !/\.test\.tsx$/.test(name) ? [path] : [];
  });
}

test("no table is hidden with sr-only on itself", () => {
  const offenders = sources(ROOT)
    .filter((p) => /<table[^>]*\bsr-only\b/.test(readFileSync(p, "utf8")))
    .map((p) => relative(ROOT, p));
  expect(offenders).toEqual([]);
});
