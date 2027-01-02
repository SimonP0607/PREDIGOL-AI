/**
 * The welcome, the favourites, the hints and the tour (plan UX, A13; gate G8), in the browser against the API, on accounts
 * the test makes and deletes at the end:
 *
 * * a new account - invited, its e-mail's link opened, when the QA API runs with self-service on (QA_SELF_SERVICE=1,
 *   QA_MESSENGER=1, E2E_MAIL_SINK), else made by the owner with its password - goes from its first entry through the
 *   consents, «Tu fútbol» and «Qué es PrediGol» to Inicio with «Hoy en tus ligas» in under 90 seconds, timed; and never
 *   sees the welcome again;
 * * an account from before A13 (E2E_DATABASE_URL moves its creation back a month) sees one screen of favourites; skipping
 *   keeps the suggested ones, labelled, with the way to choose;
 * * a link opened before the welcome (UX-396): its page is never drawn - not without the product's frame, not as its own error
 *   screen - and the welcome keeps where the reader was going;
 * * the picker on a 320 px phone: nothing sideways, every control in a finger's reach - and by keyboard alone;
 * * the guide of Picks, a match, the parlays and Mis picks (plan UX-052): once on the first visit, Escape skips it, never again
 *   after a reload, and the «?» of the header brings it back;
 * * the welcome tour (plan UX-051): from Ayuda > Guías it goes through its steps and is remembered; on a phone it comes up by
 *   itself on the first visit to Inicio, above the tab bar, and Escape skips it for good;
 * * the guide of Perfil (plan UX-053): owed, with no Saltar and no cross; Escape pauses it, it goes on from the same step, and
 *   once finished it does not come back;
 * * the star in a match's header follows the team; Inicio then says why its match is there;
 * * the markets a reader reads (closing plan 3.1): chosen in the profile, kept by a save that leaves them out; a market alone
 *   makes Inicio's «Para ti» (closing plan 3.2), and clearing it takes the layer away.
 */
import AxeBuilder from "@axe-core/playwright";
import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, request, test, type APIRequestContext, type Page } from "@playwright/test";
import { statePath } from "./accounts";
import {
  account,
  consents,
  keepAPick,
  owner,
  remove,
  signIn,
  todaysTeam,
  PASSWORD,
} from "./readers";
import {
  L,
  asksForTheirTeam,
  assertClean,
  getJson,
  sendJson,
  settle,
  quietGuides,
  skipWelcome,
  smallTargets,
  watch,
} from "./support";

const BASE = process.env["E2E_BASE_URL"] ?? "http://127.0.0.1:5173";
const SINK = process.env["E2E_MAIL_SINK"] ?? "";
const DB = (process.env["E2E_DATABASE_URL"] ?? "").replace(
  "postgresql+psycopg://",
  "postgresql://",
);
const CHOSEN = "La-tarde-del-clasico-26"; // gitleaks:allow - the password an invited QA reader chooses
const SAME_SITE = { "x-requested-with": "predigol" };
const PHONE = { width: 320, height: 720 };
const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"];
const t = L.es;
const o = t.onboarding;
/** Plan UX, section 19 and gate G8: from the activation to the first value, timed. */
const LIMIT_MS = 90_000;

async function selfService(): Promise<boolean> {
  const api = await request.newContext({ baseURL: BASE, extraHTTPHeaders: SAME_SITE });
  const r = await getJson<{ self_service: boolean }>(api, "/api/v1/auth/options");
  await api.dispose();
  return r.body.self_service;
}

interface Mail {
  to: string;
  template: string;
  text: string;
  at: string;
}

async function invitationLink(to: string, since: number): Promise<string> {
  let found: Mail | undefined;
  await expect(async () => {
    found = readdirSync(SINK)
      .filter((f) => f.endsWith(".json"))
      .map((f) => JSON.parse(readFileSync(join(SINK, f), "utf8")) as Mail)
      .filter((m) => m.to === to && m.template === "invitation" && Date.parse(m.at) >= since)
      .sort((a, b) => Date.parse(b.at) - Date.parse(a.at))[0];
    expect(found, `an invitation to ${to} in ${SINK}`).toBeTruthy();
  }).toPass({ timeout: 60_000, intervals: [1_000] });
  const m = /https?:\/\/\S+?\/activate#t=([A-Za-z0-9_-]{43})\b/.exec(found?.text ?? "");
  expect(m, "the e-mail carries its /activate link").toBeTruthy();
  return `/activate#t=${m?.[1] ?? ""}`;
}

test("a new account: from its first entry to «Hoy en tus ligas» with its favourites in under 90 seconds, and never again", async ({
  page,
}) => {
  test.setTimeout(240_000);
  const admin = await owner();
  const invited = (await selfService()) && SINK !== "";
  let id = 0;
  let email = `e2e.welcome.new.${Date.now()}@predigol.local`;
  try {
    let started: number;
    // 403 consent_required while the boxes are owed; 401 from the anonymous /auth/me
    const w = watch(page, { expect401: true, expectStatus: [403] });
    if (invited) {
      const since = Date.now();
      const r = await sendJson<{ data: { id: number } }>(
        admin,
        "POST",
        "/api/v1/admin/users/invite",
        {
          email,
          display_name: "Bienvenida E2E",
          language: "es",
          timezone: "America/Bogota",
        },
      );
      expect(r.status, "the owner invites").toBe(201);
      id = r.body.data.id;
      const link = await invitationLink(email, since);
      started = Date.now();
      await page.goto(link);
      await expect(page.getByTestId("activate-form")).toBeVisible();
      await page.getByTestId("new-password").fill(CHOSEN);
      await page.getByTestId("new-password-repeat").fill(CHOSEN);
      await page.getByTestId("activate-submit").click();
    } else {
      ({ id, email } = await account(admin, "new"));
      started = Date.now();
      await signIn(page, email);
      await quietGuides(page.request); // not about the guides
    }
    await consents(page);

    // «Tu fútbol»: the suggested ones already ticked, a team found by name and added
    await expect(page).toHaveURL(/\/welcome$/);
    const welcome = page.getByTestId("welcome");
    await expect(welcome).toHaveAttribute("data-step", "football");
    await expect(page.getByTestId("welcome-progress")).toHaveText(
      o.welcome.step.replace("{n}", "1").replace("{total}", "3"),
    );
    const chosen = page.getByTestId("fav-chosen");
    await expect(chosen.getByTestId("fav-chip").first()).toBeVisible();
    const suggested = await chosen.getByTestId("fav-chip").count();
    const team = await todaysTeam(page.request);
    await page.getByTestId("fav-search").fill(team.name.slice(0, 5));
    const result = page.getByTestId("fav-team").filter({ hasText: team.name }).first();
    await expect(result).toBeVisible();
    if ((await result.getAttribute("aria-pressed")) === "false") await result.click();
    await expect(result).toHaveAttribute("aria-pressed", "true");
    await expect(chosen.getByTestId("fav-chip")).toHaveCount(suggested + 1);
    await page.getByTestId("welcome-save").click();

    // «¿Dónde juegas?» (UX-568): their houses and markets, for who has some; it asks for none to go on
    await expect(welcome).toHaveAttribute("data-step", "houses");
    await expect(page.getByTestId("welcome-bar")).toHaveAttribute("aria-valuenow", "2");
    await expect(page.getByTestId("houses-panel")).toBeVisible();
    await page.getByTestId("welcome-houses-done").click();

    // «Qué es PrediGol»: three sentences, then Inicio
    await expect(welcome).toHaveAttribute("data-step", "about");
    await expect(page.getByTestId("welcome-about").locator("li")).toHaveCount(3);
    // the legal notice no longer sits in a paragraph of the step (AP-B04, D12): it stays in the foot of the page
    await expect(page.getByTestId("welcome-what")).toHaveCount(0);
    await expect(page.getByTestId("disclaimer")).toBeVisible();
    await expect(page.getByTestId("welcome-bar")).toHaveAttribute("aria-valuenow", "3");
    await page.getByTestId("welcome-enter").click();
    await expect(page).toHaveURL(/\/home$/);
    const block = page.getByTestId("home-today");
    await expect(block.locator("h2")).toHaveText(t.home.today.title);
    await expect(block).toContainText(team.name);
    const elapsed = Date.now() - started;
    test
      .info()
      .annotations.push({ type: "timing", description: `first entry to Inicio: ${elapsed} ms` });
    console.log(
      `onboarding timing (${invited ? "from the invitation's link" : "from the sign-in"}): ${elapsed} ms`,
    );
    expect(elapsed, "plan UX G8: under 90 seconds").toBeLessThan(LIMIT_MS);
    // useful content in the first minute, with or without picks: today's matches of the reader's own, why each is there
    await expect(block.getByTestId("today-row").first()).toBeVisible();
    await expect(block.getByTestId("today-why").first()).toBeVisible();
    await settle(page);
    await assertClean(page, w);

    // never again: the welcome is done, its address leads to Inicio
    await page.goto("/welcome");
    await expect(page).toHaveURL(/\/home$/);
    const state = await getJson<{ welcome_due: boolean; onboarded_at: string | null }>(
      page.request,
      "/api/v1/me/onboarding",
    );
    expect(state.body.welcome_due).toBe(false);
    expect(state.body.onboarded_at).not.toBeNull();
    const favorites = await getJson<{ suggested: boolean; teams: Array<{ id: number }> }>(
      page.request,
      "/api/v1/me/favorites",
    );
    expect(favorites.body.suggested).toBe(false);
    expect(favorites.body.teams.map((x) => x.id)).toContain(team.id);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the short tour from the last step of the welcome: Inicio opens with its first step, and the welcome does not come back (UX-636)", async ({
  page,
}) => {
  const admin = await owner();
  const { id, email } = await account(admin, "tour");
  try {
    await signIn(page, email);
    await consents(page);
    await page.getByTestId("welcome-skip").click();
    await page.getByTestId("welcome-houses-done").click();
    await expect(page.getByTestId("welcome")).toHaveAttribute("data-step", "about");
    await page.getByTestId("welcome-tour").click();
    await expect(page).toHaveURL(/\/home$/);
    await expect(page.getByTestId("guide-card")).toContainText(t.guides.general.home.title);
    await page.goBack();
    await expect(page).not.toHaveURL(/\/welcome/);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("who goes in without the short tour is not asked again over Inicio, nor on the next visit, and «?» still opens it (UX-644)", async ({
  page,
}) => {
  const admin = await owner();
  const { id, email } = await account(admin, "notour");
  try {
    await signIn(page, email);
    await consents(page);
    await page.getByTestId("welcome-skip").click();
    await page.getByTestId("welcome-houses-done").click();
    await expect(page.getByTestId("welcome-tour")).toBeVisible();
    await page.getByTestId("welcome-enter").click();
    await expect(page).toHaveURL(/\/home$/);
    await expect(page.getByTestId("home-results")).toBeVisible();
    await settle(page);
    await expect(page.getByTestId("guide-card")).toHaveCount(0);
    await expect(async () => {
      const { body } = await getJson<{ guides?: { guide: string; status: string }[] }>(
        page.request,
        "/api/v1/auth/me",
      );
      const said = (key: string) => body.guides?.find((g) => g.guide === key)?.status;
      expect([said("general"), said("home")]).toEqual(["skipped", "skipped"]);
    }).toPass({ timeout: 15_000 });
    await page.reload();
    await expect(page.getByTestId("home-results")).toBeVisible();
    await settle(page);
    await expect(page.getByTestId("guide-card")).toHaveCount(0);
    await page.getByTestId("guide-help").click();
    await expect(page.getByTestId("guide-card")).toBeVisible();
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("an account from before: one screen of favourites; skipping keeps the suggested ones, labelled, with the way to choose", async ({
  page,
}) => {
  test.skip(!DB, "E2E_DATABASE_URL: the QA base, to move the account's creation back a month");
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "older");
  try {
    execFileSync(
      "psql",
      [
        DB,
        "-v",
        "ON_ERROR_STOP=1",
        "-qtAc",
        `UPDATE auth.users SET created_at = now() - interval '30 days' WHERE id = ${Number(id)}`,
      ],
      { stdio: "pipe" },
    );
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await quietGuides(page.request); // not about the guides
    await consents(page);
    await expect(page).toHaveURL(/\/welcome$/);
    await expect(page.getByTestId("welcome")).toHaveAttribute("data-step", "football");
    await expect(page.getByTestId("welcome-progress"), "one screen: no steps to count").toHaveCount(
      0,
    );
    await expect(page.getByTestId("welcome")).toContainText(o.welcome.football.introOlder);
    await page.getByTestId("welcome-skip").click();
    await expect(page).toHaveURL(/\/home$/);
    // with no favourites nothing says «tuyo» (closing plan 3.2; UX-506): one thing asks for their team, and in their free days it is
    // the first of «Primeros pasos» (UX-640). Following one leaves the sheet where it is until they close it, and then comes the next
    await expect(page.getByTestId("home-today")).toHaveCount(0);
    await expect(asksForTheirTeam(page)).toHaveCount(1);
    const steps = page.getByTestId("first-steps");
    await expect(steps).toContainText(t.home.first.team.title);
    await steps.getByTestId("first-steps-go").click();
    const sheet = page.getByTestId("edit-favorites");
    await expect(sheet.locator('input[type="search"]')).toBeFocused();
    await page.keyboard.press("Escape");
    await page.goto("/profile/football");
    await expect(page.getByTestId("football-current")).toHaveAttribute("data-suggested", "true");
    await settle(page);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("«Primeros pasos»: the sheet where they choose their team stays until they close it, and then comes the next step (UX-640)", async ({
  page,
}) => {
  const admin = await owner();
  const { id, email } = await account(admin, "steps");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await skipWelcome(page.request);
    await consents(page);
    await page.goto("/home");
    const steps = page.getByTestId("first-steps");
    await expect(steps).toHaveAttribute("data-step", "team");
    await steps.getByTestId("first-steps-go").click();
    const sheet = page.getByTestId("edit-favorites");
    const team = await todaysTeam(page.request);
    await sheet.getByTestId("fav-search").fill(team.name.slice(0, 5));
    await sheet.getByTestId("fav-team").filter({ hasText: team.name }).first().click();
    await expect(sheet.getByTestId("edit-favorites-saved")).toBeVisible();
    // Inicio already counts it behind the sheet: the card does not go on, nor take the sheet with it, while they may want another
    await expect(page.getByTestId("home-today")).toHaveCount(1);
    await expect(sheet).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(sheet).toHaveCount(0);
    await expect(steps).not.toHaveAttribute("data-step", "team");
    await settle(page);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("a link opened before the welcome: its page is never drawn, and the welcome keeps where the reader was going", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "link");
  try {
    // 403 consent_required while the boxes are owed; 401 from the anonymous /auth/me
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await quietGuides(page.request); // not about the guides
    await consents(page);
    await expect(page).toHaveURL(/\/welcome$/);
    // The address changes before the page does (UX-396): on the way to the welcome, the page asked for was drawn for a moment
    // without the product's frame - «useSlip outside SlipProvider» in the console and the page's own error screen on these three.
    for (const path of ["/picks", "/parlays", "/my-picks"]) {
      await page.goto(path);
      await expect(page).toHaveURL(new RegExp(`/welcome\\?next=${encodeURIComponent(path)}$`));
      await expect(page.getByTestId("welcome")).toHaveAttribute("data-step", "football");
      await settle(page);
      await assertClean(page, w);
    }
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the picker on a 320 px phone: nothing sideways, every control in a finger's reach; and by keyboard alone", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "phone");
  try {
    await page.setViewportSize(PHONE);
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await quietGuides(page.request); // not about the guides
    await consents(page);
    await expect(page).toHaveURL(/\/welcome$/);
    await expect(page.getByTestId("fav-league").first()).toBeVisible();
    await settle(page);
    const sideways = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(sideways, "nothing scrolls sideways at 320 px").toBeLessThanOrEqual(0);
    // the picker and the welcome's own buttons (the header's language switch and the notice's links are the shared
    // ones responsive.spec.ts measures on a touch phone)
    const small = await smallTargets(page, '[data-testid="welcome"] main');
    expect(small, "every toggle, chip and button 44 px").toEqual([]);
    await expect(page.getByTestId("fav-search")).toHaveCSS("font-size", "16px");
    const axe = await new AxeBuilder({ page })
      .withTags(WCAG)
      .include('[data-testid="welcome"]')
      .analyze();
    expect(
      axe.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`),
      "the welcome passes axe (WCAG 2.2 AA)",
    ).toEqual([]);

    // the keyboard alone: the search, a league's toggle (Space), the save (Enter)
    await page.getByTestId("fav-search").focus();
    await expect(page.getByTestId("fav-search")).toBeFocused();
    // the other countries come on request (UX-515); a folded one opens with Enter; a league's toggle changes with Space
    const more = page.getByTestId("fav-countries-more");
    if (await more.count()) {
      await more.focus();
      await page.keyboard.press("Enter");
      await expect(more).toHaveCount(0);
    }
    const folded = await page
      .locator('[data-testid="fav-country"]:not([open])')
      .first()
      .getAttribute("data-country");
    const closed = page.locator(`[data-testid="fav-country"][data-country="${folded ?? ""}"]`);
    await closed.locator("summary").focus();
    await page.keyboard.press("Enter");
    await expect(closed).toHaveAttribute("open", "");
    const league = closed.getByTestId("fav-league").first();
    const before = await league.getAttribute("aria-pressed");
    await league.focus();
    await page.keyboard.press("Space");
    await expect(league).toHaveAttribute("aria-pressed", before === "true" ? "false" : "true");
    await page.getByTestId("welcome-save").focus();
    await page.keyboard.press("Enter");
    // «¿Dónde juegas?» (UX-568) keeps to the same width, the same reach and the same keyboard
    await expect(page.getByTestId("welcome")).toHaveAttribute("data-step", "houses");
    await expect(page.getByTestId("houses-panel")).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
      "nor do the houses scroll sideways",
    ).toBeLessThanOrEqual(0);
    expect(
      await smallTargets(page, '[data-testid="welcome"] main'),
      "nor a house out of a finger's reach",
    ).toEqual([]);
    await page.getByTestId("welcome-houses-done").focus();
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("welcome")).toHaveAttribute("data-step", "about");
    await page.getByTestId("welcome-enter").focus();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/home$/);
    await settle(page);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

for (const width of [320, 1440]) {
  test(`the search finds its results right under the field, and «Mercados que más miras» comes after them: ${width} px (AP-B01)`, async ({
    page,
  }) => {
    test.setTimeout(150_000);
    const admin = await owner();
    const { id, email } = await account(admin, "phone");
    try {
      await page.setViewportSize({ width, height: width < 700 ? 800 : 900 });
      const w = watch(page, { expect401: true, expectStatus: [403] });
      await signIn(page, email);
      await quietGuides(page.request);
      await consents(page);
      await expect(page).toHaveURL(/\/welcome$/);
      const team = await todaysTeam(page.request);
      await page.getByTestId("fav-search").fill(team.name.slice(0, 5));
      const status = page.getByTestId("fav-status");
      await expect(status).not.toHaveText("");
      await expect(page.getByTestId("fav-team").first()).toBeVisible();
      const gap = await page.evaluate(() => {
        const field = document.querySelector('[data-testid="fav-search"]')?.getBoundingClientRect();
        const first = document
          .querySelector('[data-testid="fav-results"]')
          ?.firstElementChild?.getBoundingClientRect();
        return field && first ? first.top - field.bottom : null;
      });
      expect(gap, "the first result block is under the field").not.toBeNull();
      expect(gap ?? 99, "less than 24 px from the field").toBeLessThan(24);
      const order = await page.evaluate(() => {
        const results = document.querySelector('[data-testid="fav-results"]');
        const markets = document.querySelector('[data-testid="fav-markets"]');
        return results && markets
          ? Boolean(results.compareDocumentPosition(markets) & Node.DOCUMENT_POSITION_FOLLOWING)
          : null;
      });
      expect(order, "the markets block comes after the results").toBe(true);
      // axe measures what is on the screen: the markets block is brought to the middle, clear of the sticky save bar
      await page
        .getByTestId("fav-markets")
        .evaluate((el) => el.scrollIntoView({ block: "center" }));
      const axe = await new AxeBuilder({ page })
        .withTags(WCAG)
        .include('[data-testid="welcome"]')
        .analyze();
      expect(
        axe.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`),
      ).toEqual([]);
      await assertClean(page, w);
    } finally {
      await remove(admin, id, email);
      await admin.dispose();
    }
  });
}

test("the guide of Picks, a match, the parlays and Mis picks: once on the first visit, skipped with Escape, never again, and «?» brings it back", async ({
  page,
}) => {
  test.setTimeout(240_000);
  const admin = await owner();
  const { id, email } = await account(admin, "guides");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    const team = await todaysTeam(page.request);
    // with nothing kept, Mis picks explains itself: no guide, and no «?» that would answer nothing (UX-512)
    await page.goto("/my-picks");
    await expect(page.getByTestId("mine-nothing")).toBeVisible();
    await settle(page);
    await expect(page.getByTestId("guide-card")).toHaveCount(0);
    await expect(page.getByTestId("guide-help")).toHaveCount(0);
    await keepAPick(page.request, team.fixture);
    const pages: Array<[string, string]> = [
      ["/picks", "picks"],
      [`/matches/${team.fixture}`, "match"],
      ["/parlays", "parlays"],
      ["/my-picks", "my_picks"],
    ];
    for (const [path, guide] of pages) {
      await page.goto(path);
      const card = page.getByTestId("guide-card");
      await expect(card, `${path}: first visit`).toHaveAttribute("data-guide-key", guide);
      await page.keyboard.press("Escape");
      await expect(card).toHaveCount(0);
      await settle(page);
      await page.reload();
      await settle(page);
      await expect(page.getByTestId("guide-card"), `${path}: never again`).toHaveCount(0);
      await page.getByTestId("guide-help").click();
      await expect(page.getByTestId("guide-card"), `${path}: «?»`).toHaveAttribute(
        "data-guide-key",
        guide,
      );
      await page.keyboard.press("Escape");
    }
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the welcome tour from Ayuda > Recorridos: starts, goes through its steps, finishes and is remembered", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "tour");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    await page.goto("/help");
    await page.getByTestId("guides-panel").locator("summary").click();
    await page.getByTestId("guide-open-general").click();
    await expect(page).toHaveURL(/\/home$/);
    const card = page.getByTestId("guide-card");
    await expect(card).toBeVisible();
    // the welcome card, then the steps of the tour: Siguiente on each, Finalizar on the last
    await card.getByTestId("guide-start").click();
    for (let i = 0; i < 8 && (await card.count()) > 0; i++) {
      await expect(card).toContainText(t.guides.progress.split("{")[0] ?? "");
      const finish = card.getByTestId("guide-finish");
      if (await finish.count()) {
        await finish.click();
        break;
      }
      await card.getByTestId("guide-next").click();
    }
    await expect(card).toHaveCount(0);
    await settle(page);
    const me = await (await page.request.get("/api/v1/auth/me")).json();
    expect(JSON.stringify(me)).toContain('"guide":"general"');
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the welcome tour comes up by itself once, on a phone above the tab bar; Escape skips it for good", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "tourauto");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await page.setViewportSize({ width: 390, height: 780 });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    await page.goto("/home");
    const card = page.getByTestId("guide-card");
    await expect(card).toBeVisible();
    const box = await card.boundingBox();
    // the open card is modal, so the page behind it is aria-hidden: find the bar by its label, not by its role
    const bar = await page
      .locator(`nav[aria-label="${t.nav.mainNavigation}"]`)
      .last()
      .boundingBox();
    expect(box && bar && box.y + box.height <= bar.y).toBe(true);
    await page.keyboard.press("Escape");
    await expect(card).toHaveCount(0);
    await settle(page);
    await page.reload();
    await settle(page);
    await expect(page.getByTestId("guide-card")).toHaveCount(0);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the guide of Perfil is owed: no Saltar and no cross, Escape pauses it, it goes on from the same step and is done once", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const admin = await owner();
  const { id, email } = await account(admin, "profileguide");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await skipWelcome(page.request, { guides: "keep" });
    await consents(page);
    await page.goto("/profile");
    const card = page.getByTestId("guide-card");
    await expect(card).toHaveAttribute("data-guide-key", "profile");
    await expect(card).toContainText(/1\D+4/);
    await expect(card.getByTestId("guide-skip")).toHaveCount(0);
    await expect(card.getByRole("button", { name: /cerrar|close/i })).toHaveCount(0);
    await card.getByTestId("guide-next").click();
    await expect(card).toContainText(/2\D+4/);
    // Escape pauses it: the next entry to Perfil goes on from step 2
    await page.keyboard.press("Escape");
    await expect(card).toHaveCount(0);
    await settle(page);
    await page.reload();
    await expect(page.getByTestId("guide-card")).toContainText(/2\D+4/);
    for (let i = 0; i < 6 && (await card.count()) > 0; i++) {
      const finish = card.getByTestId("guide-finish");
      if (await finish.count()) {
        await finish.click();
        break;
      }
      await card.getByTestId("guide-next").click();
    }
    await expect(card).toHaveCount(0);
    await settle(page);
    await page.reload();
    await settle(page);
    await expect(page.getByTestId("guide-card")).toHaveCount(0);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the star in a match's header follows the team, and Inicio says why its match is there", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "star");
  try {
    const w = watch(page, { expect401: true, expectStatus: [403] });
    await signIn(page, email);
    await skipWelcome(page.request);
    await consents(page);
    const team = await todaysTeam(page.request);
    await page.goto(`/matches/${team.fixture}`);
    const star = page.locator(`[data-testid="follow-star"][data-team="${team.id}"]`);
    await expect(star).toHaveAttribute("aria-pressed", "false");
    await expect(star).toHaveAttribute("aria-label", o.follow.add.replace("{team}", team.name));
    await star.click();
    await expect(star).toHaveAttribute("aria-pressed", "true");
    await page.goto("/home");
    const block = page.getByTestId("home-today");
    await expect(block.locator("h2")).toHaveText(t.home.today.title);
    const row = block.locator(`[data-testid="today-row"][data-fixture="${team.fixture}"]`);
    await expect(row.getByTestId("today-why")).toHaveText(
      t.home.today.whyTeam.replace("{team}", team.name),
    );
    // and back: unfollowed from the same star
    await page.goto(`/matches/${team.fixture}`);
    await star.click();
    await expect(star).toHaveAttribute("aria-pressed", "false");
    await settle(page);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});

test("the markets a reader reads are chosen in their profile, kept by a save that leaves them out, and refused when PrediGol does not read them", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const admin = await owner();
  const { id, email } = await account(admin, "markets");
  const put = (data: unknown) =>
    page.request.fetch("/api/v1/me/favorites", {
      method: "PUT",
      headers: { "x-requested-with": "predigol", "content-type": "application/json" },
      data,
    });
  try {
    const w = watch(page, { expect401: true, expectStatus: [403, 422] });
    await signIn(page, email);
    await skipWelcome(page.request);
    await consents(page);
    // decision 7: «Tu fútbol» is a screen of the profile
    await page.goto("/profile/football");
    await page.getByTestId("football-edit").click();
    const market = page.getByTestId("fav-market").filter({ hasText: t.markets.name.BTTS });
    await expect(market).toHaveAttribute("aria-pressed", "false");
    await market.click();
    await expect(market).toHaveAttribute("aria-pressed", "true");
    await expect(
      page.getByTestId("fav-chosen").locator('[data-testid="fav-chip"][data-kind="market"]'),
    ).toHaveCount(1);
    await page.getByTestId("football-save").click();
    await expect(page.getByTestId("football-saved")).toBeVisible();
    const saved = await getJson<{ markets: string[]; max_markets: number; players: unknown[] }>(
      page.request,
      "/api/v1/me/favorites",
    );
    expect(saved.body.markets).toEqual(["BTTS"]);
    expect(saved.body.max_markets, "the seven markets PrediGol reads").toBe(7);
    expect(saved.body.players).toEqual([]);
    // a page from before leaves the markets out of its save: they stay
    expect((await put({ leagues: [], teams: [] })).status()).toBe(200);
    const kept = await getJson<{ markets: string[] }>(page.request, "/api/v1/me/favorites");
    expect(kept.body.markets).toEqual(["BTTS"]);
    // a market alone is a choice (closing plan 3.2; UX-506): nothing asks them to choose, the pick of theirs says so on its own card,
    // and the suggested leagues are never told as «tus partidos»
    await page.goto("/home");
    await expect(page.getByTestId("home-results")).toBeVisible();
    await expect(page.getByTestId("home-today")).toHaveCount(0);
    await expect(page.getByTestId("choose-prompt")).toHaveCount(0);
    // a market PrediGol does not read, and an amount: never
    expect((await put({ leagues: [], teams: [], markets: ["CS"] })).status()).toBe(422);
    expect((await put({ leagues: [], teams: [], stake: 10 })).status()).toBe(422);
    // an empty list clears them
    expect((await put({ leagues: [], teams: [], markets: [] })).status()).toBe(200);
    const cleared = await getJson<{ markets: string[] }>(page.request, "/api/v1/me/favorites");
    expect(cleared.body.markets).toEqual([]);
    // nothing chosen again: asked for, once
    await page.goto("/home");
    await expect(asksForTheirTeam(page)).toHaveCount(1);
    await expect(page.getByTestId("home-today")).toHaveCount(0);
    await settle(page);
    await assertClean(page, w);
  } finally {
    await remove(admin, id, email);
    await admin.dispose();
  }
});
