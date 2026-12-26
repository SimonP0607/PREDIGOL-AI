/// <reference types="bun" />
/**
 * A match that kicked off and the picks taken on it (plan PICKS, F6 and U4; UX-510): the match is said once, each pick is one line with
 * its odds and its result, and where the match stands is never an empty place - before the whistle it waits for the kick-off, with a
 * code nobody knows it says so instead of guessing.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { StartedPick } from "@/lib/api/v1/types_product";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { groupByMatch, lineOfStarted } from "@/product/picks/started";
import { StartedMatchCard, closeText } from "./StartedMatchCard";

setLocale("es");
afterAll(() => setLocale("es"));

const KICKOFF = new Date(Date.now() - 60 * 60_000).toISOString();

const pick = (over: Partial<StartedPick>): StartedPick =>
  ({
    pick_id: 1,
    fixture_id: 10,
    kickoff_at: KICKOFF,
    competition: { id: 1, name: "Liga Test", logo_url: null, flag_url: null, country: "Colombia" },
    home: { id: 1, name: "Equipo Local", logo_url: null },
    away: { id: 2, name: "Equipo Visitante", logo_url: null },
    market_key: "1X2",
    selection: "Home",
    line: "0",
    status: "qualified",
    model: "m",
    created_at: KICKOFF,
    taken_at: KICKOFF,
    odds_taken: "2.10",
    bookmaker: null,
    p_model: "0.52",
    p_market: "0.45",
    fair_odds: "2.22",
    edge: "0.07",
    ev: "0.09",
    evaluations: 1,
    phase: "live",
    status_short: "2H",
    live_minute: 60,
    live_extra: null,
    live_home: 2,
    live_away: 1,
    score_home: null,
    score_away: null,
    result_status: null,
    profit_units: null,
    settled_at: null,
    review_reason: null,
    near_close_odds: null,
    line_value: null,
    ...over,
  }) as StartedPick;

const card = (picks: StartedPick[]) =>
  renderPage(<StartedMatchCard group={groupByMatch(picks.map(lineOfStarted))[0]!} />);
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const quiet = (html: string) => /data-testid="started-pick-quiet"[^>]*>([^<]*)</.exec(html)?.[1];

describe("a match with its started picks", () => {
  test("says the teams and the league once, and each pick on one line with its odds and its result", async () => {
    const html = await card([
      pick({ pick_id: 1 }),
      pick({ pick_id: 2, market_key: "OU", selection: "Over", line: "2.5", odds_taken: "1.88" }),
      pick({ pick_id: 3, market_key: "BTTS", selection: "Yes", result_status: "win" }),
    ]);
    expect(html.match(/data-testid="started-pick"/g)).toHaveLength(3);
    expect(html.match(/data-testid="team-name"/g)).toHaveLength(2);
    expect(html.match(/Liga Test/g)).toHaveLength(1);
    expect(html.match(/data-testid="result-badge"/g)).toHaveLength(1);
    expect(words(html)).toContain("Más de 2,5 goles 1,88");
    // what each one was waits closed: nothing is asked of the reader to see how it went
    expect(html.match(/aria-expanded="false"/g)).toHaveLength(3);
    expect(html).not.toContain('data-testid="started-detail"');
  });

  test("where the match stands is said once: the minute in play, with the score beside each team and not again in the seal", async () => {
    const html = await card([pick({})]);
    expect(words(html)).toContain("En juego · 60");
    expect(words(html)).not.toContain("2–1");
    const over = await card([
      pick({
        phase: "finished",
        status_short: "FT",
        score_home: 2,
        score_away: 0,
        result_status: "win",
      }),
    ]);
    expect(words(over)).toContain("Finalizado");
    expect(words(over)).toContain("Ganado");
  });

  test("before the whistle it waits for the kick-off; with a code nobody knows it says so", async () => {
    const before = { live_minute: null, live_home: null, live_away: null } as const;
    expect(quiet(await card([pick({ ...before, phase: "scheduled", status_short: "NS" })]))).toBe(
      "Esperando el inicio",
    );
    expect(quiet(await card([pick({ ...before, phase: "unknown", status_short: "XYZ" })]))).toBe(
      "Sin estado",
    );
    setLocale("en");
    expect(quiet(await card([pick({ ...before, phase: "scheduled", status_short: "NS" })]))).toBe(
      "Waiting for kick-off",
    );
    setLocale("es");
  });
});

describe("what it paid before kick-off, in words", () => {
  test("less than when it was chosen, more, the same - and nothing without that reading", () => {
    const at = (near_close_odds: string | null) =>
      closeText({ odds_taken: "1.88", near_close_odds });
    expect(at("1.80")).toBe("Antes de empezar pagaba 1,80: lo elegimos a mejor cuota.");
    expect(at("2.00")).toBe("Antes de empezar pagaba 2,00, más que cuando lo elegimos.");
    expect(at("1.8800")).toBe("Antes de empezar pagaba lo mismo.");
    expect(at(null)).toBeNull();
  });
});
