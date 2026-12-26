/// <reference types="bun" />
/**
 * `tap` and `tap-y` widen a control's touch area with an absolute ::after (styles.css). In a control without a position of its own
 * that area takes the size of whatever positioned box holds it: in «Explícame» the last question's covered the whole sheet, and on
 * a phone every question - even the title - opened the last one's answer (UX-520). A mouse never saw it: the area is for fingers.
 * This reads the sources: who has one of the two classes also has `relative`, `absolute`, `fixed` or `sticky`.
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const SRC = join(import.meta.dir, "..");
const PLACED = ["relative", "absolute", "fixed", "sticky"];
/** Their position comes in the classes they are joined to: the button's own and the chip's. */
const PLACED_ELSEWHERE = new Set(["components/ui/button.tsx", "product/odds/OddsStatusChip.tsx"]);

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "locales" ? [] : sources(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

/** The class lists of a source with a touch area and no position: a string of classes, never a sentence that says «tap». */
function loose(source: string): string[] {
  return [...source.matchAll(/"([^"\n]*)"|`([^`]*)`/g)]
    .map((m) => m[1] ?? m[2] ?? "")
    .filter((text) => {
      const classes = text.split(/\s+/).filter(Boolean);
      return (
        classes.some((c) => c === "tap" || c === "tap-y") &&
        classes.every((c) => !/[A-Z¿«»]|[.,;]$/.test(c)) &&
        !classes.some((c) => PLACED.includes(c))
      );
    });
}

describe("a touch area stays on its own control", () => {
  test("the check sees one that is loose, and leaves the placed ones and the prose", () => {
    expect(loose('<button className="tap-y flex min-h-11" />')).toEqual(["tap-y flex min-h-11"]);
    expect(loose('<button className="tap-y relative flex min-h-11" />')).toEqual([]);
    expect(loose('"a tap opens it."')).toEqual([]);
  });

  test("no control of the web has a loose one", () => {
    const found = sources(SRC)
      .filter((path) => !PLACED_ELSEWHERE.has(relative(SRC, path).replaceAll("\\", "/")))
      .flatMap((path) =>
        loose(readFileSync(path, "utf8")).map((c) => `${relative(SRC, path)}: ${c}`),
      );
    expect(found).toEqual([]);
  });
});
