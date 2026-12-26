/**
 * The guides (plan UX-050 to UX-054; plan «Bienvenida y recorrido», section 12), in the browser against the API, on
 * accounts the test makes and deletes at the end:
 *
 * * the welcome tour's four buttons (Empezar, Siguiente, Atrás, Finalizar), and that it does not come back - not on a
 *   reload and not in another browser of the same account;
 * * «Saltar» on the welcome card leaves Inicio's own guide (the one the tour covers) skipped too: the reader who said no
 *   once is not asked again on the next visit (UX-074);
 * * two skips in a row stop the automatic guides of that session; the «?» still brings any back;
 * * every guide, step by step, at the sizes of the plan (320x568, 390x844, 768x1024, 1024x768, 1440x900, 844x390, and
 *   the iPhone 13 in WebKit): the card inside the screen, not over its element, the tab bar or the parlay button, no
 *   sideways scroll, and axe (WCAG 2.2 A and AA) on the card.
 *
 * Not here, because the registry makes them unreachable today: a guide seeded at an older version showing once more
 * (every guide is at version 1 with reshowFrom 1; the rule is in guides.test.ts), and the survey and the notices' offer
 * waiting for a guide (they need the feedback and push stacks; see feedback.spec.ts and push).
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import {
  account,
  consents,
  guidesDone,
  keepAPick,
  owner,
  remove,
  signIn,
  todaysTeam,
} from "./readers";
import { L, assertClean, settle, skipWelcome, watch } from "./support";

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"];
const t = L.es;
const MORE = [
  "general",
  "home",
  "matches",
  "live",
  "match",
  "picks",
  "parlays",
  "odds",
  "my_picks",
  "profile",
];

const card = (page: Page) => page.getByTestId("guide-card");

/** Waits until the card has moved to its place (the page scrolls to the element, the card measures it). */
async function placed(page: Page): Promise<void> {
  await page.evaluate(
    () =>
      new Promise<void>((done) => {
        requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done, 120)));
      }),
  );
}

/** What is wrong with the card on screen right now: out of the screen, over its element, over the tab bar or the slip. */
async function problems(page: Page, label: string): Promise<string[]> {
  const found = await page.evaluate(
    ({ nav }) => {
      const out: string[] = [];
      const box = (el: Element | null) => {
        if (!el) return null;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 ? r : null;
      };
      const meet = (a: DOMRect, b: DOMRect) =>
        a.left < b.right - 1 &&
        a.right > b.left + 1 &&
        a.top < b.bottom - 1 &&
        a.bottom > b.top + 1;
      const c = box(document.querySelector('[data-testid="guide-card"]'));
      if (!c) return ["no card"];
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      if (c.left < -0.5 || c.top < -0.5 || c.right > vw + 0.5 || c.bottom > vh + 0.5)
        out.push(
          `the card leaves the screen (${[c.left, c.top, c.right, c.bottom].map(Math.round)} in ${vw}x${vh})`,
        );
      const ring = box(document.querySelector('[data-testid="guide-ring"]'));
      if (ring && meet(c, ring)) {
        // docked below 1024 px: an element taller than the free band above the card is shown from its top, the card over
        // its lower part; any other is wholly above the card. From 1024 px the card sits beside the element.
        const head = Math.max(0, box(document.querySelector("header"))?.bottom ?? 0);
        const free = vw >= 1024 ? vh - head - c.height - 24 : c.top - head - 16;
        if (ring.height + 8 <= free) out.push("the card covers the element it points at");
        else if (ring.top < head - 8 || c.top - ring.top < 40)
          out.push("the card hides the start of a tall element it points at");
      }
      // AP-P03: the ring hugs what its element shows: at most 8 px from the content on each side (6 px of margin + 2 of
      // rounding), so never a whole row around a few chips. An element that draws a box of its own (a card, a button) is
      // its own content.
      const named = document
        .querySelector('[data-testid="guide-ring"]')
        ?.getAttribute("data-anchor");
      if (ring && named) {
        const el = Array.from(
          document.querySelectorAll<HTMLElement>(`[data-guide="${named}"]`),
        ).find((e) => e.getClientRects().length > 0 && e.getBoundingClientRect().width > 0);
        const paints = (e: Element) => {
          const cs = getComputedStyle(e);
          return (
            (cs.backgroundColor !== "rgba(0, 0, 0, 0)" && cs.backgroundColor !== "transparent") ||
            cs.backgroundImage !== "none" ||
            cs.boxShadow !== "none" ||
            ["top", "right", "bottom", "left"].some(
              (s) =>
                parseFloat(cs.getPropertyValue(`border-${s}-width`)) > 0 &&
                cs.getPropertyValue(`border-${s}-style`) !== "none",
            )
          );
        };
        if (el && !paints(el) && !/^(button|a|input|select|textarea)$/.test(el.localName)) {
          const own = el.getBoundingClientRect();
          let l = Infinity;
          let tp = Infinity;
          let r = -Infinity;
          let b = -Infinity;
          const see = (x: DOMRect) => {
            if (x.width <= 0 || x.height <= 0) return;
            l = Math.min(l, x.left);
            tp = Math.min(tp, x.top);
            r = Math.max(r, x.right);
            b = Math.max(b, x.bottom);
          };
          const walk = (n: Element) => {
            for (const c of Array.from(n.childNodes)) {
              if (c.nodeType === 3 && c.textContent?.trim()) {
                const rg = document.createRange();
                rg.selectNodeContents(c);
                for (const x of Array.from(rg.getClientRects())) see(x);
              } else if (c.nodeType === 1) {
                const e = c as HTMLElement;
                const cs = getComputedStyle(e);
                if (cs.display === "none" || cs.visibility === "hidden" || cs.position === "fixed")
                  continue;
                if (
                  /^(button|a|input|select|textarea|svg|img|canvas)$/.test(e.localName) ||
                  paints(e)
                )
                  see(e.getBoundingClientRect());
                else walk(e);
              }
            }
          };
          walk(el);
          l = Math.max(l, own.left);
          tp = Math.max(tp, own.top);
          r = Math.min(r, own.right);
          b = Math.min(b, own.bottom);
          if (r > l && b > tp) {
            const gaps = {
              left: l - ring.left,
              top: tp - ring.top,
              right: ring.right - r,
              bottom: ring.bottom - b,
            };
            for (const [side, gap] of Object.entries(gaps))
              if (gap > 8.5)
                out.push(
                  `the ring of «${named}» is ${Math.round(gap)} px from its content (${side})`,
                );
            if (ring.width - (r - l) > 16.5)
              out.push(
                `the ring of «${named}» is wider than its content by ${Math.round(ring.width - (r - l))} px`,
              );
          }
        }
      }
      for (const bar of Array.from(document.querySelectorAll(`nav[aria-label="${nav}"]`))) {
        const r = box(bar);
        if (r && getComputedStyle(bar.closest("header") ?? bar).position !== "static" && meet(c, r))
          out.push("the card covers the navigation bar");
      }
      const slip = box(document.querySelector('[data-testid="slip-open"]'));
      if (slip && meet(c, slip)) out.push("the card covers the parlay button");
      const de = document.documentElement;
      if (de.scrollWidth > de.clientWidth) out.push("the page scrolls sideways");
      return out;
    },
    { nav: t.nav.mainNavigation },
  );
  return found.map((p) => `${label}: ${p}`);
}

/** Goes through the open guide step by step, checking every step; ends with Finalizar (or where there is no more). */
async function walk(page: Page, label: string, bad: string[]): Promise<number> {
  const open = card(page);
  await expect(open, `${label}: the guide opens`).toBeVisible();
  let steps = 0;
  for (let n = 0; n < 9; n++) {
    await placed(page);
    steps += 1;
    const wrong = await problems(page, `${label} #${n}`);
    if (wrong.length > 0)
      await page.screenshot({
        path: test.info().outputPath(`${label}-${n}.png`),
      });
    bad.push(...wrong);
    const axe = await new AxeBuilder({ page })
      .withTags(WCAG)
      .include('[data-testid="guide-card"]')
      .analyze();
    for (const v of axe.violations)
      bad.push(
        `${label} #${n}: axe ${v.id} (${v.impact}): ${v.nodes.map((x) => x.target.join(" ")).join(", ")}`,
      );
    const finish = open.getByTestId("guide-finish");
    if (await finish.count()) {
      await finish.click();
      await expect(open).toHaveCount(0);
      return steps;
    }
    const step = await open.getAttribute("data-step");
    const go = (await open.getByTestId("guide-start").count())
      ? open.getByTestId("guide-start")
      : open.getByTestId("guide-next");
    if (!(await go.count())) break;
    await go.click();
    await expect(async () => {
      if ((await open.count()) === 0) return;
      expect(await open.getAttribute("data-step")).not.toBe(step);
    }).toPass({ timeout: 10_000 });
  }
  return steps;
}

test("the welcome tour: Empezar, Siguiente, Atrás and Finalizar, remembered on a reload and in another browser", async ({
  page,
  browser,
}) => {
  test.setTimeout(240_000);
  const admin = await owner();
  const { id, email } = await account(admin, "gtour");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    await page.goto("/home");
    const open = card(page);
    await expect(open).toHaveAttribute("data-guide-key", "general");
    // the welcome card: Saltar and Empezar, no Atrás yet
    await expect(open.getByTestId("guide-skip")).toBeVisible();
    await expect(open.getByTestId("guide-back")).toHaveCount(0);
    await open.getByTestId("guide-start").click();
    await expect(open).toContainText(t.guides.progress.split("{")[0] ?? "");
    // step 1: no Atrás; Siguiente to step 2, where Atrás goes back to step 1
    await expect(open.getByTestId("guide-back")).toHaveCount(0);
    const first = await open.getAttribute("data-step");
    await open.getByTestId("guide-next").click();
    await expect(open).not.toHaveAttribute("data-step", first ?? "");
    await open.getByTestId("guide-back").click();
    await expect(open).toHaveAttribute("data-step", first ?? "");
    // to the last step, which says Finalizar and has no Saltar
    for (let i = 0; i < 8 && (await open.getByTestId("guide-finish").count()) === 0; i++) {
      const at = await open.getAttribute("data-step");
      await open.getByTestId("guide-next").click();
      await expect(open).not.toHaveAttribute("data-step", at ?? "");
    }
    await expect(open.getByTestId("guide-skip")).toHaveCount(0);
    await open.getByTestId("guide-finish").click();
    await expect(open).toHaveCount(0);
    await settle(page);
    await page.reload();
    await settle(page);
    await expect(card(page), "a reload: not again").toHaveCount(0);
    // another browser of the same account: not again either (the state is the account's, not the browser's)
    const other = await browser.newContext();
    try {
      const second = await other.newPage();
      await signIn(second, email);
      await second.goto("/home");
      await settle(second);
      await expect(card(second), "another browser: not again").toHaveCount(0);
    } finally {
      await other.close();
    }
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("Saltar on the welcome card leaves Inicio's own guide skipped too: no guide on the next visit; «?» still brings it", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "gskip");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    await page.goto("/home");
    await expect(card(page)).toHaveAttribute("data-guide-key", "general");
    await card(page).getByTestId("guide-skip").click();
    await expect(card(page)).toHaveCount(0);
    await settle(page);
    await page.reload();
    await settle(page);
    await expect(card(page), "the next visit to Inicio: no guide").toHaveCount(0);
    await page.getByTestId("guide-help").click();
    await expect(card(page), "«?» brings Inicio's guide").toHaveAttribute("data-guide-key", "home");
    await page.keyboard.press("Escape");
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("two skips in a row stop the automatic guides of the session; «?» still brings them", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const admin = await owner();
  const { id, email } = await account(admin, "gtwo");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await page.setViewportSize({ width: 1440, height: 900 });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await guidesDone(page.request, ["general", "home", "profile"]);
    await consents(page);
    await keepAPick(page.request, (await todaysTeam(page.request)).fixture);
    // moving by the bar's links keeps the session (a reload would start it again)
    const go = async (href: string) => {
      await page
        .locator(`nav[aria-label="${t.nav.mainNavigation}"] a[href="${href}"]:visible`)
        .first()
        .click();
      await expect(page).toHaveURL(new RegExp(`${href}$`));
    };
    await page.goto("/home");
    await settle(page);
    await go("/picks");
    await expect(card(page), "first screen: its guide").toHaveAttribute("data-guide-key", "picks");
    await page.keyboard.press("Escape");
    await expect(card(page)).toHaveCount(0);
    await go("/my-picks");
    await expect(card(page), "second screen: its guide").toHaveAttribute(
      "data-guide-key",
      "my_picks",
    );
    await page.keyboard.press("Escape");
    await expect(card(page)).toHaveCount(0);
    await go("/matches");
    // the page itself, not the one on its way out, carries the «?» that is pressed next
    await expect(page.locator('[data-guide="matches-days"]')).toBeVisible();
    await settle(page);
    await expect(card(page), "after two skips: nothing by itself").toHaveCount(0);
    await page.getByTestId("guide-help").click();
    await expect(card(page), "«?» still works").toHaveAttribute("data-guide-key", "matches");
    await page.keyboard.press("Escape");
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("«?» pressed while the page changes never opens a guide without its elements (UX-083)", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "grace");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await page.setViewportSize({ width: 390, height: 844 });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await guidesDone(page.request, ["general", "home", "profile", "picks", "matches", "my_picks"]);
    await consents(page);
    await page.goto("/home");
    await settle(page);
    // a watcher in the page: every progress line a card shows, and the «?» pressed on every frame while the route changes
    await page.evaluate(() => {
      const seen: string[] = [];
      (window as unknown as { __cards: string[] }).__cards = seen;
      new MutationObserver(() => {
        for (const p of Array.from(document.querySelectorAll('[data-testid="guide-card"] p'))) {
          const text = p.textContent ?? "";
          if (/\d+\D+\d+/.test(text)) seen.push(text.trim());
        }
      }).observe(document.body, { subtree: true, childList: true, characterData: true });
    });
    for (const href of ["/matches", "/picks", "/my-picks", "/home"]) {
      await page.evaluate(
        ([to, label]) => {
          document
            .querySelector<HTMLAnchorElement>(`nav[aria-label="${label}"] a[href="${to}"]`)
            ?.click();
          let frames = 0;
          const w = window as unknown as { __pressing: boolean };
          w.__pressing = true;
          const press = () => {
            document.querySelector<HTMLButtonElement>('[data-testid="guide-help"]')?.click();
            if (++frames < 60) requestAnimationFrame(press);
            else w.__pressing = false;
          };
          requestAnimationFrame(press);
        },
        [href, t.nav.mainNavigation],
      );
      await page.waitForFunction(
        () => !(window as unknown as { __pressing: boolean }).__pressing,
        undefined,
        { timeout: 30_000 },
      );
      await page.waitForTimeout(1000);
      // whatever is up now is closed (Escape skips a guide that is not owed)
      await page.keyboard.press("Escape");
      await expect(card(page)).toHaveCount(0);
    }
    const cards = await page.evaluate(() => (window as unknown as { __cards: string[] }).__cards);
    expect(
      cards.filter((c) => /\bde 0\b/.test(c)),
      "no «Paso n de 0» was ever shown",
    ).toEqual([]);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("when a guide closes, the focus goes back to the «?» that opened it, or to the page's start for one that opened by itself (UX-083)", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "gfocus");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await page.setViewportSize({ width: 1440, height: 900 });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await guidesDone(page.request, ["general", "home", "profile", "matches", "my_picks"]);
    await consents(page);
    await page.goto("/home");
    await settle(page);
    // by keyboard: Tab to «?», Enter opens, Escape closes - and the focus is back on the «?»
    const help = page.getByTestId("guide-help");
    await help.focus();
    await page.keyboard.press("Enter");
    await expect(card(page)).toBeVisible();
    await expect(card(page).getByRole("heading")).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(card(page)).toHaveCount(0);
    await expect(help, "back on the «?»").toBeFocused();
    // opened by itself (Picks was not seen): closed, the focus is not left on nothing
    await page
      .locator(`nav[aria-label="${t.nav.mainNavigation}"] a[href="/picks"]:visible`)
      .first()
      .click();
    await expect(card(page)).toHaveAttribute("data-guide-key", "picks");
    await page.keyboard.press("Escape");
    await expect(card(page)).toHaveCount(0);
    await expect
      .poll(() => page.evaluate(() => document.activeElement === document.body))
      .toBe(false);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the welcome tour by keyboard alone, with reduced motion: the focus stays in the card and goes back to the page at the end (UX-083)", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "gkeys");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1280, height: 800 });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    await page.goto("/home");
    const open = card(page);
    await expect(open).toHaveAttribute("data-guide-key", "general");
    // the focus is in the card from the first moment, and Tab goes round its buttons without leaving it
    const inside = () =>
      page.evaluate(() => Boolean(document.activeElement?.closest('[data-testid="guide-card"]')));
    await expect.poll(inside).toBe(true);
    for (let i = 0; i < 6; i++) {
      await page.keyboard.press("Tab");
      expect(await inside(), `Tab ${i + 1} stays in the card`).toBe(true);
    }
    for (let i = 0; i < 6; i++) {
      await page.keyboard.press("Shift+Tab");
      expect(await inside(), `Shift+Tab ${i + 1} stays in the card`).toBe(true);
    }
    // Empezar and every Siguiente by keyboard, up to Finalizar
    const press = async (testid: string) => {
      const button = open.getByTestId(testid);
      await button.focus();
      await expect(button).toBeFocused();
      await page.keyboard.press("Enter");
    };
    await press("guide-start");
    for (let i = 0; i < 9 && (await open.getByTestId("guide-finish").count()) === 0; i++) {
      const at = await open.getAttribute("data-step");
      await press("guide-next");
      await expect(open).not.toHaveAttribute("data-step", at ?? "");
    }
    await press("guide-finish");
    await expect(open).toHaveCount(0);
    // the tour is over: the focus is on the page, not on nothing
    await expect
      .poll(() => page.evaluate(() => document.activeElement === document.body))
      .toBe(false);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("without a connection: a guide skipped offline does not come back, and the API learns of it when the connection returns (UX-083)", async ({
  page,
  context,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "goff");
  try {
    // offline, the browser's own failed requests are expected: only what the page throws counts
    const thrown: string[] = [];
    page.on("pageerror", (err) => thrown.push(err.message.slice(0, 300)));
    await page.setViewportSize({ width: 390, height: 844 });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    await page.goto("/home");
    await expect(card(page)).toHaveAttribute("data-guide-key", "general");
    // the connection goes while the card is up: Saltar still works, and the page counts it
    await context.setOffline(true);
    await card(page).getByTestId("guide-skip").click();
    await expect(card(page)).toHaveCount(0);
    // the same page does not bring it back, by its own account of what was done
    await page.waitForTimeout(500);
    await expect(card(page)).toHaveCount(0);
    await context.setOffline(false);
    // back online the page tells the API (what waited in the device's queue goes on the «online» event)
    await page.evaluate(() => window.dispatchEvent(new Event("online")));
    await expect
      .poll(
        async () => {
          const me = await page.request.get("/api/v1/auth/me");
          const body = (await me.json()) as {
            guides?: Array<{ guide: string; status: string }>;
          };
          return body.guides?.find((g) => g.guide === "general")?.status;
        },
        { timeout: 20_000 },
      )
      .toBe("skipped");
    await page.reload();
    await settle(page);
    await expect(card(page), "after a reload: not again").toHaveCount(0);
    expect(thrown, "the page threw nothing").toEqual([]);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

const SIZES: Array<[number, number]> = [
  [320, 568],
  [390, 844],
  [768, 1024],
  [1024, 768],
  [1440, 900],
  [844, 390],
];

function responsive(name: string, size: { width: number; height: number }): void {
  test(`every guide, step by step, ${name}: inside the screen, not over its element, the bar or the parlay button, axe clean`, async ({
    page,
  }) => {
    test.setTimeout(420_000);
    const admin = await owner();
    const { id, email } = await account(admin, "gsize");
    try {
      const w = watch(page, { expect401: true, expectStatus: [403] });
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.setViewportSize(size);
      await signIn(page, email);
      await skipWelcome(page.request, { guides: "keep" });
      await guidesDone(page.request, MORE); // none by itself: each is brought by hand below
      await consents(page);
      const team = await todaysTeam(page.request);
      await keepAPick(page.request, team.fixture);
      const bad: string[] = [];
      let steps = 0;
      // the welcome tour, from Ayuda > Recorridos
      await page.goto("/help");
      await page.getByTestId("guides-panel").locator("summary").click();
      await page.getByTestId("guide-open-general").click();
      await expect(page).toHaveURL(/\/home$/);
      steps += await walk(page, "general", bad);
      const screens: Array<[string, string]> = [
        ["/home", "home"],
        ["/matches", "matches"],
        ["/live", "live"],
        [`/matches/${team.fixture}`, "match"],
        ["/picks", "picks"],
        ["/parlays", "parlays"],
        ["/odds", "odds"],
        ["/my-picks", "my_picks"],
        ["/profile", "profile"],
      ];
      for (const [path, guide] of screens) {
        await page.goto(path);
        await settle(page);
        const help = page.getByTestId("guide-help");
        if ((await help.count()) === 0) {
          bad.push(`${guide}: no «?» on ${path} (the screen is off or empty in this stack)`);
          continue;
        }
        await help.first().click();
        steps += await walk(page, guide, bad);
      }
      expect(steps, "the steps seen").toBeGreaterThan(20);
      expect(bad, "what is wrong with the guides at this size").toEqual([]);
      await assertClean(page, w);
    } finally {
      await remove(admin, id, email);
      await admin.dispose();
    }
  });
}

for (const [width, height] of SIZES) responsive(`at ${width}x${height}`, { width, height });
responsive("on an iPhone 13 (WebKit)", { width: 390, height: 844 });
