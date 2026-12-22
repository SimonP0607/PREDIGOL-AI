// UX-370: Archivo's normal width comes in one light file, and the two other widths a screen asks for in a small file each.
import { describe, expect, test } from "bun:test";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const SRC = join(import.meta.dir, "..");
const FONTS = join(SRC, "assets/fonts");
const PACKAGE = join(SRC, "../node_modules/@fontsource-variable/archivo");
const styles = readFileSync(join(SRC, "styles.css"), "utf8");
const cuts = readFileSync(join(FONTS, "archivo-cuts.css"), "utf8");

/** Every rule of a face: what it says of itself, its file and its characters. */
function faces(css: string) {
  const value = (rule: string, name: string) =>
    new RegExp(`${name}:\\s*([^;]+);`).exec(rule)?.[1]?.trim() ?? "";
  return [...css.matchAll(/@font-face\s*\{([^}]+)\}/g)].map(([, rule = ""]) => ({
    family: value(rule, "font-family").replace(/["']/g, ""),
    width: value(rule, "font-stretch"),
    weight: value(rule, "font-weight"),
    file: /url\(["']?\.\/([^"')]+)/.exec(rule)?.[1] ?? "",
    characters: value(rule, "unicode-range").replace(/\s+/g, ""),
  }));
}

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.(tsx?|css)$/.test(name) &&
      !/\.test\./.test(name) &&
      path !== join(FONTS, "archivo-cuts.css")
      ? [path]
      : [];
  });
}

describe("the widths of Archivo", () => {
  test("the file with every width is never downloaded", () => {
    expect(styles).toContain('@import "@fontsource-variable/archivo/wght.css";');
    expect(styles).toContain('@import "./assets/fonts/archivo-cuts.css";');
    expect(styles).not.toMatch(/archivo\/(wdth|standard|full|index)/);
  });

  test("each width a screen asks for has its cut, in the three scripts and with its files", () => {
    const asked = new Set(
      sources(SRC).flatMap((path) =>
        [...readFileSync(path, "utf8").matchAll(/font-stretch:\s*([\d.]+%)/g)].map((m) => m[1]!),
      ),
    );
    const own = faces(cuts);
    expect([...asked].sort()).toEqual([...new Set(own.map((f) => f.width))].sort());
    const scripts = new Map<string, number>();
    for (const face of own) {
      expect(face.family).toBe("Archivo Variable");
      expect(existsSync(join(FONTS, face.file))).toBe(true);
      const key = `${face.width} ${face.weight}`;
      scripts.set(key, (scripts.get(key) ?? 0) + 1);
    }
    expect([...scripts.entries()].sort()).toEqual([
      ["118% 800", 3],
      ["92% 500", 3],
      ["92% 700", 3],
    ]);
  });

  test("a cut covers the same characters as the package's file: none falls back to another typeface", () => {
    const all = faces(readFileSync(join(PACKAGE, "wght.css"), "utf8")).map((f) => f.characters);
    for (const width of ["92%", "118%"])
      for (const weight of width === "92%" ? ["500", "700"] : ["800"])
        expect(
          faces(cuts)
            .filter((f) => f.width === width && f.weight === weight)
            .map((f) => f.characters)
            .sort(),
        ).toEqual([...all].sort());
  });
});
