/**
 * The USER experience, in Spanish (project user-es) and in English (user-en): every
 * destination opens cleanly in the account's language, the day's picks and parlays are the
 * recorded ones (only ever qualified, or honestly empty), a user keeps their own picks and
 * parlays and sees how they went, and nothing of the Admin Console shows.
 */
import { expect, test, type Page } from "@playwright/test";
import {
  L,
  asksForTheirTeam,
  assertClean,
  barFlags,
  getJson,
  keepHomeWin,
  note,
  sendJson,
  settle,
  watch,
  type Lang,
  type Watch,
} from "./support";

interface ParlayRecordBody {
  status: string;
  legs: unknown[];
}
interface BoardBody {
  day: string;
  evaluation_mode: boolean;
  set: { items: Array<{ rank: number; match: { kickoff_at: string } }> } | null;
  daily_parlay: ParlayRecordBody | null;
  multiday_parlay: ParlayRecordBody | null;
  reason: string | null;
}
interface PricedFixture {
  fixture_id: number;
  kickoff_at: string;
  home: { id: number; name: string };
  away: { id: number; name: string };
}

function lang(): Lang {
  return (test.info().project.metadata["lang"] as Lang | undefined) ?? "es";
}

async function open(page: Page, w: Watch, path: string): Promise<void> {
  await page.goto(path);
  await settle(page);
  await assertClean(page, w);
}

test("navigation is the product's five destinations, in the account's language", async ({
  page,
}) => {
  // Plan UX, A15: Inicio, Partidos, Picks, Mis picks and «Más» (Parlays, Cuotas, Ayuda, Perfil, Glosario and, once it
  // is open to readers, Transparencia) - at a desk the same groups as the phone's bar. With the unified plan's bars
  // (FBI_NAV_V2, decisions D-01 and D-02): Inicio, Partidos, Noticias, Picks, Equipos from 1024 px, Mis picks and Parlays
  // from 1280 px, Cuotas from 1600 px.
  const w = watch(page);
  const t = L[lang()];
  await open(page, w, "/home");
  const nav = page.getByRole("navigation", { name: t.nav.mainNavigation }).first();
  const { v2, profiles } = await barFlags(page);
  const always = v2
    ? (["home", "matches", "news", "picks", ...(profiles ? (["teams"] as const) : [])] as const)
    : (["home", "matches", "picks", "myPicks"] as const);
  for (const key of always) {
    await expect(nav.getByRole("link", { name: t.nav[key], exact: true })).toBeVisible();
  }
  await expect(nav.getByRole("link", { name: t.nav.live, exact: true })).toHaveCount(0);
  // Plan maestro UX/UI 2026, sheet S5: from 1280 px Parlays and Cuotas are pills of the bar too, and leave the menu there;
  // under it they are rows of «Más», as on the phone
  const width = page.viewportSize()?.width ?? 0;
  const pills: Array<["parlays" | "odds" | "myPicks", number]> = v2
    ? [
        ["myPicks", 1280],
        ["parlays", 1280],
        ["odds", 1600],
      ]
    : [
        ["parlays", 1280],
        ["odds", 1280],
      ];
  for (const [key, from] of pills) {
    const pill = nav.getByRole("link", { name: t.nav[key], exact: true });
    if (width >= from) await expect(pill).toBeVisible();
    else await expect(pill).toBeHidden();
  }
  await nav.getByTestId("nav-more").click();
  const menu = page.getByTestId("nav-more-menu");
  for (const key of ["help", "profile", "glossary"] as const) {
    await expect(menu.getByRole("menuitem", { name: new RegExp(`^${t.nav[key]}`) })).toBeVisible();
  }
  for (const [key, from] of pills) {
    const row = menu.getByRole("menuitem", { name: new RegExp(`^${t.nav[key]}`) });
    if (width >= from) await expect(row).toBeHidden();
    else await expect(row).toBeVisible();
  }
  await page.keyboard.press("Escape");
  await expect(menu).toHaveCount(0);
  // nothing of the Admin Console
  await expect(page.getByText(t.admin.groups.intelligence, { exact: true })).toHaveCount(0);
  await expect(page.getByTestId("shadow-toggle")).toHaveCount(0);
  await page.getByTestId("account-menu").click();
  await expect(page.getByTestId("go-admin")).toHaveCount(0);
});

/** A recorded parlay on screen says what the record says: its selections and how it is going. */
async function expectParlay(card: ReturnType<Page["getByTestId"]>, record: ParlayRecordBody) {
  await expect(card.getByTestId("parlay-leg")).toHaveCount(record.legs.length);
  await expect(card.getByTestId("parlay-status")).toHaveAttribute("data-status", record.status);
}

interface TodayBody {
  day: string;
  matches: {
    data: Array<{
      fixture_id: number;
      kickoff_at: string;
      suggested: boolean;
      has_reading: boolean;
      status_group: string;
      forecast: { outcome: string; probability: string; calibrated: boolean } | null;
    }>;
  };
  no_pick: { data: { state: string; stage: string | null; reason: string | null } };
}

const VETOED: Record<Lang, RegExp> = {
  es: /\b(valor|seguro|segura|fijo|fija|garantizad[oa]s?|apuesta)\b/i,
  en: /\b(value|sure|guaranteed|lock|bet)\b/i,
};

interface NewsItemBody {
  id: string;
  status: string;
  kind: string;
  /** The type of a piece of news that is not about who plays, and whom it names (UX-496). */
  news_type?: string | null;
  person?: string | null;
  player?: string | null;
  team?: { side: "home" | "away" } | null;
  headline_es?: string | null;
  headline_en?: string | null;
  claims: Array<{
    text: string | null;
    text_en?: string | null;
    assertion: string;
    sources: Array<{ name: string; url: string | null }>;
  }>;
}
interface NewsBody {
  status: string;
  data: { items: NewsItemBody[] } | null;
}
interface HomeBody {
  relevant?: { data: unknown[] };
  live: { data: unknown[] };
}
interface TodayNewsBody {
  items: Array<{
    match: { fixture_id: number; kickoff_at: string; status_group: string };
    item: NewsItemBody;
  }>;
}

test("Home: the day's picks or why there are none, the parlay, what is live, the next matches, the news and the results", async ({
  page,
}) => {
  // Plan UX, A9 (section 24) and UX-506: with or without picks, Inicio says what there is today - in that order, each thing once.
  const w = watch(page);
  const t = L[lang()];
  const { status, body } = await getJson<{ data: BoardBody }>(page.request, "/api/v1/daily");
  expect(status).toBe(200);
  expect(body.data.evaluation_mode, "a USER never gets the evaluation records").toBe(false);
  const today = await getJson<{ data: TodayBody }>(page.request, "/api/v1/today");
  expect(today.status).toBe(200);
  await open(page, w, "/home");
  await expect(page.getByTestId("home-date")).toBeVisible();

  // with no favourites nothing says «tuyo»: one thing, and only one, asks for their team
  await expect(page.getByTestId("home-today")).toHaveCount(0);
  await expect(asksForTheirTeam(page)).toHaveCount(1);

  // 1 · El día en PrediGol: how many picks and their cards, or - once, in the hero - why there are none
  const hero = page.getByTestId("home-hero");
  await expect(hero).toBeVisible();
  const items = body.data.set?.items ?? [];
  if (items.length > 0) {
    await expect(hero).toHaveAttribute("data-state", "picks");
    await expect(hero).toHaveAttribute("data-picks", String(items.length));
    await expect(page.getByTestId("daily-set").getByTestId("daily-item")).toHaveCount(items.length);
  } else {
    const reason = today.body.data.no_pick.data;
    const state =
      reason.state === "reviewing"
        ? "reviewing"
        : reason.reason === "no_matches"
          ? "noMatches"
          : "none";
    // it opens with a match, when one has its forecast, and that there are no picks is its last line (UX-618)
    if ((await hero.getAttribute("data-state")) === "match") {
      await expect(hero.getByTestId("home-hero-picks")).toContainText(
        state === "reviewing" ? t.picks.forecasts.reviewing : t.picks.forecasts.noPicks,
      );
    } else {
      await expect(hero).toHaveAttribute("data-state", state);
      await expect(hero.getByTestId("home-hero-title")).toHaveText(t.home.hero[state]);
    }
    await expect(page.getByTestId("daily-set")).toHaveCount(0);
    expect(await hero.innerText(), "an empty day promises nothing").not.toMatch(VETOED[lang()]);
    note(
      test.info(),
      `no pick today (${reason.state}, ${reason.reason ?? "-"}): the honest empty state was checked`,
    );
  }
  const built = (p: ParlayRecordBody | null) => Boolean(p && p.legs.length > 0);
  if (!built(body.data.daily_parlay) && !built(body.data.multiday_parlay)) {
    // a day without parlays is not a block: what they are lives in Parlays
    await expect(page.locator('[data-testid^="home-parlay"]')).toHaveCount(0);
  } else {
    // láminas I01/I06/I07: one compact parlay, the day's (the multi-day one only when it is the only one built)
    const kind = built(body.data.daily_parlay) ? "daily" : "multiday";
    const shown = kind === "daily" ? body.data.daily_parlay : body.data.multiday_parlay;
    await expect(page.getByTestId(`home-parlay-${kind}`).getByTestId("compact-leg")).toHaveCount(
      shown!.legs.length,
    );
  }

  // what is in play, only when something is (Mejores cuotas left Inicio, plan Inicio 2.1), and the results at the end
  const board = await getJson<{ data: HomeBody }>(page.request, "/api/v1/home");
  const inPlay = [...(board.body.data.relevant?.data ?? []), ...board.body.data.live.data].length;
  const liveNow = page.getByTestId("home-live");
  if (inPlay > 0)
    await expect(liveNow.getByRole("heading", { name: t.home.live.title })).toBeVisible();
  else await expect(liveNow).toHaveCount(0);
  const results = page.getByTestId("home-results");
  await expect(results.getByRole("heading", { name: t.home.results.title })).toBeVisible();
  await expect(
    results.getByTestId("results-list").or(results.getByTestId("results-empty")),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Mejores cuotas" })).toHaveCount(0);
  // Noticias (plan de Inicio, 3.3): a summary of three at most - confirmed or probable, and one labelled rumour at most
  const news = await getJson<{ status: string; data: TodayNewsBody | null }>(
    page.request,
    "/api/v1/today/news",
  );
  expect(news.status).toBe(200);
  const todays = news.body.data?.items ?? [];
  expect(todays.length).toBeLessThanOrEqual(3);
  expect(todays.filter((i) => i.item.status === "RUMOR").length).toBeLessThanOrEqual(1);
  const block4 = page.getByTestId("home-news");
  if (news.body.status === "ok" && todays.length > 0) {
    await expect(block4.getByRole("heading", { name: t.home.news.title })).toBeVisible();
    // each one: its status, its match, its headline and one sentence
    const rows = block4.getByTestId("home-news-list").locator(":scope > li");
    await expect(rows).toHaveCount(todays.length);
    const statuses = rows.getByTestId("news-status");
    await expect(statuses).toHaveCount(todays.length);
    for (const status of await statuses.evaluateAll((els) =>
      els.map((e) => e.getAttribute("data-status")),
    )) {
      expect(
        ["CONFIRMED", "PROBABLE", "RUMOR"],
        "Inicio shows what is confirmed or probable, and one rumour at most - labelled",
      ).toContain(status);
    }
    await expect(block4.getByTestId("home-news-row").first()).toHaveAttribute(
      "href",
      /\/matches\/\d+#news$/,
    );
  } else {
    await expect(block4).toHaveCount(0);
    note(
      test.info(),
      "no confirmed or probable news of today's suggested matches: the block stays out",
    );
  }
  // the blocks, in the order of the page: at a desk they are two columns (sheet I06), the main one first
  const ORDER = [
    "home-hero",
    "daily-set",
    "home-live",
    "home-upcoming",
    "home-news",
    "home-results",
  ];
  const order = await page.$$eval(ORDER.map((x) => `[data-testid="${x}"]`).join(", "), (els) =>
    els.map((e) => e.getAttribute("data-testid") ?? ""),
  );
  expect(order).toEqual(ORDER.filter((x) => order.includes(x)));
  expect(order).toEqual(expect.arrayContaining(["home-hero", "home-results"]));
  // and no match is said twice: in play, to come and over
  const said = await page.$$eval(
    '[data-testid="live-list"] [data-fixture], [data-testid="upcoming-list"] [data-fixture], [data-testid="results-list"] [data-fixture]',
    (els) => els.map((e) => e.getAttribute("data-fixture")),
  );
  expect(new Set(said).size, "every match once").toBe(said.length);
  await assertClean(page, w);
});

test("Picks: the day's recorded picks (kept after kick-off) and the qualified list, never research vocabulary", async ({
  page,
}) => {
  const w = watch(page);
  const t = L[lang()];
  const { body } = await getJson<{ data: BoardBody }>(page.request, "/api/v1/daily");
  await open(page, w, "/picks");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.nav.picks);
  const items = body.data.set?.items ?? [];
  // láminas K01/K08: the page's set is titled by its day, today's first
  if (items.length > 0)
    await expect(page.getByRole("heading", { name: t.records.daily.titleToday })).toBeVisible();
  await expect(page.getByTestId("daily-item")).toHaveCount(items.length);
  if (items.length === 0) {
    // plan UX, A9: today's empty set says why, as Inicio does - in one line, with the day's forecasts under it, or that there are none (UX-617)
    await expect(page.getByTestId("no-pick")).toBeVisible();
    await expect(page.getByRole("region", { name: t.picks.forecasts.title })).toBeVisible();
  }
  const started = items.filter((i) => Date.parse(i.match.kickoff_at) <= Date.now()).length;
  if (started > 0)
    note(test.info(), `${started} of today's picks have kicked off and are still shown`);
  const text = await page.locator("main").innerText();
  for (const word of ["shadow", "candidate", "rejected", "decision rule", "payload"]) {
    expect(text.toLowerCase(), `"${word}" on the user's Picks page`).not.toContain(word);
  }
});

test("Parlays: PrediGol's own as recorded, or why there is none; one's own, the builder and how they are chosen", async ({
  page,
}) => {
  const w = watch(page);
  const t = L[lang()];
  const { body } = await getJson<{ data: BoardBody }>(page.request, "/api/v1/daily");
  await open(page, w, "/parlays");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.nav.parlays);
  const built = (["daily", "multiday"] as const).flatMap((kind) => {
    const record = kind === "daily" ? body.data.daily_parlay : body.data.multiday_parlay;
    return record && record.legs.length > 0 ? [{ kind, record }] : [];
  });
  // the switch is there only while both are (UX-513): one alone is shown as it is, and with none a line says why
  await expect(page.getByTestId("parlay-kind")).toHaveCount(built.length > 1 ? 1 : 0);
  for (const { kind, record } of built) {
    if (built.length > 1) await page.getByTestId(`parlay-kind-${kind}`).click();
    await expectParlay(page.getByTestId(`parlay-record-${kind}`), record);
  }
  if (built.length === 0)
    await expect(
      page.getByTestId("parlays-cards").getByTestId(/^parlay-(none|building)$/),
    ).toBeVisible();
  // one's own is always there, with what a parlay risks in view
  await expect(page.getByTestId("parlays-arma")).toBeVisible();
  await expect(page.getByTestId("parlays-risk")).toBeVisible();
  // the builder opens when there is something to build with; when there is not, it says so and opens nothing
  const door = page.getByTestId(/^parlay-builder-(open|none)$/);
  await expect(page.getByTestId("builder-available")).toBeVisible();
  if ((await door.getAttribute("data-testid")) === "parlay-builder-open") {
    await door.click();
    const sheet = page.getByTestId("parlay-builder-sheet");
    await sheet.getByTestId("builder-build").click();
    await expect(sheet.getByTestId("builder-result")).toBeVisible();
    await assertClean(page, w);
    await page.keyboard.press("Escape");
    await expect(sheet).toHaveCount(0);
  } else {
    note(test.info(), `nothing to build with: ${await door.getAttribute("data-reason")}`);
  }
  await page.getByTestId("parlays-how").locator("summary").click();
  await expect(page.getByText(t.parlays.how.picks)).toBeVisible();
  await expect(page.getByText(t.parlays.how.none)).toBeVisible();
  // the ones of the last days, and the reader's own only as a way to Mis picks
  await page.getByTestId("parlays-history-link").click();
  await expect(page.getByTestId("parlays-history")).toBeVisible();
  await expect(page.getByTestId("parlays-history-mine")).toHaveAttribute("href", "/my-picks");
  await expect(page.getByTestId("parlays-history").getByTestId("open-records")).toHaveCount(0);
  await assertClean(page, w);
});

/** Upcoming matches with pre-match prices, far enough from kick-off for a test to finish. */
async function pricedFixtures(page: Page, count: number): Promise<PricedFixture[]> {
  const { body } = await getJson<{ data: { rows: PricedFixture[] } }>(
    page.request,
    "/api/v1/odds/board?market=result.1x2&hours=72&limit=50",
  );
  const soon = Date.now() + 30 * 60_000;
  const out: PricedFixture[] = [];
  const teams = new Set<number>();
  for (const f of body.data.rows) {
    if (Date.parse(f.kickoff_at) < soon || teams.has(f.home.id) || teams.has(f.away.id)) continue;
    out.push(f);
    teams.add(f.home.id);
    teams.add(f.away.id);
    if (out.length === count) break;
  }
  return out;
}

/** This account's open saved picks and parlays on these matches, removed: a clean slate. */
async function clearMine(page: Page, fixtureIds: number[]): Promise<void> {
  const picks = await getJson<{
    data: Array<{ id: number; status: string; match: { fixture_id: number } }>;
  }>(page.request, "/api/v1/me/picks?status=open");
  for (const p of picks.body.data) {
    if (fixtureIds.includes(p.match.fixture_id)) {
      await sendJson(page.request, "DELETE", `/api/v1/me/picks/${p.id}`);
    }
  }
}

/**
 * Open a match's markets and return its first price (the home win). Every price is chosen the Cuotas way
 * (REVIEW points 6 and 18): a tap toggles it in "Mi parlay", the bookmark beside it saves it.
 */
async function firstPrice(page: Page, w: Watch, fixtureId: number) {
  const t = L[lang()];
  await open(page, w, `/matches/${fixtureId}`);
  await page.getByRole("tab", { name: t.match.tabs.markets }).click();
  await settle(page);
  const price = page.getByTestId("selectable-price").first();
  await expect(price).toBeVisible();
  return price;
}

// One account's own records: these three run one after another, so a parlay saved by one is
// never half-counted by another.
test.describe.serial("a user's own records", () => {
  test("My picks: a price saved from a match is kept with my own price, and can be removed before kick-off", async ({
    page,
  }) => {
    const w = watch(page);
    const t = L[lang()];
    const [fixture] = await pricedFixtures(page, 1);
    if (!fixture) {
      note(test.info(), "no upcoming match with a 1X2 price in the next 72 h");
      return;
    }
    await clearMine(page, [fixture.fixture_id]);
    const price = await firstPrice(page, w, fixture.fixture_id);
    await keepHomeWin(page, price);

    await open(page, w, "/my-picks");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.records.mine.title);
    // By the match, not by a team's name: the account's settled history can hold the same team (Brighton in
    // "Junior – Brighton"), which a removal never clears.
    const mine = page.locator(
      `[data-testid="saved-pick"][data-fixture-id="${fixture.fixture_id}"]`,
    );
    const row = mine.first();
    await expect(row).toBeVisible();
    // UX-512: it is among the ones still to play, and says no label for what everything there is: his, and pending
    await expect(page.getByTestId("open-records")).toContainText(t.records.mine.open.title);
    await expect(page.getByTestId("open-picks").locator(row)).toHaveCount(1);
    await expect(row).toHaveAttribute("data-status", "PENDING");
    await expect(row.getByTestId("origin-predigol")).toHaveCount(0);
    await expect(row.getByTestId("result-badge")).toHaveCount(0);

    await row.getByTestId("saved-pick-odds").click();
    await row.getByTestId("user-odds-input").fill(lang() === "es" ? "2,35" : "2.35");
    await row.getByTestId("user-odds-save").click();
    // the odds that count are now his
    await expect(row.getByTestId("saved-pick-user-odds")).toBeVisible();
    await expect(row.getByTestId("saved-pick-price")).toHaveText(lang() === "es" ? "2,35" : "2.35");

    // Removing asks first: cancel keeps the pick, confirm removes it.
    await row.getByTestId("saved-pick-remove").click();
    await expect(page.getByTestId("confirm-remove-pick")).toBeVisible();
    await page.getByTestId("confirm-remove-pick-cancel").click();
    await expect(row).toBeVisible();
    await row.getByTestId("saved-pick-remove").click();
    await page.getByTestId("confirm-remove-pick-ok").click();
    await expect(mine).toHaveCount(0);
    await assertClean(page, w);
  });

  test("My parlay: two matches added from their prices, checked by the server, saved, then deleted", async ({
    page,
  }) => {
    const w = watch(page);
    const t = L[lang()];
    const fixtures = await pricedFixtures(page, 2);
    if (fixtures.length < 2) {
      note(test.info(), "fewer than two upcoming matches with a 1X2 price and distinct teams");
      return;
    }
    for (const f of fixtures) {
      const price = await firstPrice(page, w, f.fixture_id);
      await price.getByTestId("odds-add-to-parlay").click();
      await expect(price.getByTestId("odds-add-to-parlay")).toHaveAttribute("aria-pressed", "true");
    }
    await page.getByTestId("slip-open").click();
    const sheet = page.getByTestId("slip-sheet");
    await expect(sheet.getByTestId("slip-leg")).toHaveCount(2);
    // Plan UX, A1 (F53): a leg taken out can be put back, as it was, for five seconds.
    await sheet.getByTestId("slip-remove").first().click();
    await expect(sheet.getByTestId("slip-leg")).toHaveCount(1);
    await sheet.getByTestId("slip-undo-button").click();
    await expect(sheet.getByTestId("slip-leg")).toHaveCount(2);
    await expect(sheet.getByTestId("slip-undo")).toHaveCount(0);
    await expect(sheet.getByTestId("slip-save")).toBeEnabled();
    await expect(sheet.getByTestId("slip-error")).toHaveCount(0);
    const name = `E2E ${lang()} ${Date.now()}`;
    await sheet.getByTestId("slip-name").fill(name);
    await sheet.getByTestId("slip-save").click();
    await expect(sheet).toHaveCount(0);
    await expect(page.getByTestId("slip-open")).toHaveCount(0);

    await open(page, w, "/my-picks");
    const card = page
      .getByTestId("open-parlays")
      .getByTestId("my-parlay")
      .filter({ hasText: name });
    await expect(card).toBeVisible();
    await expect(card).toHaveAttribute("data-status", "READY");
    await expect(card.getByTestId("my-parlay-going")).toContainText(
      t.records.mine.open.starts.split("{when}")[0]!.trim(),
    );
    // a selection opens its match, and the way back is to the same parlay (UX-490)
    const first = card.getByTestId("my-parlay-match").first();
    const to = await first.getAttribute("href");
    expect(fixtures.map((f) => `/matches/${f.fixture_id}`)).toContain(to);
    await first.click();
    await expect(page).toHaveURL(new RegExp(`${to}$`));
    await expect(page.locator("[data-guide=match-header]")).toBeVisible();
    await page.goBack();
    await expect(card).toBeVisible();
    await card.getByTestId("my-parlay-remove").click();
    await page.getByTestId("confirm-remove-parlay-ok").click();
    await expect(page.getByTestId("my-parlay").filter({ hasText: name })).toHaveCount(0);
    await assertClean(page, w);
  });

  test("How you are doing: 7 days, 30 days and everything, as the API counts them; PrediGol's own in a line", async ({
    page,
  }) => {
    const w = watch(page);
    const t = L[lang()];
    await open(page, w, "/my-picks");
    if ((await page.getByTestId("mine-nothing").count()) > 0) {
      note(test.info(), "this account has kept nothing: the page says what it is for");
      return;
    }
    const fmt = new Intl.NumberFormat(lang() === "es" ? "es-ES" : "en-GB");
    for (const period of ["7d", "30d", "all"] as const) {
      await page.getByTestId(`history-period-${period}`).click();
      await settle(page);
      const { body } = await getJson<{ data: { groups: Record<string, Group> } }>(
        page.request,
        `/api/v1/me/history?period=${period}`,
      );
      const groups = body.data.groups;
      for (const group of ["my_parlays", "my_picks"]) {
        const g = groups[group]!;
        const record = page.getByTestId(`history-${group}-record`);
        // a kind with nothing over in those days is not drawn at zero
        if (g.total - g.pending === 0) {
          await expect(record).toHaveCount(0);
          continue;
        }
        const decided = g.won + g.lost;
        await expect(record).toHaveText(
          (decided === 1 ? t.records.mine.how.won_one : t.records.mine.how.won_other)
            .replace("{won}", fmt.format(g.won))
            .replace("{total}", fmt.format(decided)),
        );
      }
      const ours = groups["predigol_picks"]!;
      const decided = ours.won + ours.lost;
      if (decided > 0)
        await expect(page.getByTestId("history-ours")).toContainText(
          t.records.mine.how.ours.picks
            .replace("{won}", fmt.format(ours.won))
            .replace("{total}", fmt.format(decided)),
        );
    }
    await assertClean(page, w);
  });
});

/** A group of GET /me/history. */
interface Group {
  total: number;
  pending: number;
  won: number;
  lost: number;
  profit_units: string | null;
}

test("One figure: over 30 days and over everything, the charts day by day end where «Cómo vas» says", async ({
  page,
}) => {
  // Plan UX, A1 (F53, F54): the recap counted its own return over the first 500 picks, with another formula and another window. Now the
  // charts read every record over the same days, and their total is the group's own units.
  const w = watch(page);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open(page, w, "/my-picks");
  let seen = 0;
  for (const period of ["30d", "all"] as const) {
    const { body } = await getJson<{
      data: { groups: { my_picks: Group }; min_sample: number };
    }>(page.request, `/api/v1/me/history?period=${period}`);
    const g = body.data.groups.my_picks;
    if (g.profit_units === null) {
      note(test.info(), `fewer settled picks than the sample asks for in the period ${period}`);
      continue;
    }
    seen++;
    await page.getByTestId(`history-period-${period}`).click();
    await settle(page);
    const group = page.getByTestId("history-my_picks");
    // the units, as the reader's language writes them: «+9,02 unidades» → «+9,02»
    const units = (await group.getByTestId("history-my_picks-profit").innerText())
      .trim()
      .split(/\s/)[0]!;
    await group.getByTestId("history-my_picks-days").locator("summary").click();
    await expect(group.getByTestId("recap-odds")).toBeVisible();
    // the chart says in words where its line ends
    await expect(group.getByTestId("history-my_picks-days")).toContainText(units);
  }
  if (seen === 0) note(test.info(), "no period of this account reaches the sample");
  await assertClean(page, w);
});

test("the global search: the magnifier only while FBI_SEARCH is on; «/» opens it, Esc closes it", async ({
  page,
}) => {
  const w = watch(page);
  const { body: me } = await getJson<{ search?: boolean }>(page.request, "/api/v1/auth/me");
  await open(page, w, "/home");
  if (me?.search !== true) {
    await expect(page.getByTestId("search-open")).toHaveCount(0);
    return;
  }
  await page.keyboard.press("/");
  await expect(page.getByTestId("reader-search")).toBeVisible();
  await page.getByTestId("reader-search-input").fill("zzqxw");
  await expect(page.getByTestId("search-empty")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("reader-search")).toHaveCount(0);
  await assertClean(page, w);
});

test("Odds: one list for every market, a match opens all of its prices, and each has its address", async ({
  page,
}) => {
  const w = watch(page);
  const t = L[lang()];
  await open(page, w, "/odds");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.nav.odds);
  await expect(page.getByTestId("odds-page")).toBeVisible();
  // the first day that has prices
  for (const day of ["today", "tomorrow", "day_after"]) {
    await page.getByTestId(`odds-day-${day}`).click();
    await settle(page);
    if ((await page.getByTestId("odds-row").count()) > 0) break;
  }
  if ((await page.getByTestId("odds-row").count()) === 0) {
    note(test.info(), "no match with prices in three days");
    await assertClean(page, w);
    return;
  }
  // a match opens every price it has, over the list
  await page.getByTestId("odds-match").first().click();
  const sheet = page.getByTestId("odds-match-sheet");
  await expect(sheet.getByTestId("odds-match-market").first()).toBeVisible();
  const compare = sheet.getByTestId("odds-compare-open");
  // a match with one bookmaker has nothing to compare
  if ((await compare.count()) === 0) note(test.info(), "one bookmaker per match");
  else {
    await compare.first().click();
    await expect(sheet.getByTestId("odds-compare-row").first()).toBeVisible();
  }
  await settle(page);
  await assertClean(page, w);
  await sheet.getByTestId("odds-match-tab-moves").click();
  await settle(page);
  await assertClean(page, w);
  const match = await sheet.getByTestId("odds-match-page").getAttribute("href");
  await page.keyboard.press("Escape");
  await expect(sheet).toHaveCount(0);

  // any other market takes the same list, and the address says which
  await page.getByTestId("odds-market-more").click();
  const markets = page.getByTestId("odds-markets-sheet");
  const others = markets.locator('[data-testid="odds-market-option"][aria-pressed="false"]');
  if ((await others.count()) === 0) {
    note(test.info(), "the day has the main markets alone");
    await page.keyboard.press("Escape");
  } else {
    await others.first().click();
    await expect(markets).toHaveCount(0);
    await expect(page).toHaveURL(/[?&]m=/);
    await expect(page.getByTestId("odds-market-heading")).toBeVisible();
    await settle(page);
    await assertClean(page, w);
  }

  // and the same prices of a match, at its own address
  const id = /\/matches\/(\d+)/.exec(match ?? "")?.[1];
  expect(id, "the way from its prices to the match").toBeTruthy();
  await page.goto(`/odds/${id}`);
  await settle(page);
  await expect(page.getByTestId("odds-match-market").first()).toBeVisible();
  await assertClean(page, w);
});

test("Matches: today in the reader's zone, and a match opens its centre", async ({ page }) => {
  const w = watch(page);
  const t = L[lang()];
  await open(page, w, "/matches");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.nav.matches);
  const rows = page.getByTestId("match-row");
  if ((await rows.count()) === 0) {
    note(test.info(), "no fixture today");
    return;
  }
  await rows.first().click();
  await expect(page).toHaveURL(/\/matches\/\d+$/);
  await settle(page);
  await expect(page.getByTestId("match-center")).toBeVisible();
  // the six tabs, or the ones the match's coverage leaves (C-16, FBI_MATCH_COVERAGE): these three stay in every level
  for (const key of ["summary", "stats", "news"] as const) {
    await expect(page.getByRole("tab", { name: t.match.tabs[key] })).toBeVisible();
  }
  const rest: Array<"analysis" | "markets" | "lineups"> = [];
  for (const key of ["analysis", "markets", "lineups"] as const)
    if ((await page.getByRole("tab", { name: t.match.tabs[key] }).count()) > 0) rest.push(key);
  await expect(page.getByRole("tab", { name: t.match.tabs.advanced })).toHaveCount(0);
  await expect(page.getByTestId("match-advanced"), "the research view is the owner's").toHaveCount(
    0,
  );
  await expect(page.getByRole("tab")).toHaveCount(3 + rest.length);
  for (const key of ["stats", ...rest.filter((k) => k !== "analysis"), "news"] as const) {
    await page.getByRole("tab", { name: t.match.tabs[key] }).click();
    await settle(page);
    await assertClean(page, w);
  }
});

test("a match opened from far down the list opens at its top, and the way back is to the same row", async ({
  page,
}) => {
  const w = watch(page);
  await page.setViewportSize({ width: 390, height: 600 });
  await open(page, w, "/matches");
  const last = page.getByTestId("match-row").last();
  if ((await last.count()) === 0) {
    note(test.info(), "no match today");
    return;
  }
  const scrolled = () => page.evaluate(() => Math.round(window.scrollY));
  await last.evaluate((a) => a.scrollIntoView({ block: "center", behavior: "instant" }));
  const from = await scrolled();
  expect(from, "the list is longer than the phone").toBeGreaterThan(100);
  await last.evaluate((a: HTMLElement) => a.click());
  await expect(page).toHaveURL(/\/matches\/\d+$/);
  await expect(page.getByTestId("match-center")).toBeVisible();
  await settle(page);
  await expect.poll(scrolled).toBe(0);
  await page.goBack();
  await expect(last).toBeVisible();
  await expect.poll(scrolled).toBe(from);
  await assertClean(page, w);
});

test("A league table in the Match Center says how current it is", async ({ page }) => {
  const w = watch(page);
  const t = L[lang()];
  const after = new Date().toISOString();
  const { body } = await getJson<{ data: Array<{ id: number }> }>(
    page.request,
    `/api/v1/matches?status=scheduled&order=asc&limit=30&kickoff_after=${encodeURIComponent(after)}`,
  );
  let id: number | null = null;
  for (const m of body.data) {
    const c = await getJson<{ data: { standings: { data: unknown[] } } | null }>(
      page.request,
      `/api/v1/matches/${m.id}/center`,
    );
    if ((c.body.data?.standings.data.length ?? 0) > 0) {
      id = m.id;
      break;
    }
  }
  if (id === null) {
    note(test.info(), "no upcoming match with a league table among the next 30");
    return;
  }
  await open(page, w, `/matches/${id}`);
  // before kick-off the table is in the Análisis, under the competition's context (UX-275): not in the Resumen
  await expect(page.locator('[data-testid="table-freshness"]')).toHaveCount(0);
  await page.getByRole("tab", { name: t.match.tabs.analysis }).click();
  const freshness = page.locator('[data-testid="table-freshness"]:visible').first();
  await expect(freshness).toBeVisible();
  await expect(freshness).toContainText(t.match.standings.updated.split("{")[0]?.trim() ?? "");
});

test("A market without a bookmaker price says why, and never shows a made-up price", async ({
  page,
}) => {
  const w = watch(page);
  const t = L[lang()];
  const after = new Date().toISOString();
  const { body } = await getJson<{ data: Array<{ id: number }> }>(
    page.request,
    `/api/v1/matches?status=scheduled&order=asc&limit=40&kickoff_after=${encodeURIComponent(after)}`,
  );
  let found: { id: number; market: string; status: string } | null = null;
  for (const m of body.data) {
    const v = await getJson<{
      data: { price_status?: Array<{ market_key: string; status: string }> };
    }>(page.request, `/api/v1/matches/${m.id}`);
    const unpriced = (v.body.data.price_status ?? []).find((p) =>
      ["PRICE_PENDING", "PRICE_UNAVAILABLE", "NOT_COVERED"].includes(p.status),
    );
    if (unpriced) {
      found = { id: m.id, market: unpriced.market_key, status: unpriced.status };
      break;
    }
  }
  if (!found) {
    note(test.info(), "every upcoming match among the next 40 has a price in each core market");
    return;
  }
  await open(page, w, `/matches/${found.id}`);
  const row = page.locator(`[data-testid="price-status-${found.market}"]:visible`).first();
  await expect(row).toBeVisible();
  const reason = t.match.priceStatus[found.status as "PRICE_PENDING"];
  await expect(row).toContainText(reason);
});

test("A match's PrediGol analysis: only what a user may see, never value without a price, read from storage", async ({
  page,
}) => {
  const w = watch(page);
  const t = L[lang()];
  const after = new Date().toISOString();
  const { body } = await getJson<{ data: Array<{ id: number }> }>(
    page.request,
    `/api/v1/matches?status=scheduled&order=asc&limit=40&kickoff_after=${encodeURIComponent(after)}`,
  );
  let found: {
    id: number;
    cards: Array<{
      verdict: string;
      kind: string;
      qualified: boolean;
      odds: string | null;
      edge: string | null;
    }>;
    withheld: number;
  } | null = null;
  for (const m of body.data) {
    const a = await getJson<{
      status: string;
      data: {
        audience: string;
        cards: Array<{
          verdict: string;
          kind: string;
          qualified: boolean;
          odds: string | null;
          edge: string | null;
        }>;
        withheld: number;
      } | null;
    }>(page.request, `/api/v1/matches/${m.id}/analysis`);
    expect(a.status).toBe(200);
    if (a.body.data) {
      expect(a.body.data.audience).toBe("user");
      for (const c of a.body.data.cards) {
        expect(c.kind === "no_market" || c.qualified).toBe(true);
        if (c.kind === "no_market") expect([c.odds, c.edge]).toEqual([null, null]);
      }
      found = { id: m.id, cards: a.body.data.cards, withheld: a.body.data.withheld };
      break;
    }
  }
  const denied = await getJson<unknown>(
    page.request,
    `/api/v1/matches/${body.data[0]?.id ?? 1}/analysis?preview=shadow`,
  );
  expect(denied.status).toBe(403);
  if (!found) {
    note(
      test.info(),
      "no upcoming match has an analysis yet (the AI cycle has not run on this database)",
    );
    return;
  }
  await open(page, w, `/matches/${found.id}`);
  // Before kick-off, PrediGol Intelligence is one reading and the published picks (plan Partidos y Match Center, R2-R3):
  // the analysed markets' cards, their footer and the notice of selections in evaluation are the owner's, in Avanzado.
  await expect(page.getByRole("heading", { name: t.match.analysis.title })).toBeVisible();
  await expect(page.getByTestId("intelligence-block")).toBeVisible();
  await expect(page.getByTestId("analysis-card")).toHaveCount(0);
  await expect(page.getByTestId("analysis-footer")).toHaveCount(0);
  await expect(page.getByText(t.match.analysis.shadowNote)).toHaveCount(0);
  note(
    test.info(),
    `analysis of ${found.id}: ${found.cards.length} cards, ${found.withheld} in evaluation`,
  );
});

interface NarrativeBody {
  version: string;
  data_at: string;
  es: Array<{ key: string; sentences: Array<{ text: string; refs: string[] }> }>;
  en: Array<{ key: string; sentences: Array<{ text: string; refs: string[] }> }>;
  sources?: Array<{ name: string }>;
}

interface ReadingBody {
  status: string;
  data: {
    complete: boolean;
    sections: Array<{ key: string; facts: Array<{ code: string; ref: string }> }>;
    narrative?: NarrativeBody | null;
  } | null;
}

/**
 * Today's matches with a reading's context (a packet) that are still to kick off - a QA match whose kick-off passed while its
 * status says scheduled shows «pending result» instead of the pre-match blocks.
 */
async function packedMatches(page: Page): Promise<number[]> {
  const today = await getJson<{ data: TodayBody }>(page.request, "/api/v1/today");
  const now = Date.now();
  return today.body.data.matches.data
    .filter(
      (m) => m.has_reading && m.status_group === "scheduled" && Date.parse(m.kickoff_at) > now,
    )
    .map((m) => m.fixture_id);
}

async function readingOf(page: Page, id: number): Promise<ReadingBody> {
  return (await getJson<ReadingBody>(page.request, `/api/v1/matches/${id}/reading`)).body;
}

/**
 * A match whose reading has its context (a packet) and no narrative - the facts are what A9 shows -, else any match to come:
 * the reading of either is checked.
 */
async function matchToRead(page: Page): Promise<{ id: number; withPacket: boolean } | null> {
  for (const id of await packedMatches(page)) {
    if (!(await readingOf(page, id)).data?.narrative) return { id, withPacket: true };
  }
  const after = new Date().toISOString();
  const { body } = await getJson<{ data: Array<{ id: number }> }>(
    page.request,
    `/api/v1/matches?status=scheduled&order=asc&limit=1&kickoff_after=${encodeURIComponent(after)}`,
  );
  const id = body.data[0]?.id;
  return id ? { id, withPacket: false } : null;
}

test("A match's Análisis PrediGol: six sections of facts with their references, the time of its data, a link in either language and the tabs by keyboard", async ({
  page,
}) => {
  // Plan UX, A9 (sections 25 and 26): the structured reading, no AI - every fact a template, each with its reference.
  const w = watch(page);
  const t = L[lang()];
  const target = await matchToRead(page);
  if (!target) {
    note(test.info(), "no match to come");
    return;
  }
  const api = await getJson<ReadingBody>(page.request, `/api/v1/matches/${target.id}/reading`);
  expect(api.status).toBe(200);
  const denied = await getJson<unknown>(
    page.request,
    `/api/v1/matches/${target.id}/reading?preview=shadow`,
  );
  expect(denied.status, "the owner's preview is not a reader's").toBe(403);
  await open(page, w, `/matches/${target.id}?s=analisis`);
  const tab = page.getByRole("tab", { name: t.match.tabs.analysis });
  await expect(page.getByTestId("match-center")).toBeVisible();
  if ((await tab.count()) === 0) {
    note(test.info(), "the match's coverage leaves it without «Análisis» (lámina I04)");
    return;
  }
  await expect(tab).toHaveAttribute("aria-selected", "true");
  const block = page.getByTestId("match-reading");
  await expect(block).toBeVisible();
  if (api.body.status !== "ok" || !api.body.data) {
    await expect(block.getByTestId("reading-unavailable")).toBeVisible();
    note(test.info(), "the reading is turned off for readers here");
    return;
  }
  const reading = api.body.data;
  // the derived sections (UX-011: key_points, value, factors) repeat the six and are read in the Resumen, not here
  const DERIVED = new Set(["key_points", "value", "factors"]);
  // the match at a glance opens the tab; under it, the reading's lead, and the rest folded by parts that «Leer todo» opens (UX-623)
  const glance = page.getByTestId("match-glance"); // a match nobody knows anything of yet has nothing to draw
  if ((await glance.count()) > 0)
    await expect(glance.getByRole("heading", { level: 2 })).toHaveText(t.match.glance.title);
  const openAll = block.getByTestId("reading-open-all");
  await expect(openAll).toHaveText(t.match.glance.openAll);
  await openAll.click();
  await expect(openAll).toHaveText(t.match.glance.closeAll);
  for (const section of reading.sections.filter((s) => !DERIVED.has(s.key))) {
    const shown = block.getByTestId(`reading-section-${section.key}`);
    await expect(shown).toBeVisible();
    await expect(
      shown.getByRole("heading", { level: section.key === "summary" ? 3 : 4 }),
    ).toHaveText((t.match.readingBlock.sections as Record<string, string>)[section.key] ?? "");
  }
  const facts = block.getByTestId("reading-fact");
  expect(await facts.count()).toBeGreaterThan(0);
  for (const ref of await facts.evaluateAll((els) => els.map((e) => e.getAttribute("data-ref")))) {
    expect(ref ?? "", "every fact carries its reference").toMatch(/^(packet|forecast)\b/);
  }
  const words = await block.innerText();
  expect(words).not.toMatch(/\b[a-z]+_[a-z_]+\b/); // never a raw code
  expect(words, "no certainty, no «valor»").not.toMatch(VETOED[lang()]);
  await expect(block.getByTestId("reading-caveat")).toHaveText(t.match.readingBlock.caveat);
  if (target.withPacket) {
    // one line: what it is written from and of when (UX-505)
    await expect(block.getByTestId("reading-label")).toContainText(
      t.match.readingBlock.written.data,
    );
    expect(reading.sections.map((x) => x.key)).toEqual(
      expect.arrayContaining(["summary", "context", "data", "risks", "conclusion"]),
    );
  } else {
    await expect(block.getByTestId("reading-partial")).toBeVisible();
  }
  // the same section from an English link, and the tabs by keyboard (ARIA: arrows, Home, End)
  await page.goto(`/matches/${target.id}?s=analysis`);
  await settle(page);
  await expect(tab).toHaveAttribute("aria-selected", "true");
  await tab.focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: t.match.tabs.stats })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(page.getByRole("tab", { name: t.match.tabs.stats })).toBeFocused();
  await page.keyboard.press("Home");
  await expect(page.getByRole("tab", { name: t.match.tabs.summary })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await page.keyboard.press("End");
  await expect(page.getByRole("tab").last()).toHaveAttribute("aria-selected", "true");
  // the Resumen opens with PrediGol Intelligence - one reading - and the way to the whole analysis
  await page.getByRole("tab", { name: t.match.tabs.summary }).click();
  const intelligence = page.getByTestId("intelligence-block");
  await expect(intelligence).toBeVisible();
  await expect(intelligence.getByTestId("reading-lead")).toHaveCount(1);
  await intelligence.getByTestId("reading-see-all").click();
  await expect(tab).toHaveAttribute("aria-selected", "true");
  await assertClean(page, w);
});

/** A match to come whose reading carries a narrative (A11), and another whose reading has none (refused, or never written). */
async function narrativeTargets(
  page: Page,
): Promise<{ withNarrative: number | null; withFacts: number | null }> {
  let withNarrative: number | null = null;
  let withFacts: number | null = null;
  const after = new Date().toISOString();
  const { body } = await getJson<{ data: Array<{ id: number }> }>(
    page.request,
    `/api/v1/matches?status=scheduled&order=asc&limit=20&kickoff_after=${encodeURIComponent(after)}`,
  );
  const ids = [...new Set([...(await packedMatches(page)), ...body.data.map((m) => m.id)])];
  for (const id of ids) {
    const reading = await readingOf(page, id);
    if (reading.status !== "ok" || !reading.data?.complete) continue;
    if (reading.data.narrative) withNarrative ??= id;
    else withFacts ??= id;
    if (withNarrative !== null && withFacts !== null) break;
  }
  return { withNarrative, withFacts };
}

test("A match's chronicle written with AI (A11, UX-025): a paragraph for each side under its team, its sources, labelled as checked against PrediGol's data, in the reader's language; without one, the facts", async ({
  page,
}) => {
  // Plan UX, A11 and UX-025: the chronicle only when the server validated it for THIS story; the facts otherwise.
  const w = watch(page);
  const t = L[lang()];
  const { withNarrative, withFacts } = await narrativeTargets(page);
  if (withNarrative === null) {
    note(
      test.info(),
      "no chronicle on this database (the owner keeps it off, or none was written)",
    );
    return;
  }
  const reading = (await readingOf(page, withNarrative)).data!;
  const narrative = reading.narrative!;
  expect(narrative.version).toBe("user-narrative-v3");
  const sections = narrative[lang()];
  expect(sections.map((x) => x.key)).toEqual(narrative.es.map((x) => x.key));
  await open(page, w, `/matches/${withNarrative}?s=analisis`);
  const block = page.getByTestId("match-reading");
  const chronicle = block.getByTestId("reading-narrative");
  await expect(chronicle).toBeVisible();
  await expect(block.getByTestId("reading-label")).toContainText(t.match.readingBlock.written.ai);
  await expect(chronicle.getByTestId("reading-fact")).toHaveCount(0);
  // the lead, a paragraph for each side, the head-to-head and the risks - in that order, each only when it has something
  const order = await chronicle
    .locator('[data-testid^="narrative-section-"]')
    .evaluateAll((els) =>
      els.map((e) => e.getAttribute("data-testid")?.replace("narrative-section-", "")),
    );
  expect(order).toEqual(sections.map((x) => x.key));
  const ranked = ["summary", "home", "away", "h2h", "risks"];
  expect(order.map((k) => ranked.indexOf(k ?? ""))).toEqual(
    order.map((k) => ranked.indexOf(k ?? "")).sort((x, y) => x - y),
  );
  expect(order.every((k) => ranked.includes(k ?? ""))).toBe(true);
  // its lead is read as it comes; each other part, behind its name (UX-623)
  await expect(chronicle.getByTestId("narrative-section-summary")).toBeVisible();
  await expect(chronicle.locator("details")).not.toHaveCount(0);
  await chronicle.getByTestId("reading-open-all").click();
  const shown = chronicle.getByTestId("narrative-sentence");
  await expect(shown).toHaveCount(sections.reduce((n, x) => n + x.sentences.length, 0));
  for (const refs of await shown.evaluateAll((els) =>
    els.map((e) => e.getAttribute("data-refs")),
  )) {
    expect(refs ?? "", "every sentence carries its references").toMatch(/^(P|E):\S+( (P|E):\S+)*$/);
  }
  const outlets = (narrative.sources ?? []).map((o) => o.name);
  if (outlets.length) {
    await expect(chronicle.getByTestId("narrative-sources")).toContainText(outlets.join(", "));
  } else {
    await expect(chronicle.getByTestId("narrative-sources")).toHaveCount(0);
  }
  // the forecast and the market are not the chronicle's: they keep their own sections, from the reading's templates
  if (reading.sections.some((x) => x.key === "conclusion")) {
    await expect(block.getByTestId("reading-caveat")).toHaveText(t.match.readingBlock.caveat);
  }
  const words = await chronicle.innerText();
  expect(words, "never a raw code").not.toMatch(/\b[a-z]+_[a-z_]+\b/);
  expect(words, "no certainty, no «valor»").not.toMatch(VETOED[lang()]);
  const other = lang() === "es" ? narrative.en : narrative.es;
  expect(words, "only the reader's language").not.toContain(other[0]!.sentences[0]!.text);
  // the Resumen reads ONE of them (plan Partidos y Match Center, R2): the chronicle's first stretch, never the facts as well
  await page.getByRole("tab", { name: t.match.tabs.summary }).click();
  const intelligence = page.getByTestId("intelligence-block");
  await expect(intelligence.getByTestId("reading-narrative-lead")).toBeVisible();
  await expect(intelligence.getByTestId("reading-fact")).toHaveCount(0);
  // a match whose reading has no chronicle shows its facts, as A9 does
  if (withFacts !== null) {
    await open(page, w, `/matches/${withFacts}?s=analisis`);
    await expect(block.getByTestId("reading-fact").first()).toBeVisible();
    await expect(block.getByTestId("reading-narrative")).toHaveCount(0);
    await expect(block.getByTestId("reading-label")).toContainText(
      t.match.readingBlock.written.data,
    );
  }
  await assertClean(page, w);
});

test("A finished match opens on its Postpartido: the result and what the forecast said, or that there was none", async ({
  page,
}) => {
  const w = watch(page);
  const t = L[lang()];
  const { body } = await getJson<{ data: Array<{ id: number }> }>(
    page.request,
    "/api/v1/matches?status=finished&order=desc&limit=1",
  );
  const id = body.data[0]?.id;
  if (!id) {
    note(test.info(), "no finished match");
    return;
  }
  await open(page, w, `/matches/${id}`);
  await expect(page.getByRole("tab", { name: t.match.tabs.summary })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  // the Resumen does not tell the result again (the header has it); the Postpartido is in the Análisis
  await expect(page.getByRole("heading", { name: t.match.result.title, exact: true })).toHaveCount(
    0,
  );
  await page.getByRole("tab", { name: t.match.tabs.analysis }).click();
  await expect(
    page.getByRole("heading", { name: t.match.expected.title, exact: true }),
  ).toBeVisible();
  // an old link to the picks opens the Resumen, where the picks of the match now live
  await page.goto(`/matches/${id}#picks`);
  await settle(page);
  await expect(page.getByRole("tab", { name: t.match.tabs.summary })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await assertClean(page, w);
});

/** A match of the window with news (the QA database's «QA Primera A» match of today has them) and one without. */
async function newsTargets(
  page: Page,
): Promise<{ withNews: number | null; without: number | null }> {
  const today = await getJson<{ data: TodayBody }>(page.request, "/api/v1/today");
  let withNews: number | null = null;
  let without: number | null = null;
  for (const m of today.body.data.matches.data) {
    if (withNews !== null && without !== null) break;
    const r = await getJson<NewsBody>(page.request, `/api/v1/matches/${m.fixture_id}/news`);
    expect(r.status).toBe(200);
    if (r.body.status === "ok" && withNews === null) withNews = m.fixture_id;
    if (r.body.status === "empty" && without === null) without = m.fixture_id;
  }
  return { withNews, without };
}

const NEWS_ORDER = ["CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR", "OUTDATED"];

test("A match's Noticias: who plays in one list and a card for each of the rest, rumours last and labelled, the way to an item with its sources, the press's absences in Alineaciones, and the sentence without coverage", async ({
  page,
}) => {
  // Plan UX, A10 (sections 25 and 27): what PrediGol Intelligence verified in the press, never an article's text.
  const w = watch(page);
  const t = L[lang()];
  const sent: string[] = [];
  page.on("request", (req) => {
    if (req.method() === "POST" && req.url().endsWith("/api/v1/events")) {
      const body = req.postDataJSON() as { events?: Array<{ name: string }> } | null;
      sent.push(...(body?.events ?? []).map((e) => e.name));
    }
  });
  const { withNews, without } = await newsTargets(page);
  const tab = page.getByRole("tab", { name: t.match.tabs.news });
  if (without !== null) {
    await open(page, w, `/matches/${without}?s=noticias`);
    await expect(tab).toHaveAttribute("aria-selected", "true");
    // the empty sentence says whether the press was searched (plan maestro UX/UI 2026): never searched, searched on a
    // date with nothing found, or the plain sentence when the API does not say
    const empty = page.getByTestId("news-empty");
    const searched = await empty.getAttribute("data-searched");
    if (searched === "no") {
      // why it was not searched, when the API says it (IA-263), or the plain sentence
      const said = (await empty.innerText()).trim();
      const known = [t.match.news.emptyNotSearched, ...Object.values(t.match.news.plan)].map(
        (s) => s.split("{date}")[0]!,
      );
      expect(
        known.some((s) => said.startsWith(s)),
        said,
      ).toBe(true);
    } else if (searched === "yes")
      await expect(empty).toHaveText(
        new RegExp(
          `^${t.match.news.emptySearched.split("{date}")[0]!.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`,
        ),
      );
    else await expect(empty).toHaveText(t.match.news.empty);
  } else {
    note(test.info(), "every match of the window has news");
  }
  if (withNews === null) {
    note(
      test.info(),
      "no match with news on this database (PrediGol Intelligence has not read the press here)",
    );
    return;
  }
  const api = await getJson<NewsBody>(page.request, `/api/v1/matches/${withNews}/news`);
  const items = api.body.data?.items ?? [];
  const ranks = items.map((i) => NEWS_ORDER.indexOf(i.status));
  expect(ranks, "confirmed first, rumours and the outdated last").toEqual(
    [...ranks].sort((a, b) => a - b),
  );
  await open(page, w, `/matches/${withNews}?s=news`);
  await expect(tab).toHaveAttribute("aria-selected", "true");
  const block = page.getByTestId("match-news");
  const cards = block.getByTestId("news-card");
  await expect(cards.first()).toBeAttached();
  // UX-496: each side's under its crest and, in it, who plays before what anybody says; nothing is lost on the way
  const drawn = await cards.evaluateAll((els) =>
    els.map((e) => [
      e.getAttribute("data-item"),
      e.closest('[data-testid^="news-side-"]')?.getAttribute("data-testid") ?? null,
    ]),
  );
  // UX-509: each player once, in the surest version; an item that is not here is another version of one who is
  const surname = (i: NewsItemBody) =>
    (i.player ?? "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().split(/\s+/).at(-1);
  const shown = items.filter((i) => drawn.some(([id]) => id === i.id));
  expect(drawn.length, "no item twice").toBe(shown.length);
  for (const i of items.filter((x) => !shown.includes(x)))
    expect(
      surname(i) &&
        shown.some((x) => x.team?.side === i.team?.side && surname(x) === surname(i)) &&
        i.kind !== "news",
      `${i.id} is another version of a player already told`,
    ).toBe(true);
  const apart = (i: NewsItemBody) => i.status === "RUMOR" || i.status === "OUTDATED";
  for (const [id, side] of drawn) {
    const item = items.find((i) => i.id === id)!;
    const at = item.team ? `news-side-${item.team.side}` : null;
    expect(side, `${id} is under its team`).toBe(
      apart(item) ? at && `${at}-${item.status.toLowerCase()}` : (at ?? "news-side-match"),
    );
  }
  const WHO_PLAYS = ["injury", "suspension", "doubtful", "lineup"];
  for (const side of ["home", "away"]) {
    const kinds = drawn
      .filter(([, at]) => at === `news-side-${side}`)
      .map(([id]) => WHO_PLAYS.includes(items.find((i) => i.id === id)!.kind));
    expect(kinds, "who plays goes first").toEqual([...kinds].sort((x, y) => Number(y) - Number(x)));
  }
  // the rumours and the outdated are folded under what is verified: one tap opens each group
  // each group opened leaves the list of the closed ones: always the first one still closed
  const closed = block.locator("details:not([open]) > summary");
  while ((await closed.count()) > 0) await closed.first().click();
  const labels = t.match.news.status as Record<string, { label: string }>;
  for (const item of shown) {
    const card = block.locator(`[data-testid="news-card"][data-item="${item.id}"]`);
    // UX-509: who plays is a line of its team's list, which says its sources once; the rest, a card with its own
    const line = (await card.getAttribute("data-form")) === "line";
    // the status in words, not only a colour; a list of rumours says it in its title
    const quiet = line && apart(item);
    for (const id of [
      "news-headline",
      ...(quiet ? [] : ["news-status"]),
      ...(line ? [] : ["news-time"]),
    ])
      await expect(card.getByTestId(id).first(), id).toBeVisible();
    if (!quiet)
      await expect(card.getByTestId("news-status")).toContainText(
        labels[item.status]?.label ?? "?",
      );
    const told = line ? block.getByTestId("news-who-plays").filter({ has: card }) : card;
    await expect(told.getByTestId("news-source").first()).toBeVisible();
    if (item.claims[0]?.sources.some((s) => s.url)) {
      const link = told.getByTestId("news-link").first();
      await expect(link).toHaveAttribute("target", "_blank");
      await expect(link).toHaveAttribute("rel", "noopener noreferrer");
    }
    if (item.claims.length > 1)
      await expect(card.getByTestId("news-claim")).toHaveCount(item.claims.length);
  }
  if (items.some((i) => i.status === "RUMOR")) {
    await expect(block.getByTestId("news-group-rumor")).toBeVisible();
    await expect(block.getByTestId("news-rumor-note")).toBeVisible();
  }
  expect(await block.innerText(), "no certainty, no «valor»").not.toMatch(VETOED[lang()]);
  // PrediGol's own headline (A11), in the page's language, wherever it goes: the title of a card or the words under a name
  const headed = shown.find((i) => (lang() === "es" ? i.headline_es : i.headline_en));
  if (headed)
    await expect(
      block
        .locator(`[data-item="${headed.id}"]`)
        .getByText((lang() === "es" ? headed.headline_es : headed.headline_en)!)
        .first(),
    ).toBeVisible();
  // a topic: only its cards, of both sides; «Todas» brings them all back
  const topics = block.getByTestId("news-topics");
  if (items.some((i) => i.news_type === "statement")) {
    await topics.getByTestId("news-section-said").click();
    await expect(cards).toHaveCount(items.filter((i) => i.news_type === "statement").length);
    for (const i of items.filter((x) => x.news_type === "statement"))
      await expect(block.locator(`[data-item="${i.id}"]`).getByTestId("news-kind")).toHaveText(
        t.match.news.type.statement,
      );
    await topics.getByTestId("news-section-all").click();
    await expect(cards).toHaveCount(shown.length);
  } else note(test.info(), "no statement among this match's news");
  await expect.poll(() => sent, { timeout: 20_000 }).toContain("news_opened");
  // a line opens the item's page: the news as its title and every source once, with its link; and «Atrás» comes back to the match
  const lines = block.locator('[data-form="line"] a');
  if ((await lines.count()) > 0) {
    const id = await block.locator('[data-form="line"]').first().getAttribute("data-item");
    const item = items.find((i) => i.id === id)!;
    await lines.first().click();
    await expect(page).toHaveURL(new RegExp(`/news/item/${withNews}/${id}$`));
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await expect(page.getByTestId("item-source")).toHaveCount(
      new Set(item.claims.flatMap((c) => c.sources.map((s) => s.name))).size,
    );
    await page.goBack();
    await expect(tab).toHaveAttribute("aria-selected", "true");
  }
  // Alineaciones: the press's absences with their status and source - never a rumour -, and the way to Noticias
  const said = shown.filter(
    (i) =>
      ["injury", "suspension", "doubtful"].includes(i.kind) &&
      ["CONFIRMED", "PROBABLE", "CONTRADICTORY"].includes(i.status) &&
      i.claims.some((c) => c.assertion === "out" || c.assertion === "doubtful"),
  );
  const lineups = page.getByRole("tab", { name: t.match.tabs.lineups });
  if ((await lineups.count()) === 0) {
    // a competition that does not deliver line-ups has no such tab (PM-14-02): its absences are read in Noticias alone
    note(test.info(), `match ${withNews} has no line-ups tab`);
    await assertClean(page, w);
    return;
  }
  await lineups.click();
  await settle(page);
  // only who is not in the list of absences above, and only before the kick-off (UX-505): the ten of the list are not said twice
  const press = page.getByTestId("press-absences");
  if (said.length > 0 && (await press.count()) > 0) {
    const named = await press.getByTestId("press-absence").count();
    expect(named).toBeGreaterThan(0);
    expect(named).toBeLessThanOrEqual(said.length);
    await press.getByTestId("press-absences-more").click();
    await expect(tab).toHaveAttribute("aria-selected", "true");
  } else if (said.length === 0) {
    await expect(press).toHaveCount(0);
  }
  note(
    test.info(),
    `news of ${withNews}: ${shown.length} of ${items.length} items, ${said.length} absences in the press`,
  );
  await assertClean(page, w);
});

test("Live: richest matches first, or an honest empty board", async ({ page }) => {
  const w = watch(page);
  const t = L[lang()];
  const { body } = await getJson<{
    data: { matches: Array<{ completeness: { score: number } | null }> };
  }>(page.request, "/api/v1/live");
  await open(page, w, "/live");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.nav.live);
  const scores = body.data.matches.map((m) => m.completeness?.score ?? 0);
  expect(scores, "the API orders live matches by data completeness").toEqual(
    [...scores].sort((a, b) => b - a),
  );
  if (scores.length === 0) {
    await expect(page.getByText(t.markets.reason.no_live_matches).first()).toBeVisible();
  } else {
    await expect(
      page.locator('[data-testid="live-card"], [data-testid="live-row"]').first(),
    ).toBeVisible();
  }
});

interface CenterLiveBody {
  data: {
    status_group: string;
    events: { status: string; data: unknown[] };
    live_odds: { status: string; data: Array<{ captured_at: string }>; reason: string | null };
    live_movement: { status: string; data: unknown[] };
  } | null;
}

test("A match in play: its centre is live, with the in-play prices of the current book or a note that there are none", async ({
  page,
}) => {
  const w = watch(page);
  const t = L[lang()];
  const { body } = await getJson<{ data: { matches: Array<{ fixture_id: number }> } }>(
    page.request,
    "/api/v1/live",
  );
  const live = body.data.matches[0];
  if (!live) {
    note(test.info(), "no match in play now");
    return;
  }
  const center = await getJson<CenterLiveBody>(
    page.request,
    `/api/v1/matches/${live.fixture_id}/center`,
  );
  await open(page, w, `/matches/${live.fixture_id}`);
  const root = page.getByTestId("match-center");
  await expect(root).toBeVisible();
  if (center.body.data?.status_group !== "live") {
    note(test.info(), "the match finished between the two reads");
    return;
  }
  await expect(root).toHaveAttribute("data-phase", "live");
  await expect(page.getByText(t.match.liveOdds.title).first()).toBeVisible();
  // the block shows 1X2 / the main over-under from the current book, or says it has none for this match now;
  // before the first capture of the match (or with the provider silent) it says there is nothing yet
  const liveOdds = center.body.data.live_odds;
  if (liveOdds.status === "ok" && liveOdds.data.length > 0) {
    await expect(
      page.getByText(t.match.liveOdds.note).or(page.getByText(t.match.liveOdds.none)).first(),
    ).toBeVisible();
  } else {
    await expect(
      page
        .getByTestId("match-center")
        .getByText(t.match.note.noData)
        .or(page.getByText(t.match.note.notAvailable))
        .or(page.getByText(t.match.liveOdds.none))
        .first(),
    ).toBeVisible();
  }
  await assertClean(page, w);
});

test("A finished match keeps its result and events, and no in-play prices", async ({ page }) => {
  const w = watch(page);
  const before = new Date(Date.now() - 4 * 3600_000).toISOString();
  const { body } = await getJson<{ data: Array<{ id: number }> }>(
    page.request,
    `/api/v1/matches?status=finished&order=desc&limit=5&kickoff_before=${encodeURIComponent(before)}`,
  );
  const done = body.data[0];
  if (!done) {
    note(test.info(), "no match finished more than four hours ago");
    return;
  }
  const center = await getJson<CenterLiveBody>(page.request, `/api/v1/matches/${done.id}/center`);
  const c = center.body.data;
  expect(c?.status_group).toBe("finished");
  // the in-play book drops a match minutes after its last tick: nothing of it outlives the match
  expect(c?.live_odds.data).toEqual([]);
  expect(c?.live_odds.status).not.toBe("ok");
  expect(c?.live_movement.data).toEqual([]);
  await open(page, w, `/matches/${done.id}`);
  await expect(page.getByTestId("match-center")).toHaveAttribute("data-phase", "finished");
  await assertClean(page, w);
});

test("Profile shows the account's language and time zone", async ({ page }) => {
  const w = watch(page);
  const t = L[lang()];
  await open(page, w, "/profile");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.profile.title);
  // decision 7: each section on its own screen
  await open(page, w, "/profile/region");
  const tz = lang() === "es" ? "America/Bogota" : "Europe/Madrid";
  await expect(page.getByTestId("current-timezone")).toHaveAttribute("data-zone", tz);
  await expect(page.getByTestId(`profile-lang-${lang()}`)).toHaveAttribute("aria-checked", "true");
  // The time zones show when the reader asks to change theirs (UX-515), and are a listbox that owns its options: every item is a
  // wrapper, every option a button inside it (the three findings of axe on this page in the line base of A0).
  await expect(page.getByRole("listbox")).toHaveCount(0);
  await page.getByTestId("timezone-change").click();
  await page.getByTestId("timezone-search").fill("madrid");
  const zones = page.getByRole("listbox");
  await expect(zones.getByRole("option").first()).toBeVisible();
  await expect(zones.locator("> li:not([role='presentation'])")).toHaveCount(0);
  // Plan UX, A1 (F07): no internal role on screen - not in the profile, not in the account menu.
  await open(page, w, "/profile/account");
  await expect(page.getByTestId("profile-role")).toHaveCount(0);
  await expect(page.locator("main")).not.toContainText("USER");
  // The session slides with use (F05): the profile says it closes sooner if it goes unused.
  await expect(page.getByTestId("profile-session")).toContainText(
    lang() === "es" ? "7 días" : "7 days",
  );
  await page.getByTestId("account-menu").click();
  await expect(page.getByRole("menu")).toBeVisible();
  await expect(page.getByTestId("account-role")).toHaveCount(0);
  await expect(page.getByRole("menu")).not.toContainText("USER");
});

test("Profile security: a failure to read the sessions or the activity says so, with the reference and a retry", async ({
  page,
}) => {
  // Plan UX, A1 (F05): a failed read showed as an empty list - "no sessions", "no activity" - which is not true.
  const t = L[lang()];
  const fault = (id: string) => ({
    status: 500,
    headers: { "content-type": "application/json", "x-request-id": id },
    body: JSON.stringify({ error: { code: "internal", message: "fault" }, request_id: id }),
  });
  await page.route("**/api/v1/auth/me/sessions", (route) => route.fulfill(fault("e2e-sessions-1")));
  await page.route("**/api/v1/auth/me/access*", (route) => route.fulfill(fault("e2e-access-1")));
  await page.goto("/profile/security");
  const sessions = page.getByTestId("sessions-error");
  // The error shows after the two retries of a 5xx (1 s and 2 s apart) - and, on the QA dev server under load, after
  // up to 12 s of hydration (A2's run 3: the first request left 12.6 s after the page loaded).
  await expect(sessions).toBeVisible({ timeout: 30_000 });
  await expect(sessions).toContainText(t.errors.requestId.replace("{id}", "e2e-sessions-1"));
  await expect(page.getByTestId("access-error")).toContainText(
    t.errors.requestId.replace("{id}", "e2e-access-1"),
  );
  await expect(page.getByTestId("sessions-panel")).not.toContainText(
    t.profile.securityPanel.thisDevice,
  );
  // the retry reads them again, and the panels show what is there
  await page.unroute("**/api/v1/auth/me/sessions");
  await page.unroute("**/api/v1/auth/me/access*");
  await sessions.getByRole("button", { name: t.common.retry }).click();
  await expect(page.getByTestId("sessions-panel")).toContainText(
    t.profile.securityPanel.thisDevice,
  );
  await page.getByTestId("access-error").getByRole("button", { name: t.common.retry }).click();
  await expect(page.getByTestId("access-error")).toHaveCount(0);
});

interface TransparencyBody {
  status: string;
  data: null | {
    periods: Array<{ period: string; published: number; settled: number; units: string | null }>;
    parlays: Array<{ kind: string; published: number; settled: number; units: string | null }>;
    days: {
      days: number;
      without: number;
      reasons: Record<string, number>;
      items: unknown[];
    };
    markets: Array<{ market: string }>;
    line_value: { n: number; mean: string | null };
    forecasts: Array<{ market: string; state: string; matches: number; bins: unknown[] }>;
    evaluation: { markets: number; pairs: number; passed_markets: number; qualified: number };
  };
}

/** What the page never says (plan section 31: no streaks, no star pick, no projection, no promise). */
const NEVER_SAID: Record<Lang, RegExp> = {
  es: /racha|pick estrella|garantiz|seguro que|ganar[áa]s|recupera tus|apuesta segura/i,
  en: /streak|star pick|guarantee|sure bet|you will win|recover your/i,
};

interface PublishedPicksBody {
  status: string;
  data: Array<{ result: string; odds: string; p_model: string; home: string; away: string }>;
  meta: { total?: number; next_cursor?: string | null };
}

test("«Cómo le va a PrediGol» (A12, UX-516): every figure as the API counted it with its sample, a block only when it has something to show, reached from the account menu and from a day without picks - only once readers can open it", async ({
  page,
}) => {
  // Plan UX, A12 (section 31): what PrediGol said next to what happened, how its picks are going and the days without picks
  // and why - and, while the owner has not opened it (FBI_TRANSPARENCY off, as production starts), no way to it at all.
  const w = watch(page);
  const t = L[lang()];
  const { body } = await getJson<TransparencyBody>(page.request, "/api/v1/transparency");
  const me = (await getJson<{ transparency?: boolean }>(page.request, "/api/v1/auth/me")).body;
  if (body.status !== "ok" || body.data === null) {
    expect(me.transparency ?? false).toBe(false);
    await open(page, w, "/home");
    await page.getByTestId("account-menu").click();
    await expect(page.getByTestId("go-glossary")).toBeVisible();
    await expect(page.getByTestId("go-transparency")).toHaveCount(0);
    await page.keyboard.press("Escape");
    await open(page, w, "/transparency");
    await expect(page.getByText(t.transparency.page.notAvailable)).toBeVisible();
    await expect(page.getByTestId("transparency-body")).toHaveCount(0);
    note(test.info(), "the page is not open to readers on this database (FBI_TRANSPARENCY off)");
    return;
  }
  expect(me.transparency).toBe(true);
  const data = body.data;
  await open(page, w, "/home");
  await page.getByTestId("account-menu").click();
  await page.getByTestId("go-transparency").click();
  await expect(page).toHaveURL(/\/transparency$/);
  await settle(page);
  await assertClean(page, w);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(t.transparency.page.title);
  await expect(page.getByTestId("transparency-preview")).toHaveCount(0);
  const all = data.periods.find((p) => p.period === "all")?.published ?? 0;
  await expect(page.getByTestId("transparency-body")).toHaveAttribute(
    "data-picks",
    all === 0 ? "none" : "some",
  );
  await expect(page.getByTestId("transparency-picks")).toBeVisible();
  // whether the percentages hold up: a table for each forecast with ranges to show, once it has been proven
  const measured = data.forecasts.filter((f) => f.matches > 0);
  await expect(page.getByTestId("transparency-said")).toHaveCount(measured.length > 0 ? 1 : 0);
  const which = page.getByTestId("said-which");
  for (const f of measured) {
    if (await which.isVisible()) await which.getByTestId(`said-which-${f.market}`).click();
    const proven = f.state === "CALIBRATED" && f.bins.length > 0;
    await expect(page.getByTestId(`said-${f.market}`)).toHaveAttribute(
      "data-state",
      f.state !== "CALIBRATED" ? "off" : proven ? "ok" : "small",
    );
    const table = page.getByTestId(`said-bins-${f.market}`);
    await expect(table).toHaveCount(proven ? 1 : 0);
    if (proven) await expect(table.locator("tbody tr")).toHaveCount(f.bins.length);
  }
  // the published picks one by one: a page of them, as many as the counts say, and «ver más» only while there are more
  const listed = (
    await getJson<PublishedPicksBody>(page.request, "/api/v1/transparency/picks?limit=10")
  ).body;
  expect(listed.status === "ok" || listed.status === "empty").toBe(true);
  const total = listed.meta.total ?? 0;
  expect(total).toBe(all);
  const rows = page.getByTestId("published-pick");
  await expect(rows).toHaveCount(Math.min(10, total));
  const more = page.getByTestId("transparency-list-more");
  await expect(more).toHaveCount(total > 10 ? 1 : 0);
  if (total > 10) {
    await expect(page.getByTestId("transparency-list-shown")).toContainText(String(total));
    expect((await more.boundingBox())!.height).toBeGreaterThanOrEqual(43.5);
    await more.click();
    await expect(rows).toHaveCount(Math.min(20, total));
  }
  // each period: what the API counted, and units only from the sample
  if (all > 0)
    for (const p of data.periods) {
      await page.getByTestId(`transparency-period-${p.period}`).click();
      await expect(page.getByTestId("transparency-published")).toHaveCount(p.published > 0 ? 1 : 0);
      if (p.published > 0)
        await expect(page.getByTestId("transparency-published")).toHaveText(String(p.published));
      await expect(page.getByTestId("transparency-units-total")).toHaveCount(
        p.units === null || p.published === 0 ? 0 : 1,
      );
    }
  // PrediGol's parlays, only the kinds there have been
  for (const p of data.parlays)
    await expect(page.getByTestId(`transparency-parlay-${p.kind}`)).toHaveCount(
      all > 0 && p.published > 0 ? 1 : 0,
    );
  // what was missing on the days without picks, and the list of days under a finger
  if (data.days.items.length > 0) {
    await expect(page.getByTestId("transparency-missing")).toBeVisible();
    const list = page.getByTestId("transparency-day-list");
    await list.locator("summary").click();
    await expect(list.getByTestId("transparency-day")).toHaveCount(data.days.items.length);
  }
  // nothing empty: the kinds of bet and the line value wait for their sample
  await expect(page.getByTestId("transparency-markets")).toHaveCount(
    data.markets.some((m) => m.market !== "other") ? 1 : 0,
  );
  await expect(page.getByTestId("transparency-line-value")).toHaveCount(
    all > 0 && data.line_value.mean !== null ? 1 : 0,
  );
  expect(await page.getByTestId("transparency-page").innerText()).not.toMatch(NEVER_SAID[lang()]);
  // how a pick is decided, one tap away: the five steps, the numbers and the rules with their day
  await page.getByTestId("to-methodology").first().click();
  await expect(page).toHaveURL(/\/transparency\/methodology$/);
  await settle(page);
  await expect(page.getByTestId("decision-steps").locator("li")).toHaveCount(5);
  await expect(page.getByTestId("count-rules")).toBeVisible();
  await assertClean(page, w);
  // a day without picks leads there (Picks, today) - once the day is decided, not while it is still being read
  await open(page, w, "/picks");
  const empty = page.getByTestId("no-pick");
  if ((await empty.count()) > 0 && (await empty.getAttribute("data-state")) === "none") {
    await empty.locator("summary").click();
    await empty.getByTestId("transparency-link").click();
    await expect(page).toHaveURL(/\/transparency$/);
    await settle(page);
    await assertClean(page, w);
  } else {
    note(test.info(), "today's set is not an empty decided day: its link is not on screen");
  }
});
