/// <reference types="bun" />
/**
 * UX-364: a piece of a screen comes when it is shown, once. And the charts' library is in no page of the reader (UX-573): it was in that of
 * every match, club and player.
 */
import { describe, expect, test } from "bun:test";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { Suspense } from "react";
import { renderToReadableStream, renderToStaticMarkup } from "react-dom/server";
import { bringAhead, lazily, onDemand } from "./onDemand";

const SRC = join(import.meta.dir, "..");

describe("a piece that comes when it is shown", () => {
  const Hello = ({ name }: { name: string }) => <p>Hola, {name}</p>;

  test("the outline while it comes; at once when it is here", async () => {
    const Piece = onDemand(async () => Hello, <i>espera</i>);
    expect(renderToStaticMarkup(<Piece name="Ana" />)).toContain("<i>espera</i>");
    await Piece.bring();
    expect(renderToStaticMarkup(<Piece name="Ana" />)).toBe("<p>Hola, Ana</p>");
  });

  test("asked for once, however many times it is wanted; again only when it could not come", async () => {
    let asked = 0;
    const Piece = onDemand(async () => {
      asked += 1;
      if (asked === 1) throw new Error("no network");
      return Hello;
    }, null);
    bringAhead(Piece); // a hand on its tab: a failure says nothing
    await Promise.resolve();
    await new Promise((done) => setTimeout(done, 0));
    expect(asked).toBe(1);
    await Promise.all([Piece.bring(), Piece.bring()]);
    await Piece.bring();
    expect(asked).toBe(2);
    bringAhead(undefined);
  });

  test("lost on the way once, it comes the second time and nothing is said (UX-576)", async () => {
    let asked = 0;
    const Piece = lazily(async () => {
      asked += 1;
      if (asked === 1) throw new TypeError("Failed to fetch dynamically imported module: /a.js");
      return { default: Hello };
    });
    const page = await renderToReadableStream(
      <Suspense fallback={null}>
        <Piece name="Ana" />
      </Suspense>,
    );
    await page.allReady;
    expect(await new Response(page).text()).toContain("Ana");
    expect(asked).toBe(2);
  });

  test("no piece is asked for once and no more: React's own `lazy` is used only here", () => {
    const files = (dir: string): string[] =>
      readdirSync(dir).flatMap((f) => {
        const path = join(dir, f);
        return statSync(path).isDirectory() ? files(path) : /\.tsx?$/.test(f) ? [path] : [];
      });
    const bare = files(SRC)
      .filter((f) => !/\.test\.tsx?$/.test(f))
      .filter((f) => /\blazy\(/.test(readFileSync(f, "utf8")))
      .map((f) => relative(SRC, f));
    expect(bare).toEqual(["lib/onDemand.tsx"]);
  });
});

/** The files a module brings: its imports that are not types, and the ones it asks for later (`import()`). */
function bringsWith(path: string): string[] {
  const text = readFileSync(path, "utf8");
  const found = [
    ...text.matchAll(/^(?:import|export)\s+(?!type\b)(?:[^"';]*?\sfrom\s+)?"([^"]+)"/gm),
    ...text.matchAll(/\bimport\("([^"]+)"\)/g),
  ];
  return found.map((m) => m[1] as string);
}

function resolved(from: string, name: string): string | null {
  const base = name.startsWith("@/")
    ? join(SRC, name.slice(2))
    : name.startsWith(".")
      ? join(dirname(from), name)
      : null;
  if (!base) return null;
  return (
    [base, `${base}.ts`, `${base}.tsx`, join(base, "index.ts"), join(base, "index.tsx")].find(
      (p) => /\.tsx?$/.test(p) && existsSync(p),
    ) ?? null
  );
}

/** How a screen reaches a package through what it brings, or null. */
function reaches(start: string, pkg: string): string[] | null {
  const seen = new Map<string, string | null>([[start, null]]);
  const queue = [start];
  for (let path = queue.shift(); path; path = queue.shift()) {
    for (const name of bringsWith(path)) {
      if (name === pkg) {
        const way: string[] = [];
        for (let at: string | null = path; at; at = seen.get(at) ?? null)
          way.unshift(relative(SRC, at));
        return way;
      }
      const next = resolved(path, name);
      if (next && !seen.has(next)) {
        seen.set(next, path);
        queue.push(next);
      }
    }
  }
  return null;
}

describe("the charts are ours: no library of them (UX-573, UX-587)", () => {
  const ROUTES = readdirSync(join(SRC, "routes")).filter((f) => /\.tsx$/.test(f));
  const LIBRARY =
    /^(?:recharts|chart\.js|d3(?:-.+)?|echarts|victory|@nivo\/.+|@visx\/.+|apexcharts|plotly\.js.*)$/;

  test("the web does not depend on one: the last was 105 KB, its largest file", () => {
    const web = JSON.parse(readFileSync(join(SRC, "..", "package.json"), "utf8")) as Record<
      "dependencies" | "devDependencies",
      Record<string, string>
    >;
    const has = Object.keys({ ...web.dependencies, ...web.devDependencies });
    expect(has).toContain("react");
    expect(has.filter((name) => LIBRARY.test(name))).toEqual([]);
  });

  test("nor does a page bring it by another door; and the walk that looks for it does find what is there", () => {
    const pages = ROUTES.map((f) => join(SRC, "routes", f));
    expect(pages.length).toBeGreaterThan(80);
    expect(pages.filter((p) => reaches(p, "recharts"))).toEqual([]);
    const way = reaches(join(SRC, "routes", "admin.models.tsx"), "@/components/charts/Plot");
    expect(way?.[0]).toBe("routes/admin.models.tsx");
    expect(way?.at(-1)).toBe("components/analytics/Charts.tsx");
  });
});
