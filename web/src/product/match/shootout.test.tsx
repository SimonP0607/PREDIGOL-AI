/// <reference types="bun" />
/**
 * UX-398: the kicks of a shoot-out are not goals of the match.
 *
 * The provider files each kick as a goal of the 120th minute («Penalty» or «Missed Penalty», with «Penalty Shootout» as its comment and the
 * round as its added time). The web read them as goals: the header of the Copa Colombia's final of 19-dec-2026 (Once Caldas 1-0 América
 * de Cali, 4-3 on penalties) listed «Moreno 120+1' (pen.)», «Barrios 120+3' (pen.)»... under a 1-0, «Cómo fue el partido» told seven
 * «Gol de penalti» after a «Prórroga» that was not played, the running score was gone, and each taker had a goal in the line-ups.
 * The events below are that match's, as production served them on 23-dec-2026.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { MatchEvent, TeamLineup } from "@/lib/api/v1/types_center";
import type { MatchCtx } from "./context";
import { EventsBlock } from "./EventsTimeline";
import { goalCredit, inPlay, isShootout, playedExtraTime, scorers, timeline } from "./model";
import { momentsByPlayer } from "./playerCard";

setLocale("es");
afterEach(() => setLocale("es"));

type Raw = [
  number,
  number,
  number | null,
  "home" | "away",
  string,
  number,
  string | null,
  string,
  string,
  string | null,
];

const SHOOTOUT = "Penalty Shootout";
const RAW: Raw[] = [
  [0, 13, null, "home", "J. Quinones", 253024, "M. Zuleta", "subst", "Substitution 1", null],
  [1, 45, 2, "home", "D. Moreno", 252425, null, "Goal", "Normal Goal", null],
  [2, 46, null, "away", "Y. Quintero", 252545, "J. Murillo", "subst", "Substitution 1", null],
  [3, 58, null, "home", "J. Patino", 256555, null, "Card", "Yellow Card", null],
  [4, 69, null, "home", "D. Moreno", 252425, null, "Card", "Yellow Card", null],
  [5, 72, null, "away", "R. Carrascal", 102068, null, "Card", "Yellow Card", null],
  [6, 78, null, "away", "O. Bertel", 102067, "N. Hernandez", "subst", "Substitution 2", null],
  [7, 78, null, "away", "T. Angel", 102786, "D. Valencia", "subst", "Substitution 3", null],
  [8, 83, null, "home", "A. Colorado", 252544, null, "Card", "Yellow Card", null],
  [9, 83, null, "home", "A. Colorado", 252544, "A. Roa", "subst", "Substitution 2", null],
  [10, 84, null, "away", "R. Carrascal", 102068, "C. Amu", "subst", "Substitution 4", null],
  [11, 84, null, "away", "Y. Guzman", 102071, "J. Palacios", "subst", "Substitution 5", null],
  [12, 90, 2, "home", "M. Zuleta", 252424, "H. Guzman", "subst", "Substitution 3", null],
  [13, 120, 1, "away", "J. Escobar", 102069, null, "Goal", "Penalty", SHOOTOUT],
  [14, 120, 1, "home", "D. Moreno", 252425, null, "Goal", "Penalty", SHOOTOUT],
  [15, 120, 2, "away", "J. Palacios", 102072, null, "Goal", "Missed Penalty", SHOOTOUT],
  [16, 120, 2, "home", "D. Londono", 109780, null, "Goal", "Missed Penalty", SHOOTOUT],
  [17, 120, 3, "away", "N. Hernandez", 102066, null, "Goal", "Missed Penalty", SHOOTOUT],
  [18, 120, 3, "home", "M. Barrios", 252422, null, "Goal", "Penalty", SHOOTOUT],
  [19, 120, 4, "away", "L. Quinones", 260672, null, "Goal", "Penalty", SHOOTOUT],
  [20, 120, 4, "home", "P. Gomez", 252432, null, "Goal", "Penalty", SHOOTOUT],
  [21, 120, 5, "away", "D. Valencia", 102073, null, "Goal", "Penalty", SHOOTOUT],
  [22, 120, 5, "home", "J. Patino", 256555, null, "Goal", "Penalty", SHOOTOUT],
];
const FINAL: MatchEvent[] = RAW.map(
  ([seq, minute, extra_minute, side, player, player_id, assist, type, detail, comments]) => ({
    seq,
    minute,
    extra_minute,
    side,
    player,
    player_id,
    assist,
    type,
    detail,
    comments,
  }),
);
const SCORE = { home: 1, away: 0 };
const NO_LINEUPS: TeamLineup[] = [];

function told(events: readonly MatchEvent[], opts: Partial<Parameters<typeof timeline>[1]> = {}) {
  return timeline(events, {
    score: SCORE,
    halfTime: { home: 1, away: 0 },
    shootout: { home: 4, away: 3 },
    reachedHalfTime: true,
    reachedExtraTime: false,
    finished: true,
    newestFirst: false,
    ...opts,
  });
}

describe("the shoot-out is not the match", () => {
  test("its kicks are told apart by the provider's comment, in any case", () => {
    expect(FINAL.filter(isShootout).map((e) => e.seq)).toEqual([
      13, 14, 15, 16, 17, 18, 19, 20, 21, 22,
    ]);
    expect(inPlay(FINAL)).toHaveLength(13);
    expect(isShootout({ comments: "penalty shootout" })).toBe(true);
    expect(isShootout({ comments: "Penalty confirmed" })).toBe(false);
    expect(isShootout({ comments: null })).toBe(false);
  });

  test("the goals of the match add up to its score again: one, Moreno's", () => {
    const { credit, reliable } = goalCredit(FINAL, SCORE);
    expect(reliable).toBe(true);
    expect([...credit]).toEqual([[1, "home"]]);
  });

  test("the header lists the scorers of the match, never the takers of the shoot-out", () => {
    const goals = scorers(FINAL, SCORE);
    expect(goals.home.map((g) => `${g.name} ${g.minute}`)).toEqual(["D. Moreno 45+2'"]);
    expect(goals.away).toEqual([]);
  });

  test("in the line-ups a taker has no goal: Moreno has his goal and his card, Patino only his card", () => {
    const moments = momentsByPlayer(inPlay(FINAL));
    expect(moments.get(252425)?.map((m) => `${m.kind} ${m.at}`)).toEqual([
      "goal 45+2′",
      "yellow 69′",
    ]);
    expect(moments.get(256555)?.map((m) => m.kind)).toEqual(["yellow"]);
    expect(moments.has(252422)).toBe(false);
    // what the page read before: Moreno with two goals, Barrios with one
    expect(
      momentsByPlayer(FINAL)
        .get(252425)
        ?.filter((m) => m.kind !== "yellow"),
    ).toHaveLength(2);
  });
});

describe("the list of events tells the shoot-out as a stretch of its own", () => {
  test("the match, then the mark of the shoot-out with its result, each kick with the count after it, and the final whistle", () => {
    const items = told(FINAL);
    const shape = items.map((i) =>
      i.kind === "divider" ? i.label : i.kind === "kick" ? `k${i.event.seq}` : i.event.seq,
    );
    expect(shape).toEqual([
      0,
      1,
      "ht",
      2,
      3,
      4,
      5,
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      "pens",
      "k13",
      "k14",
      "k15",
      "k16",
      "k17",
      "k18",
      "k19",
      "k20",
      "k21",
      "k22",
      "ft",
    ]);
    const goal = items[1];
    expect(goal?.kind === "event" ? goal.running : null).toEqual({ home: 1, away: 0 });
    const mark = items.find((i) => i.kind === "divider" && i.label === "pens");
    expect(mark?.kind === "divider" ? mark.score : null).toEqual({ home: 4, away: 3 });
    const kicks = items.flatMap((i) => (i.kind === "kick" ? [i] : []));
    expect(
      kicks.map((k) => `${k.scored ? "in" : "out"} ${k.running.home}-${k.running.away}`),
    ).toEqual([
      "in 0-1",
      "in 1-1",
      "out 1-1",
      "out 1-1",
      "out 1-1",
      "in 2-1",
      "in 2-2",
      "in 3-2",
      "in 3-3",
      "in 4-3",
    ]);
    const end = items[items.length - 1];
    expect(end?.kind === "divider" ? end.score : null).toEqual(SCORE);
  });

  test("while it is being taken, the mark carries the count of the kicks so far", () => {
    const items = told(FINAL.slice(0, 19), { shootout: null, finished: false });
    const mark = items.find((i) => i.kind === "divider" && i.label === "pens");
    expect(mark?.kind === "divider" ? mark.score : null).toEqual({ home: 2, away: 1 });
    expect(items.some((i) => i.kind === "divider" && i.label === "ft")).toBe(false);
  });

  test("a kick opens no extra time; an event of the match after the 90th minute does", () => {
    expect(told(FINAL).some((i) => i.kind === "divider" && i.label === "et")).toBe(false);
    const change: MatchEvent = { ...FINAL[12]!, seq: 30, minute: 105, extra_minute: null };
    const shape = told([...FINAL, change]).map((i) =>
      i.kind === "divider" ? i.label : i.kind === "kick" ? "k" : i.event.seq,
    );
    expect(shape.slice(13, 17)).toEqual([12, "et", 30, "pens"]);
  });

  test("a match with no shoot-out is told as before", () => {
    const items = told(inPlay(FINAL), { shootout: null });
    expect(items.some((i) => i.kind === "kick")).toBe(false);
    expect(items.some((i) => i.kind === "divider" && i.label === "pens")).toBe(false);
  });
});

describe("was extra time played", () => {
  const score = (et: [number | null, number | null], pen: [number | null, number | null]) =>
    ({
      home: 1,
      away: 0,
      ht_home: 1,
      ht_away: 0,
      et_home: et[0],
      et_away: et[1],
      pen_home: pen[0],
      pen_away: pen[1],
    }) as NonNullable<Parameters<typeof playedExtraTime>[0]["score"]>;

  test("a shoot-out alone does not say it: the provider fills 0-0 for an extra time nobody played", () => {
    const colombia = { status_short: "PEN", score: score([0, 0], [4, 3]) };
    const france = { status_short: "PEN", score: score([null, null], [4, 1]) };
    expect(playedExtraTime(colombia, "PEN")).toBe(false);
    expect(playedExtraTime(france, "PEN")).toBe(false);
  });

  test("it ended after it, it is being played, or it had a goal", () => {
    expect(playedExtraTime({ status_short: "AET", score: score([1, 3], [null, null]) }, null)).toBe(
      true,
    );
    expect(playedExtraTime({ status_short: "AET", score: score([0, 0], [null, null]) }, null)).toBe(
      true,
    );
    expect(playedExtraTime({ status_short: "2H", score: null }, "ET")).toBe(true);
    expect(playedExtraTime({ status_short: "2H", score: null }, "BT")).toBe(true);
    expect(playedExtraTime({ status_short: "PEN", score: score([1, 1], [5, 4]) }, "PEN")).toBe(
      true,
    );
    expect(
      playedExtraTime({ status_short: "FT", score: score([null, null], [null, null]) }, "FT"),
    ).toBe(false);
    expect(playedExtraTime({ status_short: "NS", score: null }, null)).toBe(false);
  });
});

describe("«Cómo fue el partido», as the reader sees it", () => {
  const ctx = {
    fixtureId: "7134047",
    phase: "finished",
    live: null,
    score: SCORE,
    match: {
      id: 7134047,
      status_short: "PEN",
      home: { id: 1, name: "Once Caldas", logo_url: null },
      away: { id: 2, name: "América de Cali", logo_url: null },
      score: {
        home: 1,
        away: 0,
        ht_home: 1,
        ht_away: 0,
        et_home: 0,
        et_away: 0,
        pen_home: 4,
        pen_away: 3,
      },
    },
    center: {
      data: {
        events: { status: "ok", data: FINAL, reason: null },
        lineups: { status: "empty", data: [], reason: null },
        live_states: { status: "empty", data: [], reason: null },
      },
      loading: false,
      error: null,
      status: null,
      retry: () => {},
    },
  } as unknown as MatchCtx;

  const lines = (out: string): string[] =>
    [...out.matchAll(/<li\b[^>]*>(.*?)<\/li>/gs)].map((m) =>
      (m[1] ?? "")
        .replace(/<[^>]+>/g, " ")
        .replace(/&#x27;/g, "'")
        .replace(/\s+/g, " ")
        .trim(),
    );

  test("the score beside a goal or a kick goes whole to the next line, never «6–» and «0» apart (UX-414)", () => {
    const html = renderToStaticMarkup(<EventsBlock ctx={ctx} />);
    const scores = [...html.matchAll(/<span class="([^"]*)">· (\d+)–(\d+)<\/span>/g)];
    expect(scores.length).toBe(11); // ten kicks and one goal
    expect(scores.every((m) => (m[1] ?? "").includes("whitespace-nowrap"))).toBe(true);
  });

  test("once over it is a story: from the kick-off to the whistle, the shoot-out in its order; cards and changes one tap away (UX-505)", () => {
    const html = renderToStaticMarkup(<EventsBlock ctx={ctx} />);
    const out = lines(html);
    expect(out).toEqual([
      "1' Empieza el partido",
      "45+2' Gol de D. Moreno · 1–0",
      "45' Descanso · 1–0",
      "Tanda de penaltis · 4–3",
      "Anota J. Escobar · 0–1",
      "Anota D. Moreno · 1–1",
      "Falla J. Palacios · 1–1",
      "Falla D. Londono · 1–1",
      "Falla N. Hernandez · 1–1",
      "Anota M. Barrios · 2–1",
      "Anota L. Quinones · 2–2",
      "Anota P. Gomez · 3–2",
      "Anota D. Valencia · 3–3",
      "Anota J. Patino · 4–3",
      "90' Final · 1–0",
    ]);
    const hidden = FINAL.filter((e) => e.type === "subst" || e.detail === "Yellow Card").length;
    expect(hidden).toBeGreaterThan(3);
    expect(html.replace(/<[^>]+>/g, " ")).toContain(`Ver también tarjetas y cambios (${hidden})`);
    expect(html).not.toMatch(/Gol de penalti|Penalti fallado|Tiempo extra|120\+/);
  });

  test("while it is played, the newest first: the last six, and what came before one tap away (UX-505)", () => {
    const now = { ...ctx, phase: "live", match: { ...ctx.match, status_short: "P" } } as MatchCtx;
    const html = renderToStaticMarkup(<EventsBlock ctx={now} />);
    const out = lines(html);
    expect(out).toEqual([
      "Anota J. Patino · 4–3",
      "Anota D. Valencia · 3–3",
      "Anota P. Gomez · 3–2",
      "Anota L. Quinones · 2–2",
      "Anota M. Barrios · 2–1",
      "Falla N. Hernandez · 1–1",
    ]);
    expect(html).toMatch(/Ver lo que pasó antes \(\d+\)/);
    expect(html).toContain("Lo más reciente arriba");
    expect(html).not.toContain("Empieza el partido");
  });

  test("a match with little to tell has no button: everything is there", () => {
    const few = {
      ...ctx,
      center: {
        ...ctx.center,
        data: {
          ...ctx.center.data,
          events: { status: "ok", data: FINAL.filter((e) => e.type === "Goal").slice(0, 1) },
        },
      },
    } as unknown as MatchCtx;
    expect(renderToStaticMarkup(<EventsBlock ctx={few} />)).not.toContain(
      'data-testid="events-all"',
    );
  });

  test("in English", () => {
    setLocale("en");
    const out = lines(renderToStaticMarkup(<EventsBlock ctx={ctx} />));
    expect(out.slice(-3, -1)).toEqual(["D. Valencia scores · 3–3", "J. Patino scores · 4–3"]);
    expect(out).toContain("N. Hernandez misses · 1–1");
    expect(out).toContain("Penalty shoot-out · 4–3");
  });

  test("after extra time the whistle is at the 120th minute", () => {
    const late: MatchEvent = { ...FINAL[12]!, seq: 30, minute: 105, extra_minute: null };
    const after = {
      ...ctx,
      center: {
        ...ctx.center,
        data: {
          ...ctx.center.data,
          events: { status: "ok", data: [...FINAL, late], reason: null },
        },
      },
    } as unknown as MatchCtx;
    const out = lines(renderToStaticMarkup(<EventsBlock ctx={after} />));
    expect(out.at(-1)).toBe("120' Final · 1–0");
    expect(out).toContain("90' Tiempo extra");
  });
});
