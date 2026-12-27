/**
 * The performance budget on a phone (closing plan 5.2), in the browser: the LCP and the CLS of Inicio, a match and Picks,
 * on a Pixel 7 with the reader's session. Runs when asked (E2E_PERF=1, project "perf"), best against `vite preview` or
 * the staging site rather than `vite dev`, whose unminified bundle is slower than anything a reader gets. The budget is
 * the «good» line of the web vitals: CLS under 0.1 and LCP under 2.5 s; E2E_LCP_MS raises the LCP line for a slow
 * machine (the number stays in the report either way, as an annotation).
 * Since the 2026 redesign's wave 0 a second test writes down, without judging them, the LCP and the CLS of every
 * reader's destination and the slowest interaction of opening and closing «Más» on each (what the INP is made of):
 * vitals.json in the test's output folder, the baseline a wave's result is compared with.
 * A third one (UX-488) makes each answer of the API come at a time of its own, as on a phone with a poor signal, and asks that no page
 * moves while it is filled in: with every answer at once, what comes late and pushes the rest is never seen. The last one (UX-489)
 * fills Partidos with a Saturday's matches and counts what a touch makes the page do: with the dozen of a test day everything is quick,
 * and a time says as much of what else this machine is doing as of the page, so it is written down and judged only when asked
 * (E2E_INP_MS, 200 for the «good» line of the web vitals).
 */
import { expect, test, type Page } from "@playwright/test";
import { writeFileSync } from "node:fs";
import { statePath } from "./accounts";
import { READER_PAGES } from "./inventory";
import { settle } from "./support";

const LCP_MS = Number(process.env["E2E_LCP_MS"] ?? 2500);
const CLS_MAX = 0.1;
const INP_MS = Number(process.env["E2E_INP_MS"] ?? Infinity);

test.use({ storageState: statePath("phone") });

interface Vitals {
  lcp: number;
  cls: number;
  /** The longest interaction seen so far, in ms (0: none): the INP of a visit is its slowest but a few. */
  inp: number;
}

type Vwin = { __vitals: Vitals };

async function observe(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const v = { lcp: 0, cls: 0, inp: 0 };
    (window as unknown as Vwin).__vitals = v;
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) v.lcp = e.startTime;
    }).observe({ type: "largest-contentful-paint", buffered: true });
    new PerformanceObserver((list) => {
      for (const e of list.getEntries() as unknown as Array<{
        value: number;
        hadRecentInput: boolean;
      }>) {
        if (!e.hadRecentInput) v.cls += e.value;
      }
    }).observe({ type: "layout-shift", buffered: true });
    try {
      new PerformanceObserver((list) => {
        for (const e of list.getEntries() as unknown as Array<{
          duration: number;
          interactionId?: number;
        }>) {
          if (e.interactionId && e.duration > v.inp) v.inp = e.duration;
        }
      }).observe({
        type: "event",
        buffered: true,
        durationThreshold: 16,
      } as PerformanceObserverInit);
    } catch {
      // a browser without the Event Timing API: the interaction stays at 0
    }
  });
}

async function vitals(page: Page): Promise<Vitals> {
  return page.evaluate(() => ({ ...(window as unknown as Vwin).__vitals }));
}

async function firstMatchPath(page: Page): Promise<string> {
  await page.goto("/matches");
  await settle(page);
  const href = await page.locator('a[href^="/matches/"]').first().getAttribute("href");
  if (!href) throw new Error("no match to measure on /matches");
  return href.split(/[?#]/)[0] ?? href;
}

test("Inicio, a match and Picks stay inside the web vitals' «good» line on a phone", async ({
  page,
}, info) => {
  test.setTimeout(120_000);
  await observe(page);
  const match = await firstMatchPath(page);
  for (const path of ["/home", match, "/picks"]) {
    await page.goto(path);
    await settle(page);
    // the LCP is final once the reader acts or the page is hidden; a short wait lets the last paint land
    await page.waitForTimeout(500);
    const v = await vitals(page);
    info.annotations.push({
      type: "vitals",
      description: `${path}: LCP ${Math.round(v.lcp)} ms, CLS ${v.cls.toFixed(3)}`,
    });
    expect(v.cls, `${path}: CLS`).toBeLessThan(CLS_MAX);
    expect(v.lcp, `${path}: LCP`).toBeLessThan(LCP_MS);
  }
});

/** Each answer late by a time of its own, the same in every run: the page is filled in piece by piece. */
async function staggered(page: Page): Promise<void> {
  await page.route("**/api/v1/**", async (route) => {
    let n = 0;
    for (const c of new URL(route.request().url()).pathname) n = (n * 31 + c.charCodeAt(0)) >>> 0;
    await new Promise((done) => setTimeout(done, 60 + (n % 6) * 80));
    await route.continue().catch(() => undefined);
  });
}

test("no page moves while its answers come, each at its own time", async ({ page }, info) => {
  test.setTimeout(300_000);
  await observe(page);
  const match = await firstMatchPath(page);
  await staggered(page);
  const moved: string[] = [];
  for (const path of [...READER_PAGES, match]) {
    await page.goto(path);
    await settle(page);
    await page.waitForTimeout(500);
    const { cls } = await vitals(page);
    info.annotations.push({ type: "vitals", description: `${path}: CLS ${cls.toFixed(3)}` });
    if (cls >= CLS_MAX) moved.push(`${path}: ${cls.toFixed(3)}`);
  }
  expect(moved).toEqual([]);
});

/** A Saturday: the day's matches repeated up to `total`, in forty times as many competitions. */
async function fullDay(page: Page, total: number): Promise<void> {
  await page.route(/\/api\/v1\/matches\?/, async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { data?: unknown };
    const rows = (Array.isArray(body.data) ? body.data : []) as Array<{
      id: number;
      competition: { id: number };
    }>;
    if (rows.length === 0) return route.fulfill({ response });
    const data = Array.from({ length: total }, (_, i) => {
      const row = rows[i % rows.length]!;
      const copy = Math.floor(i / rows.length);
      const competition = { ...row.competition, id: row.competition.id + (copy % 40) * 100 };
      return { ...row, id: row.id + copy * 1000, competition };
    });
    await route.fulfill({ response, json: { ...body, data } });
  });
}

/** Counts the formatters of dates, numbers and plurals the page builds: each costs as much as drawing a row. */
async function countFormatters(page: Page): Promise<() => Promise<number>> {
  await page.addInitScript(() => {
    const made = { count: 0 };
    (window as unknown as { __made: typeof made }).__made = made;
    const intl = Intl as unknown as Record<string, new (...args: unknown[]) => object>;
    for (const name of ["PluralRules", "RelativeTimeFormat", "DateTimeFormat", "NumberFormat"])
      intl[name] = new Proxy(intl[name]!, {
        construct(target, args, self) {
          made.count += 1;
          return Reflect.construct(target, args, self) as object;
        },
      });
  });
  return () =>
    page.evaluate(() => {
      const made = (window as unknown as { __made: { count: number } }).__made;
      const { count } = made;
      made.count = 0;
      return count;
    });
}

test("a full day of matches: a touch builds nothing it already had, and only what is near the screen is drawn", async ({
  page,
}, info) => {
  test.setTimeout(120_000);
  await observe(page);
  const formatters = await countFormatters(page);
  await fullDay(page, 340);
  await page.goto("/matches");
  await settle(page);
  // one for each kind and language, however many rows: it was 1,200
  expect(await formatters(), "formatters built to open the list").toBeLessThan(60);
  const phone = await page.context().newCDPSession(page);
  await phone.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  const chips = page.getByTestId("status-chips").getByRole("button");
  const touches: Array<[string, () => Promise<void>]> = [
    ["another state", () => chips.nth(2).tap()],
    ["every match again", () => chips.nth(0).tap()],
    ["fold a competition", () => page.locator("[data-competition] button").first().tap()],
    ["open Filtros", () => page.getByTestId("matches-filters-open").tap()],
    ["close it", () => page.keyboard.press("Escape")],
  ];
  const wrong: string[] = [];
  for (const [name, touch] of touches) {
    await page.evaluate(() => {
      (window as unknown as Vwin).__vitals.inp = 0;
    });
    await touch();
    await page.waitForTimeout(1200);
    const { inp } = await vitals(page);
    const built = await formatters();
    info.annotations.push({ type: "vitals", description: `${name}: ${Math.round(inp)} ms` });
    if (built > 20) wrong.push(`${name} builds ${built} formatters`);
    if (inp > INP_MS) wrong.push(`${name} takes ${Math.round(inp)} ms`);
  }
  expect(wrong).toEqual([]);
  // one state of the day: every competition open (the whole day opens only the big ones and the reader's own, UX-508)
  await chips.nth(1).tap();
  await page.waitForTimeout(1200);
  const drawn = await page.evaluate(() => {
    const rows = Array.from(document.querySelectorAll("[data-competition]"), (section) =>
      section.querySelector('a[href^="/matches/"]'),
    ).filter((row) => row !== null);
    return {
      all: rows.length,
      now: rows.filter((row) => row.checkVisibility({ contentVisibilityAuto: true })).length,
    };
  });
  expect(drawn.all, "a Saturday's competitions").toBeGreaterThan(40);
  expect(drawn.now, `drawn, of ${drawn.all}`).toBeLessThan(drawn.all / 4);
});

test("the vitals of every destination, written down", async ({ page }, info) => {
  test.setTimeout(300_000);
  await observe(page);
  const match = await firstMatchPath(page);
  const rows: Array<{ path: string; lcp: number; cls: number; inp: number }> = [];
  for (const path of [...READER_PAGES, match]) {
    await page.goto(path);
    await settle(page);
    await page.waitForTimeout(500);
    // one interaction every page has on a phone: «Más» opens its sheet and Escape closes it
    const more = page.getByTestId("tab-more");
    if (await more.isVisible()) {
      await more.click();
      await page.getByTestId("more-sheet").waitFor();
      await page.keyboard.press("Escape");
      await page.getByTestId("more-sheet").waitFor({ state: "hidden" });
      await page.waitForTimeout(300);
    }
    const v = await vitals(page);
    const row = {
      path: path === match ? "/matches/:id" : path,
      lcp: Math.round(v.lcp),
      cls: Number(v.cls.toFixed(3)),
      inp: Math.round(v.inp),
    };
    rows.push(row);
    info.annotations.push({
      type: "vitals",
      description: `${row.path}: LCP ${row.lcp} ms, CLS ${row.cls}, interaction ${row.inp} ms`,
    });
  }
  writeFileSync(info.outputPath("vitals.json"), JSON.stringify(rows, null, 2));
});
