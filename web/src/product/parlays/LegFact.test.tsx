/// <reference types="bun" />
/**
 * The line of why under a leg of a recorded parlay (plan de Inicio, 2.4b): a fact of the match's reading in the reading's own
 * words, nothing for a leg without one or with a fact this page cannot word.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { ReadingFact } from "@/lib/api/v1/types_reading";
import type { ParlayRecordLeg } from "@/lib/api/v1/types_records";
import { LegFact } from "./LegFact";
import { viewOfRecord } from "./legs";

setLocale("es");
const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

const streak: ReadingFact = {
  code: "streak_unbeaten",
  params: { side: "home", team: "Nacional", n: 6 },
  ref: "packet:dossier.teams.home",
};

function leg(why: ReadingFact | null | undefined): ParlayRecordLeg {
  return {
    leg_no: 1,
    pick_id: 9,
    match: {
      fixture_id: 5,
      kickoff_at: "2026-11-07T20:00:00Z",
      status_group: "scheduled",
      competition: {
        id: 1,
        name: "Liga BetPlay",
        country: "Colombia",
        logo_url: null,
        flag_url: null,
      },
      home: { id: 1, name: "Nacional", logo_url: null },
      away: { id: 2, name: "Millonarios", logo_url: null },
      score_home: null,
      score_away: null,
    },
    market_key: "1X2",
    selection: "Home",
    line: "0",
    odds: "2.30",
    bookmaker: null,
    p_model: "0.5",
    p_low: "0.45",
    p_market: "0.43",
    ev: "0.1",
    status: "PENDING",
    ...(why === undefined ? {} : { why }),
  } as unknown as ParlayRecordLeg;
}

describe("LegFact", () => {
  test("the fact of the reading, in the reading's words", () => {
    const html = renderToStaticMarkup(<LegFact fact={streak} />);
    expect(text(html)).toBe("Nacional suma 6 partidos sin perder.");
    expect(html).toContain('data-testid="leg-fact"');
  });

  test("a fact about the other side is the rival's, said so, and a run at the window's edge reads «al menos»", () => {
    const rival: ReadingFact = {
      code: "streak_winless",
      params: { side: "away", team: "Millonarios", n: 10, at_least: true },
      ref: "packet:dossier.teams.away",
    };
    const html = renderToStaticMarkup(
      <LegFact fact={rival} pick={{ market_key: "1X2", selection: "Home" }} />,
    );
    expect(text(html)).toBe("Rival: Millonarios lleva al menos 10 partidos sin ganar.");
    const own = renderToStaticMarkup(
      <LegFact fact={streak} pick={{ market_key: "1X2", selection: "Home" }} />,
    );
    expect(text(own)).toBe("Equipo elegido: Nacional suma 6 partidos sin perder.");
    // a market without a side (goals, both score) does not label the fact
    expect(
      text(
        renderToStaticMarkup(
          <LegFact fact={streak} pick={{ market_key: "OU", selection: "Over" }} />,
        ),
      ),
    ).toBe("Nacional suma 6 partidos sin perder.");
    setLocale("en");
    expect(text(renderToStaticMarkup(<LegFact fact={rival} />))).toBe(
      "Millonarios has gone at least 10 matches without a win.",
    );
    setLocale("es");
  });

  test("a fact that points against the leg is a warning, not the reason for it", () => {
    setLocale("es");
    const winless: ReadingFact = {
      code: "streak_winless",
      params: { side: "home", team: "Nacional", n: 6 },
      ref: "packet:streak.home",
    };
    const html = renderToStaticMarkup(
      <LegFact fact={winless} pick={{ market_key: "1X2", selection: "Home" }} />,
    );
    expect(html).toContain('data-leaning="against"');
    expect(text(html)).toBe("Equipo elegido: Nacional lleva 6 partidos sin ganar.");
    // the same fact about the rival backs the leg
    const rivalWinless: ReadingFact = { ...winless, params: { ...winless.params, side: "away" } };
    expect(
      renderToStaticMarkup(
        <LegFact fact={rivalWinless} pick={{ market_key: "1X2", selection: "Home" }} />,
      ),
    ).not.toContain("data-leaning");
  });

  test("no fact, or one this page cannot word: no line", () => {
    expect(renderToStaticMarkup(<LegFact fact={null} />)).toBe("");
    expect(renderToStaticMarkup(<LegFact fact={undefined} />)).toBe("");
    expect(
      renderToStaticMarkup(
        <LegFact fact={{ code: "no_such_code", params: {}, ref: "packet:x" }} />,
      ),
    ).toBe("");
  });

  test("a recorded leg's view carries it; an API from before 2.4b has none", () => {
    expect(viewOfRecord(leg(streak)).fact).toEqual(streak);
    expect(viewOfRecord(leg(null)).fact).toBeNull();
    expect(viewOfRecord(leg(undefined)).fact).toBeNull();
  });
});
