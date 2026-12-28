/**
 * Layout guards (Plan Maestro de Correcciones, AP-Q03 and AP-Q04): the pages where the owner's audit found text drawn as a
 * column of letters («Profundizar», the parlay's total) and rows of chips a mouse cannot reach («Mitades»), measured at
 * the plan's nine widths.
 *
 * Every defect the audit found is LISTED below with the piece that fixes it. A listed defect that still happens is
 * tolerated; one that no longer happens must leave the list (the test fails until it does); one that is not listed
 * fails. So the guard is green today, red the day a layout breaks again, and each fix is forced to delete its line.
 *   AP_PROBE=1 prints what each page shows, to build or check the list.
 */
import { expect, test, type Page } from "@playwright/test";
import { firstMatchPath, MATCH_TABS } from "./inventory";
import { cascades, NINE_WIDTHS, overflowing, unreachableStrips, type Finding } from "./layoutguard";
import { settle } from "./support";

/**
 * Each defect the audit or the guard found, with the piece of the plan that fixes it and the widths where it happens
 * («kind|path|address»). A width's test must find exactly the defects listed for it.
 */
const KNOWN: Readonly<Record<string, { piece: string; widths: readonly number[] }>> = {};

const PROBE = process.env["AP_PROBE"] === "1";

function heightFor(width: number): number {
  return width < 600 ? 844 : width < 1024 ? 1180 : 900;
}

/** Identifies a defect without its numbers or its text, so the same one at two widths or on two days is one line. */
function key(path: string, f: Finding): string {
  const where = path.replace(/\/matches\/\d+/, "/matches/:id");
  return `${f.kind}|${where}|${f.at.replace(/\d+ px/g, "N px").replace(/\s*«[^»]*»/, "")}`;
}

/** Opens the folded blocks of the page («Profundizar»' rows, market groups): a defect inside one is a defect all the same. */
async function openFolds(page: Page): Promise<void> {
  for (let round = 0; round < 3; round++) {
    const closed = page.locator(
      'main [aria-expanded="false"]:not([role="tab"]):not([aria-haspopup])',
    );
    const n = Math.min(await closed.count(), 16);
    if (n === 0) return;
    for (let i = 0; i < n; i++) {
      await closed
        .nth(i)
        .click({ timeout: 1500, trial: false })
        .catch(() => undefined);
    }
    await page.waitForTimeout(400);
  }
}

async function survey(page: Page, path: string, width: number): Promise<string[]> {
  await page.setViewportSize({ width, height: heightFor(width) });
  await page.goto(path);
  await settle(page);
  await openFolds(page);
  const found = [...(await cascades(page)), ...(await overflowing(page))];
  if (width >= 1024) found.push(...(await unreachableStrips(page)));
  return found.map((f) => key(path, f));
}

async function pagesToSurvey(page: Page): Promise<string[]> {
  const match = await firstMatchPath(page);
  const pages = [
    "/home",
    "/matches",
    "/picks",
    "/parlays",
    "/odds",
    "/streaks",
    "/donde-verlo",
    "/que-le-sirve",
    "/reto",
    "/polla",
    "/my-picks",
    "/teams",
    "/news",
    "/help",
  ];
  if (match) for (const tab of MATCH_TABS) pages.push(`${match}#${tab}`);
  return pages;
}

for (const width of NINE_WIDTHS) {
  test(`no column of letters, no block past its box, no chip row out of reach: ${width} px`, async ({
    page,
  }) => {
    test.setTimeout(240_000);
    const found = new Set<string>();
    for (const path of await pagesToSurvey(page)) {
      for (const k of await survey(page, path.split("#")[0] ?? path, width)) found.add(k);
    }
    if (PROBE) console.log(`PROBE ${width} ` + JSON.stringify([...found].sort(), null, 1));
    const listed = Object.entries(KNOWN)
      .filter(([, v]) => v.widths.includes(width))
      .map(([k]) => k);
    expect(
      [...found].filter((k) => !listed.includes(k)),
      "a layout defect that is not on the list",
    ).toEqual([]);
    expect(
      listed.filter((k) => !found.has(k)),
      "listed defects that no longer happen at this width: remove them from the list",
    ).toEqual([]);
  });
}

/**
 * The detectors themselves, on markup that has the audit's defects: the QA data does not always draw «Profundizar»'s
 * three-column rows or a row of chips wider than its box, so the guard is proved on a page made for it.
 */
test("the guards catch the defects the audit found", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.setContent(`<main style="width:1000px">
    <div style="display:grid;grid-template-columns:1fr 1fr 9ch;width:340px">
      <p>Más de 2,5 goles</p><p>Ambos marcan</p><p style="width:24px;margin:0;word-break:break-all">Profundizar</p>
    </div>
    <div style="width:300px;overflow-x:auto;scrollbar-width:none;display:flex;gap:4px"><button style="flex:none;width:200px">Mitades</button><button style="flex:none;width:200px">Corners</button></div>
    <div style="width:200px"><div style="width:260px;height:20px">más ancho que su caja</div></div>
  </main>`);
  expect((await cascades(page)).length).toBe(1);
  expect((await unreachableStrips(page)).length).toBe(1);
  expect((await overflowing(page)).length).toBeGreaterThan(0);
  // and a strip with arrows next to it is reachable
  await page.setContent(`<main><div><button data-strip-arrow>‹</button>
    <div style="width:300px;overflow-x:auto;scrollbar-width:none;display:flex"><button style="flex:none;width:400px">Mitades</button></div></div></main>`);
  expect((await unreachableStrips(page)).length).toBe(0);
});

/**
 * The keyboard's focus is always in sight (WCAG 2.2, 2.4.7 and 2.4.11; UX-497). With the Tab key, forwards and backwards: what has the
 * focus shows itself at one point at least - on a phone the bar at the bottom covered prices, matches and links; at a desk, a match's
 * tabs covered the filters under them - and something of it, or around it, is drawn as a ring.
 */
interface Stop {
  who: string;
  hidden: boolean;
  ring: boolean;
}

function focused(page: Page): Promise<Stop | null> {
  return page.evaluate(() => {
    const el = document.activeElement;
    if (!el || el === document.body) return null;
    const box = el.getBoundingClientRect();
    // what is only heard, and a whole panel, which is seen wherever the page is
    if (box.width < 2 || box.height > innerHeight / 2) return null;
    const points = [0.5, 0.15, 0.85].flatMap((a) =>
      [0.5, 0.15, 0.85].map((b) => [box.left + box.width * a, box.top + box.height * b] as const),
    );
    const shown = points.some(([x, y]) => {
      const at = document.elementFromPoint(x, y);
      return at !== null && (el.contains(at) || at.contains(el));
    });
    const drawn = (e: Element, pseudo?: string) => {
      const s = getComputedStyle(e, pseudo);
      // Tailwind's ring is a shadow without blur; the ones it does not use have no size
      const ring = s.boxShadow
        .split(/,(?![^(]*\))/)
        .some((x) => /\) 0px 0px 0px (?!0px)[\d.]+px/.test(x));
      return ring || (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0);
    };
    const near = [
      el,
      ...el.querySelectorAll("*"),
      el.parentElement,
      el.parentElement?.parentElement,
    ];
    return {
      who: `<${el.tagName.toLowerCase()}> ${el.getAttribute("data-testid") ?? ""} «${(
        el.getAttribute("aria-label") ??
        el.textContent ??
        ""
      )
        .trim()
        .slice(0, 40)}»`,
      hidden: !shown,
      ring: near.some((e) => e && (drawn(e) || drawn(e, "::after") || drawn(e, "::before"))),
    };
  });
}

for (const [name, size] of [
  ["a phone", { width: 390, height: 760 }],
  ["a desk", { width: 1280, height: 800 }],
] as const) {
  test(`what has the keyboard's focus is in sight and marked: ${name}`, async ({ page }) => {
    test.setTimeout(240_000);
    await page.setViewportSize(size);
    const match = await firstMatchPath(page);
    const pages = ["/home", "/matches", "/odds", "/help", "/profile/language"];
    if (match) pages.push(`${match}#markets`, `${match}#stats`);
    const lost: string[] = [];
    for (const path of pages) {
      await page.goto(path);
      await settle(page);
      for (const [key, times] of [
        ["Tab", 45],
        ["Shift+Tab", 30],
      ] as const)
        for (let i = 0; i < times; i++) {
          await page.keyboard.press(key);
          // the page has two frames to bring it into sight
          await page.evaluate(
            () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))),
          );
          const stop = await focused(page);
          if (stop?.hidden) lost.push(`${path} ${key} ${i + 1}: ${stop.who} is covered`);
          else if (stop && !stop.ring)
            lost.push(`${path} ${key} ${i + 1}: ${stop.who} has no ring`);
        }
    }
    expect([...new Set(lost)]).toEqual([]);
  });
}

test("«Saltar al contenido» is the first thing the Tab key finds, and what follows is the page's own (UX-500)", async ({
  page,
}) => {
  for (const [width, height] of [
    [320, 760],
    [1280, 800],
  ] as const) {
    await page.setViewportSize({ width, height });
    await page.goto("/matches");
    await settle(page);
    const skip = page.getByTestId("skip-to-content");
    await expect(skip, "nobody sees it until the Tab key").not.toBeInViewport();
    await page.keyboard.press("Tab");
    await expect(skip).toBeFocused();
    await expect(skip).toBeInViewport({ ratio: 1 });
    await page.keyboard.press("Enter");
    await expect(page.locator("main")).toBeFocused();
    await expect(skip).not.toBeInViewport();
    await page.keyboard.press("Tab");
    expect(
      await page.evaluate(() => {
        const main = document.querySelector("main");
        return main !== document.activeElement && !!main?.contains(document.activeElement);
      }),
      `${width} px: the next stop is inside the page`,
    ).toBe(true);
  }
});
