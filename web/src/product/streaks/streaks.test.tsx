/// <reference types="bun" />
/**
 * «Rachas» (UX-522), without a browser: who goes first and who waits behind a number, the kinds that have something, what a row says, what
 * it opens, a match's two sides, Inicio's line, and that no word of the page is a forecast or a price.
 */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import { live } from "@/lib/api/v1/queries";
import type {
  MatchStreaks,
  StreakBoard,
  StreakCompetition,
  StreakEnded,
  StreakKey,
  StreakMatch,
  StreakTeam,
} from "@/lib/api/v1/types_streaks";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import es from "@/locales/es/streaks.json";
import en from "@/locales/en/streaks.json";
import { HomeStreakView } from "./HomeStreak";
import { MatchStreaksView } from "./MatchStreaks";
import { familiesOf, lastOf, split, type FamilyChoice } from "./model";
import { StreakMatchList } from "./StreakPieces";
import { alsoText } from "./row";
import { StreakRow } from "./StreakRow";
import { EndedList, StreaksPage } from "./StreaksPage";

const NOW = Date.parse("2026-12-26T16:00:00Z");

beforeEach(() => {
  setSystemTime(new Date(NOW));
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => {
  setSystemTime();
  setLocale("es");
  setTimeZone("UTC");
});

const badge = (id: number, name: string) => ({ id, name, logo_url: null });
const league = (id: number, name: string, provider: number, group = 4): StreakCompetition => ({
  id,
  name,
  country: null,
  logo_url: null,
  flag_url: null,
  provider_league_id: provider,
  priority_group: group,
});
const BETPLAY = league(1, "Liga BetPlay", 239, 2);
const EGYPT = league(2, "Premier League de Egipto", 233);
const NATIONS = league(3, "UEFA Nations League", 5, 3);

const row = (
  id: number,
  name: string,
  key: StreakKey,
  count: number,
  over: Partial<StreakTeam> = {},
): StreakTeam => ({
  team: badge(id, name),
  league_id: 1,
  next: {
    fixture_id: 900 + id,
    kickoff_at: "2026-12-26T23:10:00Z",
    home: true,
    rival: badge(id + 500, `Rival ${id}`),
    competition_id: 1,
  },
  main: {
    key,
    family: key === "over_25" ? "goals" : "results",
    count,
    open_ended: false,
    last: "0111111111",
    league_rate: 0.68,
  },
  more: [],
  ...over,
});
const board = (teams: StreakTeam[], over: Partial<StreakBoard> = {}): StreakBoard => ({
  window: "today",
  today: teams.length,
  tomorrow: 31,
  week: 60,
  teams,
  leagues: [BETPLAY, EGYPT, NATIONS],
  ended: [],
  ...over,
});
const NOBODY = new Set<number>();
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;|\u00a0/g, " ")
    .replace(/\s+/g, " ")
    .trim();

describe("who goes first", () => {
  const far = row(3, "Al Ahly", "unbeaten", 20, {
    league_id: 2,
    next: { ...row(3, "", "wins", 3).next, competition_id: 2 },
  });
  const teams = [far, row(1, "Bucaramanga", "unbeaten", 9), row(2, "Junior", "over_25", 5)];
  const names = (list: { row: StreakTeam }[]) => list.map((e) => e.row.team.name);

  test("the leagues most people follow, whole and the longest first; the others behind their number", () => {
    const seen = split(board(teams), { family: "all", mine: false, followed: NOBODY });
    expect(names(seen.first)).toEqual(["Bucaramanga", "Junior"]);
    expect(names(seen.rest)).toEqual(["Al Ahly"]);
  });

  test("a team the reader follows goes with the first, whatever its league", () => {
    const seen = split(board(teams), { family: "all", mine: false, followed: new Set([3]) });
    expect(names(seen.first)).toEqual(["Al Ahly", "Bucaramanga", "Junior"]);
    const mine = split(board(teams), { family: "all", mine: true, followed: new Set([3]) });
    expect([names(mine.first), names(mine.rest)]).toEqual([["Al Ahly"], []]);
  });

  test("on a day of small leagues they are the page, and not a button", () => {
    const seen = split(board([far]), { family: "all", mine: false, followed: NOBODY });
    expect([names(seen.first), names(seen.rest)]).toEqual([["Al Ahly"], []]);
  });

  test("a national side has no league: the tournament it plays says where it goes", () => {
    const spain = row(8, "España", "wins", 6, {
      league_id: null,
      next: { ...row(8, "", "wins", 3).next, competition_id: 3 },
    });
    const seen = split(board([spain]), { family: "all", mine: false, followed: NOBODY });
    expect(seen.first[0]!.league?.name).toBe("UEFA Nations League");
  });

  test("only the kinds that have something are offered, in their order", () => {
    expect(familiesOf(board(teams))).toEqual(["results", "goals"]);
    const goals = split(board(teams), {
      family: "goals" as FamilyChoice,
      mine: false,
      followed: NOBODY,
    });
    expect(names(goals.first)).toEqual(["Junior"]);
  });
});

describe("a row", () => {
  test("says how many and of what, the last ten in words, when and against whom", async () => {
    const html = await renderPage(
      <ul>
        <StreakRow
          entry={{ row: row(1, "Bucaramanga", "unbeaten", 9), league: BETPLAY }}
          window="today"
        />
      </ul>,
    );
    const said = words(html);
    expect(said).toContain("Bucaramanga Liga BetPlay 9");
    expect(said).toContain("partidos sin perder");
    expect(said).toContain("Pasó en 9 de sus últimos 10 partidos");
    expect(said).toContain("68 de cada 100");
    expect(said).toContain("contra Rival 1");
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain('data-testid="streak-detail"');
  });

  test("in the week it says the day too", async () => {
    const entry = { row: row(1, "Bucaramanga", "unbeaten", 9), league: BETPLAY };
    const today = words(await renderPage(<StreakRow entry={entry} window="today" />));
    const week = words(await renderPage(<StreakRow entry={entry} window="week" />));
    expect(today).not.toContain("Hoy 18:10");
    expect(week).toContain("Hoy 18:10");
  });

  test("opened: its matches, the league, what else it repeats and the two ways out", async () => {
    const entry = {
      row: row(1, "Bucaramanga", "unbeaten", 9, {
        more: [
          { key: "scoring", count: 8, open_ended: false },
          { key: "wins", count: 3, open_ended: false },
        ],
      }),
      league: BETPLAY,
    };
    const html = await renderPage(<StreakRow entry={entry} window="today" start />, (qc) =>
      qc.setQueryData(live.teamStreak(1, "unbeaten").queryKey, {
        status: "ok",
        data: {
          team: badge(1, "Bucaramanga"),
          key: "unbeaten",
          count: 9,
          open_ended: false,
          matches: [match(1, 2, 1, true)],
        },
      } as never),
    );
    const said = words(html);
    expect(said).toContain("En su liga pasa en 68 de cada 100 partidos.");
    expect(said).toContain("También lleva 8 seguidos marcando y 3 victorias seguidas.");
    expect(html).toContain('href="/matches/901"');
    expect(html).toContain('href="/teams/1"');
    expect(said).toContain("Contrario 1 2-1");
  });

  test("several others are joined as a person would", () => {
    const line = (key: StreakKey, count: number) => ({ key, count, open_ended: false });
    expect(alsoText([line("wins", 3)])).toBe("3 victorias seguidas");
    expect(alsoText([line("wins", 3), line("scoring", 9), line("over_25", 5)])).toBe(
      "3 victorias seguidas, 9 seguidos marcando y 5 seguidos con más de 2,5 goles",
    );
  });

  test("what is not known is not counted as a miss", () => {
    expect(lastOf("1-0111--11")).toEqual({ n: 6, of: 7 });
    expect(lastOf("")).toEqual({ n: 0, of: 0 });
  });
});

const match = (
  n: number,
  scored: number,
  conceded: number,
  happened: boolean | null,
  over: Partial<StreakMatch> = {},
): StreakMatch => ({
  fixture_id: 7000 + n,
  kickoff_at: "2026-12-20T20:00:00Z",
  home: true,
  rival: badge(600 + n, `Contrario ${n}`),
  scored,
  conceded,
  scored_first: 1,
  conceded_first: 0,
  corners: 11,
  happened,
  ...over,
});

describe("the matches of a run", () => {
  test("the figure is the one the run is read by: the score, the half-time score or the corners", async () => {
    const list = [match(1, 3, 1, true), match(2, 1, 0, false)];
    const draw = async (streak: StreakKey) =>
      words(await renderPage(<StreakMatchList matches={list} streak={streak} openEnded={false} />));
    expect(await draw("over_25")).toContain("Contrario 1 3-1");
    expect(await draw("goal_first_half")).toContain("Marcador al descanso.");
    expect(await draw("goal_first_half")).toContain("Contrario 1 1-0");
    expect(await draw("corners_over_95")).toContain("Contrario 1 11 córners");
  });

  test("each says whether it happened, also to who does not see the mark; one that may be longer says so", async () => {
    const list = [
      match(1, 3, 1, true),
      match(2, 1, 0, false),
      match(3, 1, 0, null, { corners: null }),
    ];
    const html = await renderPage(
      <StreakMatchList matches={list} streak="corners_over_95" openEnded />,
    );
    for (const mark of ["pasó", "no pasó", "sin dato"])
      expect(html).toContain(`aria-label="${mark}"`);
    expect(words(html)).toContain("Puede ser más larga");
    expect(words(html)).toContain("Contrario 3 –");
  });
});

describe("the page", () => {
  const page = (b: StreakBoard) =>
    renderPage(<StreaksPage />, (qc) =>
      qc.setQueryData(live.streaks("today").queryKey, { status: "ok", data: b } as never),
    );

  test("the days with their count, the list, how it is counted and that it is no forecast", async () => {
    const said = words(await page(board([row(1, "Bucaramanga", "unbeaten", 9)])));
    expect(said).toContain("Hoy 1 Mañana 31 Esta semana 60");
    expect(said).toContain("Solo tus equipos");
    expect(said).toContain("Cómo se cuenta");
    expect(said).toContain("Cuenta lo que ya pasó: no es un pronóstico.");
  });

  test("a day without any says so and where there are some", async () => {
    const said = words(await page(board([])));
    expect(said).toContain("Hoy no juega ningún equipo con una racha");
    expect(said).toContain("Mañana juegan 31.");
    expect(said).toContain("Ver las de mañana");
    const never = words(await page(board([], { tomorrow: 0, week: 0 })));
    expect(never).not.toContain("Ver las de");
  });

  test("the ones that ended, with the match that ended them", async () => {
    const over: StreakEnded = {
      team: badge(4, "PSV"),
      key: "unbeaten",
      count: 11,
      open_ended: false,
      fixture_id: 77,
      kickoff_at: "2026-12-25T20:00:00Z",
      rival: badge(5, "Ajax"),
      scored: 1,
      conceded: 2,
    };
    const html = await renderPage(<EndedList ended={[over]} />);
    expect(words(html)).toContain("PSV llevaba 11 partidos sin perder: 1-2 contra Ajax");
    expect(html).toContain('href="/matches/77"');
    expect(await renderPage(<EndedList ended={[]} />)).toBe("");
  });
});

describe("elsewhere", () => {
  const line = (key: StreakKey, count: number) => row(1, "", key, count).main;
  const both: MatchStreaks = {
    fixture_id: 5,
    home: {
      team: badge(1, "Genk"),
      lines: [line("over_25", 7), line("wins", 4), line("scoring", 9), line("unbeaten", 6)],
    },
    away: { team: badge(2, "Westerlo"), lines: [] },
  };

  test("a match: three of each side at most, and a side without any says so", async () => {
    const html = await renderPage(<MatchStreaksView data={both} />);
    const said = words(html);
    expect(said).toContain(
      "Genk 7 seguidos con más de 2,5 goles 4 victorias seguidas 9 seguidos marcando Westerlo Sin rachas",
    );
    expect(said).not.toContain("6 partidos sin perder");
    expect(html).toContain('href="/streaks"');
    const none = { ...both, home: { ...both.home, lines: [] } };
    expect(await renderPage(<MatchStreaksView data={none} />)).toBe("");
  });

  test("Inicio: one line with its hour, and how many more there are; nothing without one", async () => {
    const line = (today: number) =>
      renderPage(
        <HomeStreakView data={{ team: row(1, "Genk", "over_25", 7), mine: false, today }} />,
      );
    expect(words(await line(12))).toBe(
      "Genk lleva 7 seguidos con más de 2,5 goles Juega hoy a las 18:10 · 11 rachas más",
    );
    expect(words(await line(2))).toContain("· 1 racha más");
    expect(words(await line(1))).toEndWith("Juega hoy a las 18:10");
    expect(await line(12)).toContain('href="/streaks"');
    expect(await renderPage(<HomeStreakView data={{ team: null, mine: false, today: 0 }} />)).toBe(
      "",
    );
  });
});

describe("the words", () => {
  test("no price, no bet and no promise: only what already happened, in both languages", () => {
    for (const catalog of [es, en]) {
      const text = JSON.stringify(catalog);
      expect(text).not.toMatch(
        /\bcuotas?\b|\bodds\b|apuest|apost|\bbet(s|ting)?\b|seguro que|garanti|guarante|probabil/i,
      );
    }
    expect(Object.keys(es.kind)).toEqual(Object.keys(en.kind));
  });
});
