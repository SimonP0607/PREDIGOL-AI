/// <reference types="bun" />
/**
 * «El partido en una mirada» (UX-623): each comparison says the figure the page already had, one that a side lacks is not drawn, nobody is
 * «better» for a difference that does not read, and the words stay in the page, folded by parts with what each takes to read.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Absence, StandingLine, StandingsTable, TableRow } from "@/lib/api/v1/types_center";
import type { MatchReading, ReadingFact } from "@/lib/api/v1/types_reading";
import type { RowForecast } from "@/product/matches/rowForecast";
import { sharesOfMarket } from "@/product/matches/rowForecast";
import { FoldedParts, type FoldedPart } from "@/product/reading/FoldedParts";
import type { MatchCtx } from "../context";
import { phaseCtx, renderPage, standing } from "../phaseFixtures";
import { GlanceView } from "./Glance";
import {
  betterOf,
  chancesOf,
  ladderOf,
  missingOf,
  nearRows,
  pointsOf,
  runOf,
  secondsOf,
  sharedTable,
} from "./glanceModel";
import { NearTable } from "./NearTable";

setLocale("es");
afterEach(() => setLocale("es"));

const row = (rank: number, over: Partial<TableRow> = {}): TableRow =>
  ({
    team_id: 100 + rank,
    team: `Equipo ${rank}`,
    team_logo: null,
    rank,
    points: 60 - rank * 2,
    played: 20,
    wins: 10,
    draws: 5,
    losses: 5,
    goals_for: 30,
    goals_against: 20,
    description: null,
    zone: rank === 1 ? "title" : rank <= 4 ? "europe" : rank >= 18 ? "relegation" : null,
    place: rank > 1 && rank <= 4 ? "ucl" : rank >= 18 ? "relegation" : null,
    ...over,
  }) as unknown as TableRow;

/** Twenty places by the season's rules, the home side at `home` and the away one at `away`. */
const table = (home: number, away: number, reviewed = true): StandingsTable =>
  ({
    key: "liga",
    label: "Liga",
    kind: "full",
    stage: null,
    zones_reviewed: reviewed,
    rows: Array.from({ length: 20 }, (_, i) => i + 1).map((r) =>
      row(
        r,
        r === home
          ? { team_id: 1, team: "Cordillera" }
          : r === away
            ? { team_id: 2, team: "Altiplano" }
            : {},
      ),
    ),
  }) as unknown as StandingsTable;

const lines = (home: number, away: number): StandingLine[] => [
  {
    ...standing("home", "Cordillera", home, true),
    table_key: "liga",
    form: null,
    points: 41,
    played: 20,
    goals_for: 40,
    goals_against: 20,
  },
  {
    ...standing("away", "Altiplano", away, true),
    table_key: "liga",
    form: null,
    points: 30,
    played: 20,
    goals_for: 25,
    goals_against: 26,
  },
];
const IDS = { home: 1, away: 2 };
const shared = (home: number, away: number, reviewed = true) =>
  sharedTable(lines(home, away), [table(home, away, reviewed)], IDS);

const FACTS: ReadingFact[] = [
  {
    code: "stakes_gap_down",
    params: { team: "Cordillera", rank: 3, gap: 4, zone: "europe" },
    ref: "packet:table",
  },
  {
    code: "stakes_gap_up",
    params: { team: "Altiplano", rank: 9, gap: 7, zone: "europe", place: "ucl" },
    ref: "packet:table",
  },
  {
    code: "form",
    params: { team: "Cordillera", sequence: "WWDLWW", n: 6, ppg: 2.17 },
    ref: "packet:form.home",
  },
  {
    code: "form",
    params: { team: "Altiplano", sequence: "LLDDWL", n: 6, ppg: 0.83 },
    ref: "packet:form.away",
  },
  {
    code: "xg",
    params: { team: "Cordillera", xg_for: 1.81, xg_against: 1.02, n: 20 },
    ref: "packet:xg",
  },
  {
    code: "xg",
    params: { team: "Altiplano", xg_for: 1.2, xg_against: 1.0, n: 20 },
    ref: "packet:xg",
  },
  { code: "rest_days", params: { team: "Cordillera", days: 3 }, ref: "packet:rest" },
  { code: "rest_days", params: { team: "Altiplano", days: 7, at_most: true }, ref: "packet:rest" },
];
const reading = (facts: ReadingFact[] = FACTS): MatchReading =>
  ({
    fixture_id: 9001,
    version: "reading-v1",
    complete: true,
    data_at: null,
    forecast_at: null,
    sections: [{ key: "data", facts }],
  }) as unknown as MatchReading;
const FORECAST: RowForecast = {
  home: 0.52,
  draw: 0.27,
  away: 0.21,
  top: "home",
  topPercent: 52,
  preliminary: false,
};
const absence = (side: Absence["side"], type: string): Absence =>
  ({ side, type, player: "J. Uno", player_id: 1, reason: null }) as Absence;

function ctxOf(
  over: { rows?: StandingLine[]; tables?: StandingsTable[]; absences?: Absence[] | null } = {},
): MatchCtx {
  const ctx = phaseCtx("scheduled");
  const center = ctx.center.data!;
  center.standings = {
    status: "ok",
    data: over.rows ?? lines(3, 9),
    reason: null,
    code: null,
  } as never;
  center.standings_tables = over.tables ?? [table(3, 9)];
  if (over.absences !== null)
    center.absences = {
      status: "ok",
      data: over.absences ?? [],
      reason: null,
      code: null,
    } as never;
  return ctx;
}
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

describe("what it is drawn from", () => {
  test("the table both are in, with what its places give; none when each is in its own group", () => {
    const ladder = ladderOf(shared(3, 9))!;
    expect(ladder.steps).toHaveLength(20);
    expect([ladder.home, ladder.away]).toEqual([2, 8]);
    expect(ladder.steps.slice(0, 5)).toEqual(["up", "up", "up", "up", null]);
    expect(ladder.steps.at(-1)).toBe("down");
    expect(ladder.top).toBe("Título");
    expect(ladder.bottom).toBe("Descenso directo");
    const [a, b] = [table(3, 40), table(40, 9)];
    expect(sharedTable(lines(3, 9), [a, { ...b, key: "otra" }], IDS)).toBeNull();
    // two groups that come as one: places said twice
    const mixed = { ...table(3, 9), rows: [...table(3, 9).rows, row(1, { team_id: 900 })] };
    expect(sharedTable(lines(3, 9), [mixed], IDS)).toBeNull();
  });

  test("the places around each, and the first ones when one of them is up there", () => {
    const ranks = (h: number, a: number) => nearRows(shared(h, a)!).map((r) => r.rank);
    expect(ranks(3, 16)).toEqual([1, 2, 3, 4, 15, 16, 17]);
    expect(ranks(9, 10)).toEqual([8, 9, 10, 11]);
    expect(ranks(1, 20)).toEqual([1, 2, 19, 20]);
  });

  test("the last results are the header's; without them, the reading's; and two are not a run", () => {
    const form = (n: number) => ({
      side: "home" as const,
      team: "Cordillera",
      matches: Array.from({ length: n }, (_, i) => ({
        fixture_id: i,
        kickoff_at: `2026-10-0${i + 1}T18:00:00Z`,
        opponent: "X",
        venue: "H" as const,
        goals_for: 1,
        goals_against: 0,
        result: i === n - 1 ? ("L" as const) : ("W" as const),
      })),
    });
    const bare = lines(3, 9)[0]!;
    const figures = { form: { letters: ["D", "D", "D"] } } as never;
    expect(runOf(form(7), bare, figures)).toEqual(["W", "W", "W", "W", "W", "L"]);
    expect(runOf(form(2), bare, figures)).toEqual(["D", "D", "D"]);
    expect(runOf(form(2), bare, null)).toBeNull();
    expect(runOf(form(2), { ...bare, form: "WWDLW" }, null)).toEqual(["W", "L", "D", "W", "W"]);
    expect(runOf(undefined, undefined, null)).toBeNull();
  });

  test("the points of a run, of the ones there were", () => {
    expect(pointsOf(["W", "D", "L"])).toEqual({ won: 4, of: 9 });
  });

  test("what the chances were worth; where nobody measures them, the goals of the table; and nothing from two games", () => {
    const none = { team: "", rank: null, zone: null, gap: null, form: null, xg: null, rest: null };
    expect(chancesOf(none, none, lines(3, 9))).toEqual({
      kind: "goals",
      home: { makes: 2, allows: 1 },
      away: { makes: 1.25, allows: 1.3 },
    });
    expect(
      chancesOf(
        none,
        none,
        lines(3, 9).map((l) => ({ ...l, played: 2 })),
      ),
    ).toBeNull();
  });

  test("better is more of what a side makes and less of what it allows; the same to the eye is nobody's", () => {
    expect(betterOf(1.8, 1.2)).toBe("home");
    expect(betterOf(1.8, 1.2, true)).toBe("away");
    expect(betterOf(1.02, 1.0, true)).toBeNull();
  });

  test("who is out and who is in doubt, by side: one nobody placed is nobody's", () => {
    const rows = [
      absence("home", "Missing Fixture"),
      absence("home", "Questionable"),
      absence(null, "Missing Fixture"),
    ];
    expect(missingOf(rows, "home")).toEqual({ out: 1, doubts: 1 });
    expect(missingOf(rows, "away")).toEqual({ out: 0, doubts: 0 });
  });

  test("a match's own forecast is the three of «quién gana», whole or none", () => {
    const market = (outcomes: Array<[string, string]>) =>
      ({
        calibration: "CALIBRATED",
        known_at: "",
        outcomes: outcomes.map(([selection, probability]) => ({ selection, probability })),
      }) as never;
    expect(
      sharesOfMarket(
        market([
          ["Home", "0.5"],
          ["Draw", "0.3"],
          ["Away", "0.2"],
        ]),
      ),
    ).toMatchObject({ top: "home", topPercent: 50 });
    expect(
      sharesOfMarket(
        market([
          ["Home", "0.5"],
          ["Draw", "0.3"],
        ]),
      ),
    ).toBeNull();
    expect(sharesOfMarket(undefined)).toBeNull();
  });
});

describe("what it says", () => {
  test("the five comparisons, each with its figures", async () => {
    const html = await renderPage(
      <GlanceView
        ctx={ctxOf({
          absences: [
            absence("home", "Missing Fixture"),
            absence("home", "Missing Fixture"),
            absence("away", "Questionable"),
          ],
        })}
        reading={reading()}
        forecast={FORECAST}
      />,
    );
    const said = words(html);
    expect(said).toContain("El partido en una mirada Quién gana");
    expect(said).toContain("52 % Cordillera 27 % Empate 21 % Altiplano");
    expect(said).toContain(
      "Cordillera 3.º · 41 puntos 4 puntos por encima de las plazas internacionales",
    );
    expect(said).toContain("Altiplano 9.º · 30 puntos a 7 puntos de Champions League");
    expect(said).toContain("Los últimos 6 El más reciente, a la derecha");
    expect(said).toContain("G G E P G G 13 de 18 puntos");
    expect(said).toContain("P P E E G P 5 de 18 puntos");
    expect(said).toContain("Ocasiones Goles esperados (xG) por partido");
    expect(said).toContain("1,81 Crea 1,20");
    expect(said).toContain("1,02 Concede 1,00");
    expect(said).toContain("Cordillera 2 bajas 3 días de descanso");
    expect(said).toContain("Altiplano 1 duda hasta 7 días de descanso");
    // the two crests stand on their places; the line itself is for the eye
    expect(html.match(/data-mark="up"/g)).toHaveLength(4);
  });

  test("what a side lacks is not compared, and a match with nothing has no card", async () => {
    const some = words(
      await renderPage(
        <GlanceView
          ctx={ctxOf({ absences: null })}
          reading={reading(
            FACTS.filter((f) => f.code !== "form" || f.params["team"] === "Altiplano"),
          )}
          forecast={null}
        />,
      ),
    );
    expect(some).not.toContain("Quién gana");
    expect(some).not.toContain("Los últimos");
    expect(some).toContain("En la tabla");
    const nothing = ctxOf({ rows: [], tables: [], absences: null });
    expect(renderToStaticMarkup(<GlanceView ctx={nothing} reading={null} forecast={null} />)).toBe(
      "",
    );
  });

  test("a side with nobody out says so, and a preliminary forecast says that it is one", async () => {
    const said = words(
      await renderPage(
        <GlanceView
          ctx={ctxOf({})}
          reading={reading()}
          forecast={{ ...FORECAST, preliminary: true }}
        />,
      ),
    );
    expect(said).toContain("Sin bajas conocidas");
    expect(said).toContain("Quién gana preliminar");
  });

  test("the table around the two shows where places are missing, and the way to all of them", async () => {
    const html = await renderPage(
      <NearTable ctx={ctxOf({ rows: lines(3, 16), tables: [table(3, 16)] })} />,
    );
    const said = words(html);
    expect(said).toContain("La tabla, alrededor de los dos");
    expect(html.match(/data-testid="table-gap"/g)).toHaveLength(1);
    expect(said).toContain("Puestos que no se muestran");
    expect(said).not.toContain("Equipo 10 ");
    expect(said).toContain("Ver la tabla entera");
  });
});

describe("the whole analysis, folded", () => {
  const part = (key: string, n: number): FoldedPart => ({
    key,
    testId: key,
    mark: null,
    title: `Parte ${key}`,
    words: n,
    children: <p>{`texto de ${key}`}</p>,
  });

  test("some two hundred words a minute", () => {
    expect(secondsOf(200)).toBe(60);
  });

  test("each part says what it takes to read, all of them what the whole does, and their text is in the page, closed", () => {
    const html = renderToStaticMarkup(
      <FoldedParts parts={[part("a", 12), part("b", 100), part("c", 330)]} />,
    );
    const said = words(html);
    expect(said).toContain("El análisis completo 2 min de lectura Leer todo");
    expect(said).toContain("Parte a 10 s texto de a");
    expect(said).toContain("Parte b 30 s");
    expect(said).toContain("Parte c 2 min");
    expect(html).not.toContain("<details open");
    expect(html.match(/<details/g)).toHaveLength(3);
    expect(renderToStaticMarkup(<FoldedParts parts={[]} />)).toBe("");
  });
});
