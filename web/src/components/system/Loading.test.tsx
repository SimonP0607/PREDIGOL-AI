import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { Loading, SlowNote } from "./Loading";
import { slowLine } from "./slow";

const SRC = join(import.meta.dir, "../..");

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.tsx$/.test(name) && !/\.test\./.test(name) ? [path] : [];
  });
}

describe("what a part of a page shows while it loads (UX-443)", () => {
  test("a busy state with its name, and nothing said yet", () => {
    const html = renderToStaticMarkup(
      <Loading className="space-y-3" data-testid="x" data-kind="loading">
        <i />
      </Loading>,
    );
    expect(html).toContain('role="status" aria-busy="true" aria-label="Cargando…"');
    expect(html).toContain('data-testid="x" data-kind="loading"');
    expect(html).not.toContain("slow-note");
  });

  test("its own name, when what loads has one", () => {
    expect(renderToStaticMarkup(<Loading label="Preparando la explicación">·</Loading>)).toContain(
      'aria-label="Preparando la explicación"',
    );
  });

  test("the words are the ones of the system's sheet, out of the flow", () => {
    const html = renderToStaticMarkup(<SlowNote />);
    expect(html).toContain("Está tardando más de lo normal");
    expect(html).toContain("absolute");
  });

  test("of all that wait, the first one speaks; when it leaves, the next", () => {
    const line = slowLine();
    const [a, b, c] = [Symbol("a"), Symbol("b"), Symbol("c")] as const;
    let told = 0;
    const stop = line.subscribe(() => told++);
    expect(line.speaks(a)).toBe(false);
    line.join(a);
    line.join(b);
    line.join(c);
    expect([a, b, c].map(line.speaks)).toEqual([true, false, false]);
    line.leave(b);
    line.leave(a);
    expect([a, b, c].map(line.speaks)).toEqual([false, false, true]);
    expect(told).toBe(5);
    // one that never got to wait that long leaves in silence
    line.leave(a);
    expect(told).toBe(5);
    stop();
    line.leave(c);
    expect(told).toBe(5);
  });

  test("a silhouette is never drawn by hand: it goes through this piece", () => {
    const byHand = ["product", "components", "live", "admin", "routes"].flatMap((d) =>
      sources(join(SRC, d))
        .filter((path) => /role="status"[^>]*aria-busy="true"/s.test(readFileSync(path, "utf8")))
        .map((path) => path.slice(SRC.length + 1)),
    );
    expect(byHand).toEqual([]);
  });
});
