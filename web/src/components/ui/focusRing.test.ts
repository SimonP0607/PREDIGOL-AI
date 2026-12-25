/// <reference types="bun" />
/**
 * The keyboard's focus is always seen (WCAG 2.2, 2.4.7; UX-497). A control that takes the browser's outline away draws another, and two
 * ways of writing it left nothing: `focus:outline-none` beside `focus-visible:outline-2` (Tailwind 4 keeps the style of the outline in
 * one variable: the first says «none» and the second draws with it), and a row that only changed its background by a shade.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const SRC = join(import.meta.dir, "../..");
const files = [...new Bun.Glob("**/*.tsx").scanSync({ cwd: SRC })].filter(
  (f) => !f.endsWith(".test.tsx"),
);
/** Every string of the code that holds a list of classes with something about the outline. */
const lists = files.flatMap((file) =>
  [...readFileSync(join(SRC, file), "utf8").matchAll(/"([^"\n]*\boutline-[^"\n]*)"/g)].map((m) => ({
    file,
    classes: (m[1] ?? "").split(/\s+/),
  })),
);

describe("the keyboard's focus", () => {
  test("no control draws an outline with the style it has just taken away", () => {
    expect(lists.length).toBeGreaterThan(40);
    const cancelled = lists.filter(
      ({ classes }) =>
        classes.some((c) => c === "focus:outline-none" || c === "outline-none") &&
        classes.some((c) => /^focus-visible:outline-\d/.test(c)),
    );
    expect(cancelled.map((c) => c.file)).toEqual([]);
  });

  test("one that takes the browser's outline away draws a ring, or its child does", () => {
    const unseen = lists.filter(
      ({ classes }) =>
        classes.includes("focus-visible:outline-none") &&
        !classes.some((c) => /^focus-visible:(after:|before:)?ring-/.test(c)) &&
        !classes.includes("group"), // the bar of the phone: the ring is on the icon's pill (Bars.tsx)
    );
    expect(unseen.map((c) => `${c.file}: ${c.classes.join(" ")}`)).toEqual([]);
  });
});
