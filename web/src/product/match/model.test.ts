/// <reference types="bun" />
/**
 * The Match Center's logic on small, real-shaped payloads: which price is best and how
 * lines pair up, what the live state says, how goals are credited, and the form order.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import type { MarketQuote } from "@/lib/api/v1/types";
import type {
  Absence,
  LineupPlayer,
  LiveQuote,
  LiveState,
  MatchCenter,
  MatchEvent,
  TeamLineup,
} from "@/lib/api/v1/types_center";
import {
  absenceReason,
  askAgainFor,
  bestPrices,
  currentQuotes,
  eventKind,
  goalCredit,
  h2hSummary,
  keyAbsences,
  lastFive,
  liveMarkets,
  lastSeen,
  liveSnapshot,
  marketBoards,
  matchPhase,
  pastItsHour,
  phaseSeen,
  normalizeStatus,
  pitchMinHeight,
  pitchSpots,
  priceRows,
  roundLabel,
  scorerName,
  shownScore,
  statRows,
  timeline,
  visibleRows,
} from "./model";

afterEach(() => setLocale("es"));

function quote(p: Partial<MarketQuote>): MarketQuote {
  return {
    bookmaker_id: 1,
    bookmaker: "Book A",
    market_key: "1X2",
    selection: "Home",
    line: "0.00",
    odds_decimal: "2.000",
    implied_probability: "0.5",
    captured_at: "2026-10-03T17:00:00Z",
    minutes_to_ko: 60,
    source: "prematch",
    payload_hash: "h",
    ...p,
  };
}

function state(p: Partial<LiveState>): LiveState {
  return {
    observed_at: "2026-10-03T18:00:00Z",
    source: "fixture_feed",
    status: "1H",
    elapsed: 10,
    extra: null,
    goals_home: 0,
    goals_away: 0,
    ...p,
  };
}

function event(p: Partial<MatchEvent>): MatchEvent {
  return {
    seq: 0,
    minute: 10,
    extra_minute: null,
    side: "home",
    player: "Player",
    player_id: null,
    assist: null,
    type: "Goal",
    detail: "Normal Goal",
    comments: null,
    ...p,
  };
}

function player(p: Partial<LineupPlayer>): LineupPlayer {
  return {
    provider_player_id: 1,
    player_id: 1,
    name: "P",
    number: 1,
    position: "G",
    grid: "1:1",
    starter: true,
    ...p,
  };
}

describe("phase and live state", () => {
  test("the phase follows the status group; a kicked-off fixture still marked NS awaits its result", () => {
    expect(matchPhase({ status_group: "live", awaiting_result: false })).toBe("live");
    expect(matchPhase({ status_group: "scheduled", awaiting_result: true })).toBe("awaiting");
    expect(matchPhase({ status_group: "scheduled", awaiting_result: false })).toBe("scheduled");
    expect(matchPhase({ status_group: "postponed", awaiting_result: false })).toBe("postponed");
    // The API's phase (fbi.core.match_state) wins: a suspension is in play, an abandoned or
    // awarded match is neither cancelled nor finished.
    expect(
      matchPhase({ status_group: "postponed", awaiting_result: false, phase: "suspended" }),
    ).toBe("live");
    expect(
      matchPhase({ status_group: "cancelled", awaiting_result: false, phase: "abandoned" }),
    ).toBe("abandoned");
    expect(
      matchPhase({ status_group: "cancelled", awaiting_result: false, phase: "not_played" }),
    ).toBe("not_played");
    expect(matchPhase({ status_group: "live", awaiting_result: true, phase: "awaiting" })).toBe(
      "awaiting",
    );
  });

  test("a match seen in play is live, though its record has not been read again since it began", () => {
    // 30 Dec, the final of Costa Rica: 12 minutes played, «NS» on its record and only the odds following it.
    const now = Date.parse("2026-12-31T02:13:20Z");
    const seen = (status: string, at = "2026-12-31T02:13:12Z") =>
      lastSeen({
        live_states: {
          status: "ok",
          data: [
            state({ observed_at: at, source: "odds_feed", status, elapsed: 12 }),
            state({ observed_at: "2026-12-31T00:32:09Z", status: "NS", elapsed: null }),
          ],
        } as MatchCenter["live_states"],
      });
    const record = { status_group: "scheduled", awaiting_result: false } as const;
    expect(phaseSeen({ ...record, phase: "scheduled" }, seen("First Half"), now)).toBe("live");
    expect(phaseSeen({ ...record, phase: "awaiting" }, seen("Halftime"), now)).toBe("live");
    // over, not begun, or seen too long ago: what its record says
    expect(phaseSeen({ ...record, phase: "awaiting" }, seen("Match Finished"), now)).toBe(
      "awaiting",
    );
    expect(phaseSeen({ ...record, phase: "scheduled" }, seen("Not Started"), now)).toBe(
      "scheduled",
    );
    const old = seen("Second Half", "2026-12-31T02:08:00Z");
    expect(phaseSeen({ ...record, phase: "awaiting" }, old, now)).toBe("awaiting");
    // and what its record already knows is not undone
    expect(phaseSeen({ ...record, phase: "finished" }, seen("Second Half"), now)).toBe("finished");
    expect(phaseSeen({ ...record, phase: "postponed" }, seen("First Half"), now)).toBe("postponed");
    expect(phaseSeen({ ...record, phase: "scheduled" }, null, now)).toBe("scheduled");
    expect(lastSeen(null)).toBeNull();
  });

  test("past its hour and with nobody saying it began, its sheet never says it has not begun (UX-646)", () => {
    const none = (code: string) => ({ status: "empty", data: [], reason: "x", code });
    const sheet = {
      events: none("not_started"),
      statistics: none("not_started"),
      players: none("not_started"),
      lineups: none("lineups_not_published"),
      form: none("no_form"),
    } as unknown as MatchCenter;
    const codes = (c: MatchCenter) =>
      [c.events, c.statistics, c.players, c.lineups, c.form].map((part) => part.code);
    expect(codes(pastItsHour(sheet, "awaiting"))).toEqual([
      "no_events",
      "no_detail_yet",
      "no_detail_yet",
      "lineups_none",
      "no_form",
    ]);
    expect(pastItsHour(sheet, "scheduled")).toBe(sheet);
    // what did arrive stays as it came
    const some = {
      ...sheet,
      events: { status: "ok", data: [{}], code: null },
    } as unknown as MatchCenter;
    expect(pastItsHour(some, "awaiting").events).toBe(some.events);
  });

  test("the odds feed's spelled-out states map to the short codes", () => {
    expect(normalizeStatus("Halftime")).toBe("HT");
    expect(normalizeStatus("Second Half")).toBe("2H");
    expect(normalizeStatus("1H")).toBe("1H");
  });

  test("minute from the newest observation, score from the newest one that has it", () => {
    const snap = liveSnapshot([
      state({ observed_at: "2026-10-03T18:40:00Z", status: "1H", elapsed: 40, goals_home: 1 }),
      state({
        observed_at: "2026-10-03T18:48:00Z",
        source: "odds_feed",
        status: "Halftime",
        elapsed: 45,
        goals_home: null,
        goals_away: null,
      }),
    ]);
    expect(snap?.status).toBe("HT");
    expect(snap?.elapsed).toBe(45);
    expect(snap?.goals).toEqual({ home: 1, away: 0 });
    expect(liveSnapshot([])).toBeNull();
  });

  test("a state observed before kick-off carries no score (the odds feed's 'Not Started' 0-0)", () => {
    // 12 Oct, Livyi Bereh - Zorya Luhansk: past kick-off, the provider silent ("TBD"), the odds feed "Not Started".
    const snap = liveSnapshot([
      state({
        observed_at: "2026-10-12T08:45:36Z",
        status: "NS",
        goals_home: null,
        goals_away: null,
      }),
      state({
        observed_at: "2026-10-12T10:13:36Z",
        status: "TBD",
        goals_home: null,
        goals_away: null,
      }),
      state({
        observed_at: "2026-10-12T10:37:31Z",
        source: "odds_feed",
        status: "Not Started",
        elapsed: 0,
        goals_home: 0,
        goals_away: 0,
      }),
    ]);
    expect(snap?.status).toBe("NS");
    expect(snap?.goals).toBeNull();
    // Once the ball is kicked, the same feed's goals count.
    const played = liveSnapshot([
      state({
        observed_at: "2026-10-12T10:40:00Z",
        source: "odds_feed",
        status: "First Half",
        elapsed: 3,
        goals_home: 0,
        goals_away: 0,
      }),
    ]);
    expect(played?.goals).toEqual({ home: 0, away: 0 });
  });

  test("live shows the in-play score, else the recorded one; nothing before kick-off", () => {
    const score = {
      home: 2,
      away: 1,
      ht_home: 1,
      ht_away: 0,
      et_home: null,
      et_away: null,
      pen_home: null,
      pen_away: null,
      outcome_1x2: "Home" as const,
      total_goals: 3,
      btts: true,
      source_payload_hash: null,
      source_fetched_at: null,
    };
    const live = { status: "2H", elapsed: 70, extra: null, goals: { home: 1, away: 1 }, at: "x" };
    expect(shownScore({ score: null }, live, "live")).toEqual({ home: 1, away: 1 });
    expect(shownScore({ score }, null, "finished")).toEqual({ home: 2, away: 1 });
    expect(shownScore({ score: null }, null, "live")).toBeNull();
    expect(shownScore({ score }, live, "scheduled")).toBeNull();
  });
});

describe("current quotes: the newest capture only (R5)", () => {
  const NOW = "2026-10-03T17:00:00Z";
  const quotes = [
    // the newest capture: its quotes a few seconds to a few minutes apart
    quote({
      bookmaker_id: 1,
      bookmaker: "A",
      selection: "Home",
      odds_decimal: "2.10",
      captured_at: NOW,
    }),
    quote({
      bookmaker_id: 2,
      bookmaker: "B",
      selection: "Home",
      odds_decimal: "2.20",
      captured_at: "2026-10-03T16:56:30Z",
    }),
    quote({
      bookmaker_id: 2,
      bookmaker: "B",
      selection: "Draw",
      odds_decimal: "3.30",
      captured_at: "2026-10-03T16:50:00Z",
    }),
    // C withdrew its price: its last quote is older, and higher - it must not win
    quote({
      bookmaker_id: 3,
      bookmaker: "C",
      selection: "Home",
      odds_decimal: "2.80",
      captured_at: "2026-10-03T15:00:00Z",
    }),
    // a market only an old capture priced
    quote({
      bookmaker_id: 3,
      bookmaker: "C",
      market_key: "BTTS",
      selection: "Yes",
      odds_decimal: "1.90",
      captured_at: "2026-10-03T15:00:00Z",
    }),
    // in play: another source, never mixed in, and never the newest of the pre-match ones
    quote({
      bookmaker_id: 9,
      bookmaker: "Z",
      selection: "Home",
      odds_decimal: "9.00",
      source: "live",
      captured_at: "2026-10-03T19:00:00Z",
    }),
  ];

  test("an older, higher quote of a bookmaker that withdrew does not stand as the best price", () => {
    const current = currentQuotes(quotes, "prematch");
    expect(current.map((q) => q.bookmaker).sort()).toEqual(["A", "B", "B"]);
    const home = bestPrices(current, "prematch").find((p) => p.selection === "Home");
    expect(home?.odds).toBe("2.20");
    expect(home?.bookmaker).toBe("B");
    expect(home?.books).toBe(2);
    // without the filter, the withdrawn price would have won
    expect(bestPrices(quotes, "prematch").find((p) => p.selection === "Home")?.odds).toBe("2.80");
  });

  test("ten minutes from the newest capture is still current; a second more is not", () => {
    const edge = [
      quote({ bookmaker_id: 1, captured_at: NOW }),
      quote({ bookmaker_id: 2, captured_at: "2026-10-03T16:50:00Z" }),
      quote({ bookmaker_id: 3, captured_at: "2026-10-03T16:49:59Z" }),
    ];
    expect(currentQuotes(edge, "prematch").map((q) => q.bookmaker_id)).toEqual([1, 2]);
  });

  test("a market left without a current quote is not made up: it is not on any board", () => {
    const boards = marketBoards(currentQuotes(quotes, "prematch"), "prematch");
    expect(boards.map((b) => b.market)).toEqual(["1X2"]);
  });

  test("nothing to read: nothing current", () => {
    expect(currentQuotes([], "prematch")).toEqual([]);
    expect(
      currentQuotes(
        quotes.filter((q) => q.source === "live"),
        "prematch",
      ),
    ).toEqual([]);
    expect(currentQuotes(quotes, "live").map((q) => q.bookmaker)).toEqual(["Z"]);
  });
});

describe("best prices across bookmakers", () => {
  const quotes = [
    quote({ bookmaker_id: 1, bookmaker: "A", selection: "Home", odds_decimal: "2.10" }),
    quote({ bookmaker_id: 2, bookmaker: "B", selection: "Home", odds_decimal: "2.25" }),
    quote({ bookmaker_id: 3, bookmaker: "C", selection: "Home", odds_decimal: "2.20" }),
    quote({ bookmaker_id: 1, bookmaker: "A", selection: "Draw", odds_decimal: "3.40" }),
    quote({
      bookmaker_id: 9,
      bookmaker: "Z",
      selection: "Home",
      odds_decimal: "9.00",
      source: "live",
    }),
  ];

  test("the highest price wins, with who offers it and how many quote it", () => {
    const home = bestPrices(quotes, "prematch").find((p) => p.selection === "Home");
    expect(home?.odds).toBe("2.25");
    expect(home?.bookmaker).toBe("B");
    expect(home?.books).toBe(3);
  });

  test("in-play quotes never mix into the pre-match prices", () => {
    expect(bestPrices(quotes, "live").map((p) => p.odds)).toEqual(["9.00"]);
  });

  test("Asian handicap: home -1.5 and away +1.5 are the same row", () => {
    const rows = priceRows("AH", [
      { selection: "Home", line: -1.5 },
      { selection: "Away", line: 1.5 },
      { selection: "Home", line: -0.5 },
    ]);
    expect(rows.map((r) => r.line)).toEqual([-1.5, -0.5]);
    expect(rows[0]?.cells.every((c) => c !== null)).toBe(true);
    expect(rows[1]?.cells[1]).toBeNull();
  });

  test("the main over/under line is the most balanced one, shown in a window around it", () => {
    const table: Array<[string, string, string]> = [
      ["1.50", "1.20", "4.50"],
      ["2.50", "1.80", "2.00"],
      ["3.50", "2.90", "1.40"],
    ];
    const ou = table.flatMap(([line, over, under]) => [
      quote({ market_key: "OU", selection: "Over", line, odds_decimal: over }),
      quote({ market_key: "OU", selection: "Under", line, odds_decimal: under }),
    ]);
    const board = marketBoards(ou, "prematch").find((b) => b.market === "OU");
    expect(board?.rows[board.main]?.line).toBe(2.5);
    // a quarter line is two bets in one: it opens the market only when there is no other (UX-577)
    const quarter = [
      quote({ market_key: "OU", selection: "Over", line: "2.25", odds_decimal: "1.90" }),
      quote({ market_key: "OU", selection: "Under", line: "2.25", odds_decimal: "1.90" }),
    ];
    const opens = (quotes: MarketQuote[]) => {
      const b = marketBoards(quotes, "prematch").find((x) => x.market === "OU");
      return b?.rows[b.main]?.line;
    };
    expect(opens([...ou, ...quarter])).toBe(2.5);
    expect(opens(quarter)).toBe(2.25);
    expect(visibleRows([1, 2, 3, 4, 5, 6, 7, 8], 7, false)).toEqual([4, 5, 6, 7, 8]);
    expect(visibleRows([1, 2, 3, 4, 5, 6, 7, 8], 0, false)).toEqual([1, 2, 3, 4, 5]);
    expect(visibleRows([1, 2, 3], 1, false)).toEqual([1, 2, 3]);
  });
});

describe("in-play prices", () => {
  function lq(p: Partial<LiveQuote>): LiveQuote {
    return {
      market_key: "OU",
      provider_bet_id: 36,
      selection: "Over",
      line: "2.50",
      odds: "1.90",
      suspended: false,
      main_line: null,
      captured_at: "2026-10-03T18:40:00Z",
      minute: 40,
      ...p,
    };
  }

  test("a line withdrawn on both sides is dropped; the flagged main line is kept first", () => {
    const m = liveMarkets([
      lq({ line: "1.50", odds: null }),
      lq({ line: "1.50", selection: "Under", odds: null }),
      lq({ line: "2.75", main_line: true }),
      lq({ line: "2.75", selection: "Under", odds: "1.85", main_line: true }),
      lq({ market_key: null, selection: "Other" }),
    ]);
    expect(m.map((x) => x.market)).toEqual(["OU"]);
    const ou = m[0];
    expect(ou?.rows.map((r) => r.line)).toEqual([2.75]);
    expect(ou?.main).toBe(0);
  });
});

describe("events", () => {
  test("kinds from the provider's type and detail", () => {
    expect(eventKind({ type: "Goal", detail: "Own Goal" })).toBe("ownGoal");
    expect(eventKind({ type: "Goal", detail: "Missed Penalty" })).toBe("missedPenalty");
    expect(eventKind({ type: "Card", detail: "Second Yellow card" })).toBe("secondYellow");
    expect(eventKind({ type: "subst", detail: "Substitution 1" })).toBe("sub");
    expect(eventKind({ type: "Var", detail: "Goal cancelled" })).toBe("var");
  });

  test("an own goal is credited the way that matches the score", () => {
    const events = [
      event({ seq: 1, minute: 20, side: "home" }),
      event({ seq: 2, minute: 60, side: "away", detail: "Own Goal" }),
    ];
    const asOther = goalCredit(events, { home: 2, away: 0 });
    expect(asOther.reliable).toBe(true);
    expect(asOther.credit.get(2)).toBe("home");
    const asFiled = goalCredit(events, { home: 1, away: 1 });
    expect(asFiled.credit.get(2)).toBe("away");
    const unknown = goalCredit(events, null);
    expect(unknown.reliable).toBe(false);
    expect(unknown.credit.has(2)).toBe(false);
  });

  test("timeline: half-time mark between the halves, running score when it adds up", () => {
    const items = timeline(
      [event({ seq: 1, minute: 30 }), event({ seq: 2, minute: 70, side: "away" })],
      {
        score: { home: 1, away: 1 },
        halfTime: { home: 1, away: 0 },
        reachedHalfTime: true,
        reachedExtraTime: false,
        finished: true,
        newestFirst: false,
      },
    );
    expect(items.map((i) => (i.kind === "divider" ? i.label : i.event.seq))).toEqual([
      1,
      "ht",
      2,
      "ft",
    ]);
    const second = items[2];
    expect(second?.kind === "event" ? second.running : null).toEqual({ home: 1, away: 1 });
  });
});

describe("important absences", () => {
  const abs = (
    over: Partial<Absence> & { lineups?: number; goals?: number; of?: number },
  ): Absence => {
    const { lineups = 0, goals = 0, of = 10, ...rest } = over;
    return {
      side: "home",
      player: "X",
      player_id: 1,
      type: "Missing Fixture",
      reason: "Injury",
      position: "Midfielder",
      season: {
        appearances: lineups,
        lineups,
        minutes: null,
        goals,
        assists: 0,
        yellow_cards: 0,
        red_cards: 0,
        team_matches: of,
        observed_at: "2026-10-01T00:00:00Z",
      },
      ...rest,
    };
  };

  test("a starting keeper, the team's top scorer among the absent and a regular starter; not a bench player", () => {
    const keeper = abs({ position: "Goalkeeper", lineups: 9 });
    const scorer = abs({ player_id: 2, lineups: 4, goals: 5 });
    const starter = abs({ player_id: 3, lineups: 8 });
    const bench = abs({ player_id: 4, lineups: 1 });
    const lesser = abs({ player_id: 5, lineups: 4, goals: 3 });
    const marks = keyAbsences([keeper, scorer, starter, bench, lesser]);
    expect(marks.get(keeper)).toBe("keeper");
    expect(marks.get(scorer)).toBe("scorer");
    expect(marks.get(starter)).toBe("starter");
    expect(marks.has(bench)).toBe(false);
    expect(marks.has(lesser)).toBe(false);
  });

  test("without his season there is nothing to say, and each team is read on its own", () => {
    const bare = abs({});
    delete (bare as { season?: unknown }).season;
    const away = abs({ side: "away", goals: 3, lineups: 1 });
    const marks = keyAbsences([bare, away]);
    expect(marks.has(bare)).toBe(false);
    expect(marks.get(away)).toBe("scorer");
  });
});

describe("form, head to head, line-ups", () => {
  test("the last five, oldest first, from the stored matches", () => {
    const chips = lastFive(
      {
        side: "home",
        team: "A",
        matches: ["W", "L", "D", "W", "W", "L"].map((result, i) => ({
          fixture_id: i,
          kickoff_at: `2026-09-${String(28 - i).padStart(2, "0")}T18:00:00Z`,
          opponent: `T${i}`,
          venue: "H" as const,
          goals_for: 1,
          goals_against: 0,
          result: result as "W" | "D" | "L",
        })),
      },
      undefined,
    );
    // Newest is W (28 Sep); the oldest of the five is W (24 Sep).
    expect(chips.map((c) => c.result)).toEqual(["W", "W", "D", "L", "W"]);
  });

  test("the table's form string is newest first, so it is reversed", () => {
    const chips = lastFive(undefined, {
      side: "home",
      team: "A",
      rank: 1,
      points: 3,
      played: 1,
      wins: 1,
      draws: 0,
      losses: 0,
      goals_for: 1,
      goals_against: 0,
      form: "LWDWW",
      group: null,
      snapshot_at: "x",
      before_kickoff: true,
    });
    expect(chips.map((c) => c.result)).toEqual(["W", "W", "D", "W", "L"]);
  });

  test("head to head counts wins by team, wherever they played", () => {
    const row = (home: string, away: string, gh: number, ga: number) => ({
      fixture_id: gh * 10 + ga,
      kickoff_at: "2025-01-01T00:00:00Z",
      competition: "L",
      home,
      away,
      goals_home: gh,
      goals_away: ga,
      regulation_goals_home: gh,
      regulation_goals_away: ga,
      after_extra_time: false,
      penalties_home: null,
      penalties_away: null,
      scope: "same_competition" as const,
      home_side_was: "home" as const,
      weight: 1,
    });
    expect(
      h2hSummary([row("A", "B", 2, 0), row("B", "A", 1, 0), row("B", "A", 1, 1)], "A", "B"),
    ).toEqual({ homeWins: 1, draws: 1, awayWins: 1, counted: 3 });
    // 3-2 after extra time, 2-2 at 90 minutes: a draw, as in the packet the AI reads
    const aet = { ...row("A", "B", 3, 2), regulation_goals_home: 2, regulation_goals_away: 2 };
    expect(h2hSummary([aet], "A", "B")).toEqual({ homeWins: 0, draws: 1, awayWins: 0, counted: 1 });
  });

  test("the away side is mirrored on the pitch; no grid, no pitch", () => {
    const lineup = (side: "home" | "away"): TeamLineup => ({
      side,
      formation: "1-2",
      coach: null,
      players: [
        player({ provider_player_id: 1, grid: "1:1" }),
        player({ provider_player_id: 2, grid: "2:1", position: "D" }),
        player({ provider_player_id: 3, grid: "2:2", position: "D" }),
      ],
    });
    const home = pitchSpots(lineup("home"), "bottom");
    const away = pitchSpots(lineup("away"), "top");
    expect(home?.find((s) => s.player.provider_player_id === 2)?.x).toBe(25);
    expect(away?.find((s) => s.player.provider_player_id === 2)?.x).toBe(75);
    expect(home?.find((s) => s.player.provider_player_id === 1)?.y).toBe(93);
    expect(away?.find((s) => s.player.provider_player_id === 1)?.y).toBe(7);
    const noGrid = lineup("home");
    noGrid.players.push(player({ provider_player_id: 4, grid: null }));
    expect(pitchSpots(noGrid, "bottom")).toBeNull();
  });

  test("every line of the pitch has room for its figures and its names, whatever the formations (UX-436)", () => {
    const side = (rows: number[]): TeamLineup => ({
      side: "home",
      formation: rows.join("-"),
      coach: null,
      players: [1, ...rows].flatMap((n, r) =>
        Array.from({ length: n }, (_, c) =>
          player({ provider_player_id: r * 10 + c, grid: `${r + 1}:${c + 1}` }),
        ),
      ),
    });
    const shapes = [
      [4, 2, 3, 1],
      [4, 4, 2],
      [3, 5, 2],
      [4, 1, 2, 1, 2],
      [5, 4, 1],
    ];
    for (const a of shapes) {
      for (const b of shapes) {
        const home = pitchSpots(side(a), "bottom")!;
        const away = pitchSpots(side(b), "top")!;
        const height = pitchMinHeight(home, away);
        const lines = [...new Set([...home, ...away].map((s) => s.y))].sort((x, y) => x - y);
        for (let i = 1; i < lines.length; i++) {
          expect(((lines[i]! - lines[i - 1]!) / 100) * height).toBeGreaterThanOrEqual(46.9);
        }
        // the goalkeepers' own, whole inside the pitch
        expect((lines[0]! / 100) * height).toBeGreaterThan(23);
      }
    }
    expect(pitchSpots(side([4, 3, 3]), "bottom")!.map((s) => s.line)).toEqual([
      1, 4, 4, 4, 4, 3, 3, 3, 3, 3, 3,
    ]);
  });
});

describe("labels", () => {
  test("rounds in the reader's language", () => {
    setLocale("es");
    expect(roundLabel("Regular Season - 31")).toBe("Fecha 31");
    expect(roundLabel("Clausura - 11")).toBe("Clausura · Fecha 11");
    // UX-309: the Colombian cuadrangular, seen in production as «Clausura - Quadrangular · Jornada 5»
    expect(roundLabel("Clausura - Quadrangular - 5")).toBe("Clausura · Cuadrangular · Fecha 5");
    expect(roundLabel("Group Stage")).toBe("Fase de grupos");
    expect(roundLabel("Group A - 2")).toBe("Grupo A · Fecha 2");
    setLocale("en");
    expect(roundLabel("Regular Season - 9")).toBe("Matchday 9");
    expect(roundLabel("Something New")).toBe("Something New");
    expect(roundLabel(null)).toBeNull();
  });

  test("the phases that were still in English, seen from August to December (UX-352)", () => {
    setLocale("es");
    const said = [
      ["Championship Group - 10", "Grupo por el título · Fecha 10"],
      ["Relegation Group - 9", "Grupo por la permanencia · Fecha 9"],
      ["Promotion Group - 6", "Grupo por el ascenso · Fecha 6"],
      ["Placement Group - 6", "Grupo intermedio · Fecha 6"],
      ["League Phase - 6", "Fase liga · Fecha 6"],
      ["Group North - 7", "Grupo Norte · Fecha 7"],
      ["2nd Phase - 26", "Segunda fase · Fecha 26"],
      ["Super Final", "Superfinal"],
      ["Club Friendly", "Amistoso de clubes"],
      ["Playoff round", "Ronda de play-offs"],
      ["3rd Round Qualifying Replays", "Ronda previa 3 · desempate"],
    ] as const;
    for (const [round, words] of said) expect(roundLabel(round)).toBe(words);
    // a competition that repeats its own name as the stage says it once
    const repeated = "Caf Confederation Cup - 2";
    expect(roundLabel(repeated, "CAF Confederation Cup")).toBe("Fecha 2");
    // the competition's name is already the reader's (UX-354)
    expect(roundLabel("World Cup - 2", "Mundial")).toBe("Fecha 2");
    expect(roundLabel("National League North - 24", "National League - North")).toBe("Fecha 24");
    expect(roundLabel(repeated)).toBe("Caf Confederation Cup · Fecha 2");
  });

  test("cup rounds by the teams left, and the league stage of the continental cups", () => {
    setLocale("es");
    expect(roundLabel("Round of 128")).toBe("1/64 de final");
    expect(roundLabel("Round of 64")).toBe("1/32 de final");
    expect(roundLabel("Round of 16")).toBe("Octavos de final");
    expect(roundLabel("League Stage - 4")).toBe("Fase liga · Fecha 4");
    expect(roundLabel("Knockout Round Play-offs")).toBe("Play-offs de eliminatoria");
    setLocale("en");
    expect(roundLabel("Round of 128")).toBe("Round of 128");
    expect(roundLabel("League Stage - 4")).toBe("League stage · Matchday 4");
    setLocale("es");
  });

  test("absence reasons fall into a few plain categories", () => {
    expect(absenceReason("Knee Injury")).toBe("injury");
    expect(absenceReason("Suspended")).toBe("suspension");
    expect(absenceReason("Yellow Cards")).toBe("suspension");
    expect(absenceReason("Illness")).toBe("illness");
    // UX-410: «Achilles» holds «ill»: it was told as an illness
    expect(absenceReason("Achilles Tendon Injury")).toBe("injury");
    expect(absenceReason("Achilles Tendon Problems")).toBe("injury");
    for (const hurt of [
      "Knee Injury - ACL",
      "Broken Collarbone",
      "Dead Leg",
      "Gashed Leg",
      "Wound",
      "Contusion",
      "Operation",
      "Hernia",
      "Tendonitis",
    ])
      expect(absenceReason(hurt)).toBe("injury");
    for (const ill of ["Virus", "Appendicitis", "Tonsillitis", "Stomach Disorder"])
      expect(absenceReason(ill)).toBe("illness");
    expect(absenceReason("Doping")).toBe("suspension");
    for (const other of ["Loan Agreement", "Rest", "Coach's Decision", "International duty"])
      expect(absenceReason(other)).toBe("other");
    expect(absenceReason(null)).toBe("other");
  });

  test("compact scorer names and stat rows that skip what nobody reported", () => {
    expect(scorerName("Jesse van de Haar")).toBe("van de Haar");
    expect(scorerName("J. Nap")).toBe("Nap");
    expect(scorerName("Neymar")).toBe("Neymar");
    const rows = statRows([
      {
        side: "home",
        shots: 6,
        shots_on_target: 4,
        shots_off_target: null,
        shots_blocked: null,
        shots_inside_box: null,
        shots_outside_box: null,
        corners: null,
        fouls: null,
        offsides: null,
        yellow_cards: null,
        red_cards: null,
        saves: null,
        possession_pct: "46.00",
        passes: 200,
        passes_accurate: 150,
        expected_goals: null,
        fetched_at: "x",
      },
    ]);
    expect(rows.map((r) => r.key)).toEqual([
      "possession",
      "shots",
      "shotsOnTarget",
      "passes",
      "passesAccurate",
      "passAccuracy",
    ]);
    expect(rows.find((r) => r.key === "passAccuracy")?.home).toBe(75);
  });
});

describe("a player's name on the pitch (lámina P07)", () => {
  test("«J. Viáfara»: a full name abbreviated, an abbreviated one kept", async () => {
    const { pitchName } = await import("./model");
    expect(pitchName("D. Larrubia")).toBe("D. Larrubia");
    expect(pitchName("David Larrubia")).toBe("D. Larrubia");
    expect(pitchName("Ángel Recio")).toBe("Á. Recio");
    expect(pitchName("Chupe")).toBe("Chupe");
    expect(pitchName(null)).toBe("");
    // IA-350: a name stored with an entity is read as plain text first
    expect(pitchName("A. N&apos;Diaye")).toBe("A. N'Diaye");
    expect(pitchName("Wilfred N&apos;Didi")).toBe("W. N'Didi");
  });
});

test("a match in play is asked for as often as the live board, and one that is over is not (UX-565)", () => {
  const minute = 60_000;
  expect(askAgainFor("live", -30 * minute)).toBe(live.liveBoard.refetchInterval);
  expect(live.liveBoard.refetchInterval).toBeLessThan(20_000); // it is read every 20 seconds
  expect(askAgainFor("finished", -120 * minute)).toBe(false);
  expect(askAgainFor("scheduled", 74 * minute)).toBe(minute); // the line-ups are on their way
  expect(askAgainFor("scheduled", 300 * minute)).toBe(2 * minute);
  expect(askAgainFor(undefined, NaN)).toBe(2 * minute); // nothing is known yet
});
