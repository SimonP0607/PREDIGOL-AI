/// <reference types="bun" />
/** The table of a season that has not begun (UX-628): no place is told of it, and a league shows how its last season ended. */
import { describe, expect, test } from "bun:test";
import type { CompetitionTable, MatchCenter, TableRow } from "@/lib/api/v1/types_center";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { TableExcerpt } from "@/product/teams/TeamPage";
import { NOT_BEGUN, seasonBefore, untouched, withoutUntouched } from "./leagueTable";

setLocale("es");

const CLUBS = ["Quindío", "Medellín", "América", "Santa Fe", "Nacional", "Junior"];
const row = (rank: number, played: number): TableRow =>
  ({
    rank,
    team_id: rank,
    team: CLUBS[rank - 1],
    played,
    wins: played,
    draws: 0,
    losses: 0,
    goals_for: played * 2,
    goals_against: 0,
    points: played * 3,
    form: null,
    group: null,
  }) as TableRow;
const league = (season: number, rows: TableRow[], seasons = [2027, 2026, 2025]) =>
  ({
    competition_id: 49,
    season,
    snapshot_at: "2026-12-26T04:16:44Z",
    seasons,
    rows,
    tables: [
      {
        key: "a",
        label: "Primera A: Apertura",
        stage: "Apertura",
        stages: ["Apertura"],
        phase: "Apertura",
        kind: "full",
        method: "label",
        agreement: "",
        note: "",
        is_current: true,
        rows,
      },
    ],
  }) as unknown as CompetitionTable;
const DRAWN = league(
  2027,
  [1, 2, 3, 4, 5].map((n) => row(n, 0)),
);
const ENDED = league(
  2026,
  [2, 3, 4, 5, 6].map((n) => row(n, 20)),
);

describe("which season has a table to read", () => {
  test("one nobody has played in is none: the season before it; one under way is itself", () => {
    expect(untouched(DRAWN.rows)).toBe(true);
    expect(untouched([row(1, 0), row(2, 1)])).toBe(false);
    expect(untouched([])).toBe(false);
    expect(seasonBefore(DRAWN)).toBe(2026);
    expect(seasonBefore(ENDED)).toBeUndefined();
    expect(seasonBefore(league(2027, DRAWN.rows, [2027]))).toBeUndefined();
    expect(seasonBefore(null)).toBeUndefined();
  });
});

describe("a match of a season that has not begun", () => {
  const center = (tables: CompetitionTable, played: number) =>
    ({
      fixture_id: 1,
      standings: {
        status: "ok",
        reason: null,
        code: null,
        data: [
          { side: "home", rank: 5, points: 0, played },
          { side: "away", rank: 2, points: 0, played },
        ],
      },
      standings_tables: tables.tables,
    }) as unknown as MatchCenter;

  test("has no places: nobody is fifth with nought matches", () => {
    const out = withoutUntouched(center(DRAWN, 0));
    expect(out.standings).toMatchObject({ status: "empty", data: [], code: NOT_BEGUN });
    expect(out.standings_tables).toEqual([]);
  });

  test("keeps them once somebody has played, though these two have not", () => {
    const begun = center(league(2027, [row(1, 1), row(2, 0), row(5, 0)]), 0);
    expect(withoutUntouched(begun)).toBe(begun);
  });
});

describe("a club's table before its season begins", () => {
  const page = (teamId: number, name: string) =>
    renderPage(
      <TableExcerpt competitionId={49} teamId={teamId} teamName={name} matches={[]} />,
      (c) => {
        c.setQueryData(["v1", "standings", "49", "newest"], { status: "ok", data: DRAWN });
        c.setQueryData(["v1", "standings", "49", 2026], { status: "ok", data: ENDED });
      },
    );

  test("is last season's, and says which", async () => {
    const html = await page(5, "Nacional");
    expect(html).toContain("Temporada 2026");
    expect(html).toContain("Junior");
    expect(html).not.toContain("Quindío");
    expect(html).not.toContain("Tras 0 partidos");
  });

  test("is none for one that comes up: it was not in it", async () => {
    expect(await page(1, "Quindío")).not.toContain("profile-table-block");
    expect(await page(1, "Quindío")).not.toContain("No hay tabla");
  });
});
