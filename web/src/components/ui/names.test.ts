/**
 * An element with no role cannot carry a name (ARIA 1.2: `aria-label` on a plain <div> or <span> is dropped, or read by one screen reader
 * and not by the next). It takes a role that says what it is (a drawing, a group, a state), or its words go in the text (UX-441).
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const SRC = join(import.meta.dir, "../..");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.tsx$/.test(name) && !/\.test\./.test(name) ? [path] : [];
  });
}

/** The tag that opens at `from`, up to its «>»: braces and quotes inside its attributes do not end it. */
export function openTag(source: string, from: number): string {
  let depth = 0;
  let quote = "";
  for (let i = from; i < source.length; i++) {
    const c = source[i]!;
    if (quote) {
      if (c === quote) quote = "";
    } else if (c === '"' || c === "`") quote = c;
    else if (c === "{") depth++;
    else if (c === "}") depth--;
    else if (c === ">" && depth === 0 && source[i - 1] !== "=") return source.slice(from, i + 1);
  }
  return source.slice(from);
}

const PLAIN = /<(?:div|span|p|b|strong|time|dt|dd)\b/g;

function unnamed(source: string): number[] {
  return [...source.matchAll(PLAIN)]
    .filter((m) => {
      const tag = openTag(source, m.index);
      return /\baria-label(?:ledby)?=/.test(tag) && !/\brole=/.test(tag);
    })
    .map((m) => source.slice(0, m.index).split("\n").length);
}

describe("the names of what is not a control", () => {
  test("no plain element carries a name of its own", () => {
    const found = ["product", "components", "live", "admin", "routes"].flatMap((d) =>
      sources(join(SRC, d)).flatMap((path) =>
        unnamed(readFileSync(path, "utf8")).map((line) => `${path.slice(SRC.length + 1)}:${line}`),
      ),
    );
    expect(found).toEqual([]);
  });

  test("the check sees one, and lets a role pass", () => {
    expect(unnamed('<div className="a" aria-label={t("x")}>')).toEqual([1]);
    expect(unnamed('<div>\n<span\n  aria-label={`#${n > 1 ? "a" : "b"}`}\n>')).toEqual([2]);
    expect(unnamed('<div role="img" aria-label="x"><span aria-hidden>·</span></div>')).toEqual([]);
    expect(unnamed('<section aria-label="x">')).toEqual([]);
  });
});
