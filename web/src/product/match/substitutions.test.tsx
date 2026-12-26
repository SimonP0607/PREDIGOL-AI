/// <reference types="bun" />
/**
 * UX-413: a substitution says who comes on and who goes off as the API writes them - `player` goes off, `assist` comes on -, with a line-up and
 * without one. Until 23-dec-2026 the page took the first man for the one who came on where no line-up said otherwise: in the Saudi Supercup
 * of that day it read «entra C. Ronaldo, sale K. Coman» five minutes after Ronaldo's goal. The events are that match's.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { MatchEvent } from "@/lib/api/v1/types_center";
import { setLocale } from "@/lib/i18n";
import type { MatchCtx } from "./context";
import { EventsBlock } from "./EventsTimeline";
import { marksByPlayer } from "./marks";
import { phaseCtx, renderPage } from "./phaseFixtures";
import { LineupsTab } from "./LineupsTab";

setLocale("es");
afterEach(() => setLocale("es"));

const ev = (over: Partial<MatchEvent>): MatchEvent => ({
  seq: 1,
  minute: 72,
  extra_minute: null,
  side: "away",
  player: "C. Ronaldo",
  player_id: 19518,
  assist: null,
  assist_id: null,
  type: "Goal",
  detail: "Normal Goal",
  comments: null,
  ...over,
});
const RONALDO_OFF = ev({
  seq: 8,
  minute: 77,
  type: "subst",
  detail: "Substitution 2",
  assist: "K. Coman",
  assist_id: 502,
});

const ctxWith = (events: MatchEvent[]): MatchCtx => {
  const ctx = phaseCtx("finished");
  const data = { ...ctx.center.data, events: { status: "ok", data: events, reason: null } };
  return {
    ...ctx,
    match: {
      ...ctx.match,
      home: { ...ctx.match.home, name: "Al-Ahli Jeddah" },
      away: { ...ctx.match.away, name: "Al-Nassr" },
    },
    score: { home: 0, away: 1 },
    center: { ...ctx.center, data },
  } as MatchCtx;
};

describe("«Cómo fue el partido»", () => {
  const words = (events: MatchEvent[]) =>
    renderToStaticMarkup(<EventsBlock ctx={ctxWith(events)} />)
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ");

  test("without a line-up: Coman comes on, Ronaldo goes off", () => {
    const out = words([ev({}), RONALDO_OFF]);
    // whose change it is, the crest at the end of the row says (UX-505)
    expect(out).toContain("Entra K. Coman Sale C. Ronaldo");
    expect(out).not.toContain("Entra C. Ronaldo");
  });

  test("in English", () => {
    setLocale("en");
    expect(words([ev({}), RONALDO_OFF])).toContain("K. Coman comes on C. Ronaldo off");
  });

  test("a man the list does not name says so, and nothing is made up of who goes off", () => {
    const out = words([ev({ ...RONALDO_OFF, player: null, player_id: null, assist: null })]);
    expect(out).toContain("Entra Jugador sin identificar");
    expect(out).not.toContain("Sale ");
  });
});

describe("the marks beside the names", () => {
  test("the one who goes off and the one who comes on, each with the minute", () => {
    const marks = marksByPlayer([ev({}), RONALDO_OFF]);
    expect(marks.get(19518)).toMatchObject({ goals: 1, subOut: "77'", subIn: null });
    expect(marks.get(502)).toMatchObject({ goals: 0, subIn: "77'", subOut: null });
  });

  test("Alineaciones: ↓ in the eleven, ↑ on the bench", async () => {
    const ctx = ctxWith([ev({}), RONALDO_OFF]);
    const man = (player_id: number, name: string, starter: boolean) => ({
      player_id,
      provider_player_id: player_id,
      name,
      number: starter ? 7 : 11,
      position: "F",
      grid: null,
      starter,
      season: null,
    });
    const lineups = {
      status: "ok",
      reason: null,
      data: [
        {
          side: "away",
          formation: "4-4-2",
          coach: null,
          players: [man(19518, "C. Ronaldo", true), man(502, "K. Coman", false)],
        },
      ],
    };
    const html = await renderPage(
      <LineupsTab
        ctx={
          { ...ctx, center: { ...ctx.center, data: { ...ctx.center.data, lineups } } } as MatchCtx
        }
      />,
    );
    const said = html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'");
    expect(said).toMatch(/↓\s*77'/);
    expect(said).toMatch(/↑\s*77'/);
  });
});
