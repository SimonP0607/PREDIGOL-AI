/// <reference types="bun" />
/**
 * Plan PM, PM-09-04 (UX-178, UX-511): a competition's page shows each tab by its own data - the table, the matches by day, the leaders and
 * how it is played -, says nothing of how much data it brings, and draws the season tables computed from the regulation (BE-082) with
 * their zones, places and notes (provisional, decisions not checked).
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import type { CompetitionReference, CompetitionTable } from "@/lib/api/v1/types_center";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { SeasonTables } from "@/lib/api/v1/types_season_tables";
import { live } from "@/lib/api/v1/queries";
import { LastSeasonNote, LeadersTab, OwnTables, ProviderTables, TableTab } from "./CompetitionPage";
import { MatchDays } from "./CompetitionMatches";
import { byDay, wholeDays } from "./matchDays";
import { matchdayText } from "./matchday";
import { hasCompleteSplits, rankedRows } from "@/product/shared/standings";
import { chosenTab, competitionKind, competitionTabs, familyLevel } from "./model";
import { SeasonTablesBlock, tableViews } from "./SeasonTables";
import { averageText, noZoneWord } from "./seasonZones";
import { OfSide } from "@/product/shared/Women";

afterAll(() => setLocale("es"));

async function html(node: ReactNode, client = new QueryClient()): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/competitions/16"] }),
  });
  await router.load();
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("the tabs follow their own data", () => {
  test("a league: its table, its matches, its leaders and how it is played", () => {
    const tabs = competitionTabs({
      recap: false,
      table: true,
      outlook: false,
      leaders: true,
      format: true,
    });
    expect(tabs).toEqual(["table", "calendar", "leaders", "format"]);
    expect(chosenTab(undefined, tabs)).toBe("table");
  });

  test("a cup without a table opens on its matches, and a tab it has not is never opened", () => {
    const tabs = competitionTabs({
      recap: false,
      table: false,
      outlook: false,
      leaders: false,
      format: false,
    });
    expect(tabs).toEqual(["calendar"]);
    expect(chosenTab("table", tabs)).toBe("calendar");
  });

  test("UX-511: no tab says how much data it brings; an old link to it opens the first one", () => {
    const tabs = competitionTabs({
      recap: false,
      table: true,
      outlook: false,
      leaders: false,
      format: true,
    });
    expect(tabs).toEqual(["table", "calendar", "format"]);
    expect(chosenTab("coverage", tabs)).toBe("table");
    expect(familyLevel(null, "base")).toBeNull();
  });

  test("a cup is a cup, anything unknown reads as a league", () => {
    expect(competitionKind("cup")).toBe("cup");
    expect(competitionKind("whatever")).toBe("league");
  });
});

const TEAM = (id: number, name: string) => ({
  team_id: 100 + id,
  provider_team_id: id,
  name,
  logo_url: null,
});

const TABLES: SeasonTables = {
  contract: "season-tables",
  contract_version: "1.0.0",
  computed_by: "season-tables-v1",
  competition_id: 16,
  league_id: 239,
  season: 2026,
  rules_version: 2,
  rules_file: "239_primera_a_colombia/v2.yaml",
  rules_sha256: "a".repeat(64),
  points: { win: 3, draw: 1, loss: 0 },
  tables: [
    {
      key: "reclasificacion",
      name: "Tabla de reclasificación total 2026",
      kind: "aggregate",
      complete: false,
      pending_matches: 13,
      unverified_decisions: 1,
      tiebreakers: ["goal_difference", "goals_for"],
      counts: ["liga_i.*", "liga_ii.*"],
      rows: [
        { position: 1, team: TEAM(1, "Unión Caribe"), played: 39, points: 78 },
        { position: 2, team: TEAM(2, "Atl. Cordillera"), played: 39, points: 74 },
        { position: 3, team: TEAM(3, "Bahía Azul"), played: 39, points: 69 },
      ].map((r) => ({
        ...r,
        wins: 20,
        draws: 9,
        losses: 10,
        goals_for: 50,
        goals_against: 30,
        goal_difference: 20,
        average: null,
        average_3: null,
        average_3_cut: null,
        seasons: [],
        window: [],
        tie_scope: null,
        shared_with: [],
        decided_by: null,
        open_on: null,
      })),
      zones: [
        {
          kind: "continental",
          target: "CONMEBOL Libertadores 2027",
          positions: [1, 2],
          teams: [1, 2],
          state: "condicional",
          note: "art. 30",
        },
      ],
      places: [
        {
          competition: "CONMEBOL Libertadores 2027",
          article: "art. 30",
          slot: "Colombia 1",
          source: "champion",
          of: "liga_i",
          team: TEAM(2, "Atl. Cordillera"),
          position: null,
          state: "calculado",
          reason: null,
        },
        {
          competition: "CONMEBOL Libertadores 2027",
          article: "art. 30",
          slot: "Colombia 2",
          source: "champion",
          of: "liga_ii",
          team: null,
          position: null,
          state: "pendiente",
          reason: "the champion of liga_ii is not known",
        },
      ],
      rounding: {},
      note: null,
    },
    {
      key: "descenso",
      name: "Tabla de descenso 2026 (promedio)",
      kind: "average",
      complete: true,
      pending_matches: 0,
      unverified_decisions: 0,
      tiebreakers: ["points", "goal_difference"],
      counts: ["liga_i.fase_1", "liga_ii.fase_1"],
      rows: [
        {
          position: 1,
          team: TEAM(1, "Unión Caribe"),
          played: 116,
          points: 208,
          wins: null,
          draws: null,
          losses: null,
          goals_for: null,
          goals_against: null,
          goal_difference: null,
          average: "52/29",
          average_3: "1.793",
          average_3_cut: "1.793",
          seasons: [],
          window: [2024, 2025, 2026],
          tie_scope: null,
          shared_with: [],
          decided_by: "points",
          open_on: null,
        },
      ],
      zones: [
        {
          kind: "relegation",
          target: "Primera B 2027",
          positions: [1],
          teams: [1],
          state: "definitivo",
          note: "art. 34",
        },
      ],
      places: [],
      rounding: { "3_half_up": "igual" },
      note: null,
    },
  ],
  champions: [],
  remaining: [],
  unverified_decisions: 1,
  computed_at: "2026-11-20T18:00:00Z",
};

describe("the season tables computed from the regulation", () => {
  test("three views: the reclasificación, the average and the places", () => {
    expect(tableViews(TABLES).map((v) => v.key)).toEqual([
      "reclasificacion",
      "descenso",
      "reclasificacion:places",
    ]);
  });

  test("the reclasificación says it is provisional, what is not checked yet and what it is worked out from", async () => {
    const out = await html(<SeasonTablesBlock data={TABLES} />);
    expect(out).toContain("Las tablas que deciden el año");
    expect(out).toContain("Unión Caribe");
    expect(out).toContain('href="/teams/101"');
    expect(out).toContain("faltan 13 partidos");
    expect(out).toContain("un resultado que se decidió fuera de la cancha");
    expect(out).toContain("La calculamos con los resultados y el reglamento de la competición.");
    expect(out).toContain("depende de los campeones");
  });

  test("the average shows the quotient cut to three decimals and the relegation zone", async () => {
    const out = await html(<SeasonTablesBlock data={TABLES} view="descenso" />);
    // in Spanish «1,793»: «1.793» reads one thousand seven hundred and ninety-three (o24, 19-dic)
    expect(out).toContain("1,793");
    expect(out).not.toContain("1.793");
    expect(out).toContain("Descenso");
    expect(out).toContain("Tabla definitiva");
    // six columns: on a phone the table slides inside its box instead of breaking the team's name
    expect(out).toContain('data-testid="season-table-scroll"');
    expect(out).toContain("min-w-[26rem]");
  });

  test("o24 (19-dic): a second division's top places go up; a row outside every zone says so in the table's terms", async () => {
    const reclas = TABLES.tables.find((x) => x.key === "reclasificacion")!;
    const average = TABLES.tables.find((x) => x.kind === "average")!;
    const promotion = {
      ...reclas,
      places: [],
      zones: [{ ...reclas.zones[0]!, kind: "promotion", target: "Liga BetPlay DIMAYOR 2027" }],
    };
    const out = await html(
      <SeasonTablesBlock data={{ ...TABLES, tables: [promotion] }} view="reclasificacion" />,
    );
    expect(out).toContain("Ascenso");
    expect(out).not.toContain("Cupo internacional");
    expect(noZoneWord(promotion)).toBe("Sin ascenso");
    expect(noZoneWord(reclas)).toBe("Sin cupo");
    expect(noZoneWord(average)).toBe("Fuera del descenso");
    expect(noZoneWord({ ...reclas, zones: [] })).toBe("—");
    expect(averageText(null)).toBe("—");
    setLocale("en");
    expect(averageText("1.793")).toBe("1.793");
    expect(noZoneWord(average)).toBe("Clear of relegation");
    setLocale("es");
  });

  test("IA-508: what they are of goes under their title", async () => {
    const out = await html(<SeasonTablesBlock data={TABLES} note={<p>De la temporada 2026</p>} />);
    expect(out.indexOf("Las tablas que deciden el año")).toBeLessThan(
      out.indexOf("De la temporada 2026"),
    );
    expect(out.indexOf("De la temporada 2026")).toBeLessThan(out.indexOf("<table"));
  });

  test("IA-510: the rulebook's own note, in English and with its article, is not told to a reader", async () => {
    expect(TABLES.tables.flatMap((x) => x.zones).map((z) => z.note)).toContain("art. 34");
    for (const view of ["reclasificacion", "descenso"]) {
      const out = await html(<SeasonTablesBlock data={TABLES} view={view} />);
      expect(out).not.toContain("art. 3");
    }
  });

  test("FE-014: a competition whose only table of its own is the league's final one opens on no empty box", async () => {
    const final = { ...TABLES.tables[0]!, key: "final", name: "Final league table", places: [] };
    for (const key of ["final", "tabla_general", "supporters_shield"]) {
      const only = { ...TABLES, tables: [{ ...final, key }] };
      expect(tableViews(only)).toEqual([]);
      expect(await html(<OwnTables data={only} current={2026} whatIf />)).toBe("");
    }
    const shown = await html(<OwnTables data={TABLES} current={2026} whatIf />);
    expect(shown).toContain("Las tablas que deciden el año");
    expect(shown).toContain("Tabla de reclasificación total 2026");
  });

  test("a place that depends on a champion not known yet is pending, never guessed", async () => {
    const out = await html(<SeasonTablesBlock data={TABLES} view="reclasificacion:places" />);
    expect(out).toContain("El campeón de liga_ii");
    expect(out).toContain("Pendiente");
    expect(out).toContain("Calculado");
  });
});

describe("the leaders", () => {
  const reference: CompetitionReference = {
    competition_id: 16,
    season: 2026,
    leaders: {
      status: "ok",
      reason: null,
      data: [
        {
          kind: "topscorers",
          provenance: { source: "API-Football /players/topscorers" } as never,
          rows: [
            {
              rank: 1,
              provider_player_id: 9,
              player_id: 77,
              name: "N. Castaño",
              photo_url: null,
              team_id: 101,
              provider_team_id: 1,
              team: "Unión Caribe",
              team_logo: null,
              appearances: 16,
              minutes: 1300,
              goals: 12,
              assists: 3,
              penalties_scored: 1,
              yellow_cards: 2,
              yellowred_cards: 0,
              red_cards: 0,
              rating: null,
              unrated_matches: 0,
            },
          ],
        },
      ],
    },
    rounds: { status: "ok", reason: null, data: [] },
    rounds_provenance: null,
    current_rounds: [],
  };

  test("the scorers link to the player; whose list it is goes unsaid", async () => {
    const out = await html(<LeadersTab reference={reference} />);
    expect(out).toContain("N. Castaño");
    expect(out).toContain('href="/players/77"');
    expect(out).toContain(">12<");
    expect(out).not.toContain("Fuente");
  });

  test("a women's league has «Goleadoras» (UX-551)", async () => {
    const [list] = reference.leaders.data;
    if (!list) throw new Error("no list");
    const two: CompetitionReference = {
      ...reference,
      leaders: { ...reference.leaders, data: [list, { ...list, kind: "topassists" }] },
    };
    const men = await html(<LeadersTab reference={two} />);
    expect(men).toContain("Goleadores");
    const women = await html(
      <OfSide women>
        <LeadersTab reference={two} />
      </OfSide>,
    );
    expect(women).toContain("Goleadoras");
    expect(women).not.toContain("Goleadores");
  });

  test("a list counted from the matches says how many, and the goals nobody is named for", async () => {
    const list = reference.leaders.data[0];
    if (!list) throw new Error("no list");
    const counted = (unnamed: number): CompetitionReference => ({
      ...reference,
      leaders: { ...reference.leaders, data: [{ ...list, matches: 294, unnamed }] },
    });
    const out = await html(<LeadersTab reference={counted(12)} />);
    expect(out).toContain("En los 294 partidos jugados de la temporada.");
    expect(out).toContain("12 goles no tienen autor registrado.");
    expect(await html(<LeadersTab reference={counted(0)} />)).not.toContain("autor registrado");
  });

  test("IA-508: a list of the last season says so while the one of the header has no match played", async () => {
    const list = reference.leaders.data[0];
    if (!list) throw new Error("no list");
    const of = (season: number | null): CompetitionReference => ({
      ...reference,
      season: 2027,
      leaders: { ...reference.leaders, data: [{ ...list, matches: 155, unnamed: 0, season }] },
    });
    expect(await html(<LeadersTab reference={of(2026)} />)).toContain(
      "De la temporada 2026: la 2027 todavía no tiene partidos jugados.",
    );
    expect(await html(<LeadersTab reference={of(null)} />)).not.toContain("De la temporada");
  });
});

describe("the matches, by day (UX-511)", () => {
  const side = (id: number, name: string) => ({
    id,
    name,
    provider_team_id: id,
    logo_url: null,
  });
  const match = (id: number, kickoff_at: string, round: string, over: object = {}) =>
    ({
      id,
      kickoff_at,
      status_short: "NS",
      status_group: "scheduled",
      competition: { id: 1, name: "Premier League" },
      round,
      home: side(id, `Local ${id}`),
      away: side(id + 50, `Visita ${id}`),
      score: null,
      ...over,
    }) as unknown as MatchSummary;
  const days = (rows: MatchSummary[], name = "Premier League") =>
    html(
      <MatchDays
        title="Próximos partidos"
        rows={rows}
        name={name}
        none="No hay partidos programados."
        more="Ver más partidos"
        testId="competition-upcoming"
      />,
    );

  test("each day once, with its round once in the reader's words, never the provider's (UX-351)", async () => {
    const out = await days([
      match(1, "2034-08-26T15:00:00Z", "Regular Season - 17"),
      match(2, "2034-08-26T18:00:00Z", "Regular Season - 17"),
      match(3, "2034-08-27T15:00:00Z", "Clausura - Quadrangular - 5"),
    ]);
    expect(out.match(/Fecha 17/g)).toHaveLength(1);
    expect(out).toContain("Clausura · Cuadrangular · Fecha 5");
    expect(out.match(/data-testid="match-row"/g)).toHaveLength(3);
    expect(out).toContain('href="/matches/1"');
    // the provider's stage is the competition's own name: only the matchday (IA-510)
    const caf = await days(
      [match(4, "2034-08-26T15:00:00Z", "Caf Confederation Cup - 4")],
      "CAF Confederation Cup",
    );
    expect(caf).toContain("Fecha 4");
    expect(caf).not.toContain("Caf Confederation Cup");
  });

  test("a day of two rounds names neither: a match played late is not of the others' matchday", async () => {
    const out = await days([
      match(1, "2034-08-26T15:00:00Z", "Regular Season - 17"),
      match(2, "2034-08-26T18:00:00Z", "Regular Season - 12"),
    ]);
    expect(out).not.toContain("Fecha");
  });

  test("the first days whole, never one cut in two; the rest under its button", async () => {
    const rows = [1, 2, 3, 4, 5].flatMap((d) =>
      [0, 1, 2].map((i) => match(d * 10 + i, `2034-08-1${d}T1${i}:00:00Z`, "Regular Season - 1")),
    );
    const list = byDay(rows);
    expect(list.map((d) => d.matches.length)).toEqual([3, 3, 3, 3, 3]);
    expect(wholeDays(list, 8).map((d) => d.matches.length)).toEqual([3, 3, 3]);
    const out = await days(rows);
    expect(out.match(/data-testid="match-row"/g)).toHaveLength(9);
    expect(out).toContain("Ver más partidos");
  });

  test("none: it says so", async () => {
    expect(await days([])).toContain("No hay partidos programados.");
  });
});

describe("IA-348: the cuadrangulares that come as one table", () => {
  const stage = "Clausura - Quadrangular";
  const row = (team_id: number, rank: number) => ({
    rank,
    team_id,
    team: `Equipo ${team_id}`,
    played: 6,
    wins: 2,
    draws: 2,
    losses: 2,
    goals_for: 6,
    goals_against: 6,
    points: 8,
    form: null,
    group: stage,
    description: null,
    logo_url: null,
  });
  const table = {
    competition_id: 239,
    season: 2026,
    snapshot_at: "",
    rows: [],
    tables: [
      {
        key: "q",
        label: `Primera A: ${stage}`,
        stage,
        stages: [stage],
        phase: null,
        kind: "full",
        method: "label",
        agreement: "",
        note: "",
        is_current: true,
        rows: [
          row(1, 1),
          row(2, 1),
          row(5, 2),
          row(3, 2),
          row(6, 3),
          row(4, 3),
          row(7, 4),
          row(8, 4),
        ],
      },
    ],
  } as never;
  const match = (id: number, home: number, away: number) =>
    ({ id, round: `${stage} - 1`, home: { id: home }, away: { id: away } }) as never;
  const both = [
    match(1, 1, 5),
    match(2, 6, 7),
    match(3, 1, 6),
    match(4, 2, 3),
    match(5, 4, 8),
    match(6, 2, 4),
  ];

  test("split into its groups by the stage's matches: two tables ranked 1 to 4, no name the provider did not give", async () => {
    const out = await html(<ProviderTables table={table} matches={both} />);
    expect(out).toContain('data-testid="table-groups"');
    expect(out).toContain("2 grupos: cada equipo juega contra los de su grupo.");
    expect(out.match(/<table/g)).toHaveLength(2);
    expect(out).not.toContain("Grupo A");
    // the phase in the reader's words, as the club's profile says it (UX-351)
    expect(out).toContain("Clausura · Cuadrangular");
    expect(out).not.toContain("Quadrangular");
  });

  test("IA-510: the tabs and the heads say the table in the reader's words; two under one name are numbered", async () => {
    const base = (table as { tables: Array<Record<string, unknown>> }).tables[0]!;
    const part = (key: string, label: string, over: Record<string, unknown> = {}) => ({
      ...base,
      key,
      label,
      stage: null,
      stages: [],
      kind: "aggregate",
      is_current: false,
      rows: [row(1, 1), row(5, 2)],
      ...over,
    });
    const of = (tables: unknown[]) => ({ ...(table as object), tables }) as never;
    const colombia = of([
      base,
      part("anual", "Primera Division: Tabla Anual", { stages: ["Apertura", "Clausura"] }),
    ]);
    const out = await html(<ProviderTables table={colombia} matches={both} />);
    expect(out).toContain("Tabla Anual");
    expect(out).not.toContain("Primera Division");
    const usl = { stage: "Regular Season", stages: ["Regular Season"], kind: "group" };
    const two = await html(
      <ProviderTables
        table={of([part("e", "USL Championship", usl), part("w", "USL Championship", usl)])}
      />,
    );
    expect(two).toContain("USL Championship · grupo 1 de 2");
    expect(two).toContain("USL Championship · grupo 2 de 2");
    const mls = await html(
      <ProviderTables
        table={of([part("e", "Eastern Conference", usl), part("w", "Western Conference", usl)])}
      />,
    );
    expect(mls).toContain("Conferencia Este");
    expect(mls).toContain("Conferencia Oeste");
    expect(mls).not.toContain("grupo 1 de 2");
  });

  test("without the matches that tell them apart, the table stays as the provider sent it", async () => {
    const out = await html(<ProviderTables table={table} />);
    expect(out).not.toContain('data-testid="table-groups"');
    expect(out.match(/<table/g)).toHaveLength(1);
  });

  test("IA-508: while those matches are on their way, its place is kept: never eight clubs as one group", async () => {
    const client = new QueryClient();
    client.setQueryData(live.standings("16").queryKey, { status: "ok", data: table } as never);
    const waiting = await html(<TableTab id="16" season={undefined} current={2026} />, client);
    expect(waiting).toContain(">Tabla<");
    expect(waiting).not.toContain("<table");
    const latest = live.matches({ competition_id: 16, order: "desc", limit: 100 });
    client.setQueryData(latest.queryKey, { status: "ok", data: both } as never);
    const out = await html(<TableTab id="16" season={undefined} current={2026} />, client);
    expect(out.match(/<table/g)).toHaveLength(2);
    expect(out).not.toContain('data-testid="last-season"');
  });

  test("IA-508: with no table, the page says it in the reader's words, never the API's", async () => {
    const client = new QueryClient();
    const reason =
      "No league table is stored for this competition (cups and friendlies usually have none).";
    client.setQueryData(live.standings("16").queryKey, {
      status: "empty",
      data: null,
      reason,
    } as never);
    const out = await html(<TableTab id="16" season={undefined} current={2027} />, client);
    expect(out).toContain("Esta competición no tiene tabla");
    expect(out).not.toContain("No league table");
  });

  test("a season drawn and not begun shows how the last one ended, and says so (UX-628)", async () => {
    const client = new QueryClient();
    const drawn = {
      ...(table as object),
      season: 2027,
      seasons: [2027, 2026, 2025],
      tables: [
        {
          ...(table as unknown as { tables: object[] }).tables[0],
          rows: [1, 2, 3].map((n) => ({ ...row(n, n), team: `Por jugar ${n}`, played: 0 })),
        },
      ],
    };
    client.setQueryData(live.standings("16").queryKey, { status: "ok", data: drawn } as never);
    client.setQueryData(live.standings("16", 2026).queryKey, {
      status: "ok",
      data: table,
    } as never);
    const latest = live.matches({ competition_id: 16, order: "desc", limit: 100 });
    client.setQueryData(latest.queryKey, { status: "ok", data: both } as never);
    const out = await html(<TableTab id="16" season={undefined} current={2027} />, client);
    expect(out).toContain("De la temporada 2026: la 2027 todavía no ha empezado.");
    expect(out).not.toContain("Por jugar");
  });

  test("IA-508: a table of the last season says so under a header that names the next one", async () => {
    const client = new QueryClient();
    client.setQueryData(live.standings("16").queryKey, { status: "ok", data: table } as never);
    const latest = live.matches({ competition_id: 16, order: "desc", limit: 100 });
    client.setQueryData(latest.queryKey, { status: "ok", data: both } as never);
    const out = await html(<TableTab id="16" season={undefined} current={2027} />, client);
    expect(out).toContain("De la temporada 2026: la 2027 todavía no tiene tabla.");
    const note = await html(<LastSeasonNote of={2026} current={2027} what="tables" />);
    expect(note).toContain("De la temporada 2026: la 2027 todavía no ha empezado.");
    expect(await html(<LastSeasonNote of={2026} current={null} what="table" />)).not.toContain(
      "2026",
    );
    setLocale("en");
    expect(await html(<LastSeasonNote of={2026} current={2027} what="table" />)).toContain(
      "From the 2026 season: 2027 has no table yet.",
    );
    setLocale("es");
  });
});

describe("BE-121 (UX-330): «Fecha X de Y» in the table's head", () => {
  const base = {
    key: "l",
    label: "Premier League",
    stage: null,
    stages: [],
    phase: null,
    kind: "full",
    method: "single",
    agreement: "",
    note: "",
    is_current: true,
    rows: [],
  };
  const tableWith = (matchday: unknown, extra: Record<string, unknown>[] = []) =>
    ({
      competition_id: 39,
      season: 2026,
      snapshot_at: "",
      rows: [],
      tables: [{ ...base, matchday }, ...extra],
    }) as never;

  test("the words, from the API's numbers only", () => {
    expect(matchdayText({ current: 17, total: 38, basis: "current_round" })).toBe("Fecha 17 de 38");
    expect(matchdayText({ current: 38, total: 38, basis: "stage_finished" })).toBe(
      "Fase terminada · 38 fechas",
    );
    expect(matchdayText(null)).toBeNull();
    expect(matchdayText(undefined)).toBeNull();
    // never a round the calendar does not have
    expect(matchdayText({ current: 0, total: 38, basis: "current_round" })).toBeNull();
    expect(matchdayText({ current: 40, total: 38, basis: "current_round" })).toBeNull();
    expect(matchdayText({ current: 3, total: 0, basis: "current_round" })).toBeNull();
  });

  test("drawn above a single table; nothing at all without it", async () => {
    const out = await html(
      <ProviderTables table={tableWith({ current: 17, total: 38, basis: "current_round" })} />,
    );
    expect(out).toContain('data-testid="table-matchday"');
    expect(out).toContain("Fecha 17 de 38");
    const none = await html(<ProviderTables table={tableWith(null)} />);
    expect(none).not.toContain('data-testid="table-matchday"');
    expect(none).not.toContain("Fecha");
  });

  test("alone on the page, a table still says of which tournament it is; a league's own table says nothing more (UX-555)", async () => {
    const done = { current: 22, total: 22, basis: "stage_finished" };
    const only = (label: string) => {
      const { tables, ...rest } = tableWith(done) as unknown as { tables: object[] };
      return { ...rest, tables: [{ ...tables[0], label }] } as unknown as CompetitionTable;
    };
    const honduras = await html(<ProviderTables table={only("Primera Division: Apertura")} />);
    expect(honduras).toContain("Apertura · <span");
    expect(honduras).toContain("Fase terminada · 22 fechas");
    const england = await html(<ProviderTables table={only("Premier League")} />);
    expect(england).not.toContain("Premier League · <span");
    expect(england).toContain("Fase terminada · 22 fechas");
  });

  test("IA-514: a table PrediGol computes says so; any other says nothing of whose it is (UX-401)", async () => {
    const other = await html(<ProviderTables table={tableWith(null)} />);
    expect(other).not.toContain('data-testid="table-source"');
    expect(other).not.toContain("Calculada por PrediGol");
    const own = await html(
      <ProviderTables table={{ ...(tableWith(null) as CompetitionTable), computed: true }} />,
    );
    expect(own).toContain(
      "Calculada por PrediGol con los resultados y el reglamento de la competición.",
    );
  });

  test("with two tables in a stage, it goes after the table's name", async () => {
    const out = await html(
      <ProviderTables
        table={tableWith({ current: 5, total: 6, basis: "current_round" }, [
          { ...base, key: "b", label: "Grupo B", matchday: null },
        ])}
      />,
    );
    expect(out).toContain("Premier League · <span");
    expect(out).toContain("Fecha 5 de 6");
    expect(out).toContain("Grupo B");
  });
});

describe("UX-331 (PM-05-08): «General · Local · Visitante» on the provider's table", () => {
  const ranked = (rs: unknown[], split: "all" | "home" | "away") =>
    rankedRows(rs as never, split).map(({ rank, row, figures: f }) => ({ rank, row, ...f }));
  const side = (
    played: number,
    wins: number,
    draws: number,
    losses: number,
    gf: number,
    ga: number,
  ) => ({
    played,
    wins,
    draws,
    losses,
    goals_for: gf,
    goals_against: ga,
  });
  const row = (
    rank: number,
    team: string,
    points: number,
    home: ReturnType<typeof side> | null,
    away: ReturnType<typeof side> | null,
  ) => ({
    rank,
    team_id: rank,
    team,
    played: 4,
    wins: 0,
    draws: 0,
    losses: 0,
    goals_for: 0,
    goals_against: 0,
    points,
    form: "WWDL",
    group: null,
    description: rank === 1 ? "Promotion - Champions League" : null,
    home,
    away,
  });
  // the overall order puts Alfa first; at home, Gamma (6 points) leads; away, Beta leads on goal difference
  const rows = [
    row(1, "Alfa", 8, side(2, 1, 1, 0, 3, 2), side(2, 1, 1, 0, 2, 1)),
    row(2, "Beta", 7, side(2, 0, 1, 1, 1, 2), side(2, 2, 0, 0, 5, 1)),
    row(3, "Gamma", 6, side(2, 2, 0, 0, 4, 0), side(2, 0, 0, 2, 0, 3)),
  ];
  const tableOf = (rs: unknown[]) =>
    ({
      competition_id: 39,
      season: 2026,
      snapshot_at: "",
      rows: [],
      tables: [
        {
          key: "l",
          label: "Liga",
          stage: null,
          stages: [],
          phase: null,
          kind: "full",
          method: "single",
          agreement: "",
          note: "",
          is_current: true,
          rows: rs,
        },
      ],
    }) as never;

  test("a side counts 3 a win and 1 a draw and orders by points, goal difference and goals for", () => {
    const home = ranked(rows, "home");
    expect(home.map((r) => [r.rank, r.row.team, r.points, r.played, r.goalDiff])).toEqual([
      [1, "Gamma", 6, 2, 4],
      [2, "Alfa", 4, 2, 1],
      [3, "Beta", 1, 2, -1],
    ]);
    expect(ranked(rows, "away").map((r) => [r.row.team, r.points])).toEqual([
      ["Beta", 6],
      ["Alfa", 4],
      ["Gamma", 0],
    ]);
    // still level: as in the overall table (the provider's order), never a tiebreaker of the regulation
    const tied = [
      row(1, "Zeta", 3, side(1, 1, 0, 0, 1, 0), side(1, 0, 0, 1, 0, 1)),
      row(2, "Eta", 3, side(1, 1, 0, 0, 2, 1), side(1, 0, 0, 1, 0, 1)),
      row(3, "Ápex", 3, side(1, 1, 0, 0, 1, 0), side(1, 0, 0, 1, 0, 1)),
    ];
    expect(ranked(tied, "home").map((r) => r.row.team)).toEqual(["Eta", "Zeta", "Ápex"]);
    expect(ranked(rows, "all").map((r) => r.row.team)).toEqual(["Alfa", "Beta", "Gamma"]);
  });

  test("offered only when every row brings both sides complete", () => {
    expect(hasCompleteSplits(rows as never)).toBe(true);
    const missing = [...rows.slice(0, 2), row(3, "Gamma", 6, side(2, 2, 0, 0, 4, 0), null)];
    expect(hasCompleteSplits(missing as never)).toBe(false);
    const nulls = [
      ...rows.slice(0, 2),
      row(
        3,
        "Gamma",
        6,
        { ...side(2, 2, 0, 0, 4, 0), wins: null } as never,
        side(2, 0, 0, 2, 0, 3),
      ),
    ];
    expect(hasCompleteSplits(nulls as never)).toBe(false);
    expect(hasCompleteSplits(rows.slice(0, 1) as never)).toBe(false);
  });

  test("the choice above the table; the side's note under it", async () => {
    const all = await html(<ProviderTables table={tableOf(rows)} />);
    expect(all).toContain('data-testid="table-venue"');
    expect(all).toContain("General");
    expect(all).toContain("Local");
    expect(all).toContain("Visitante");
    expect(all).not.toContain('data-testid="table-venue-note"');
    const home = await html(<ProviderTables table={tableOf(rows)} initialSplit="home" />);
    expect(home).toContain('data-testid="table-venue-note"');
    expect(home).toContain(
      "Solo los partidos de local. El orden: puntos, diferencia de goles y goles a favor.",
    );
    expect(home).toContain("Liga · Local");
    expect(home.indexOf("Gamma")).toBeLessThan(home.indexOf("Alfa"));
    const none = await html(
      <ProviderTables
        table={tableOf([...rows.slice(0, 2), row(3, "Gamma", 6, null, null)])}
        initialSplit="home"
      />,
    );
    expect(none).not.toContain('data-testid="table-venue"');
    expect(none).not.toContain('data-testid="table-venue-note"');
    expect(none.indexOf("Alfa")).toBeLessThan(none.indexOf("Gamma"));
  });

  test("in English", async () => {
    setLocale("en");
    const home = await html(<ProviderTables table={tableOf(rows)} initialSplit="away" />);
    expect(home).toContain("Overall");
    expect(home).toContain(
      "Away matches only. The order: points, goal difference and goals scored.",
    );
    setLocale("es");
  });
});

describe("UX-363: what each place gives, marked in the competition's own table", () => {
  const side = { played: 1, wins: 1, draws: 0, losses: 0, goals_for: 1, goals_against: 0 };
  const row = (rank: number, team: string, extra: Record<string, unknown> = {}) => ({
    rank,
    team_id: rank,
    team,
    played: 2,
    points: 9 - rank,
    goals_diff: 0,
    description: null,
    zone: null,
    place: null,
    home: side,
    away: side,
    ...extra,
  });
  const tableOf = (rows: unknown[], reviewed?: boolean) =>
    ({
      competition_id: 67,
      season: 2026,
      snapshot_at: "",
      rows: [],
      tables: [
        {
          key: "l",
          label: "Premier Soccer League",
          stage: null,
          stages: [],
          phase: null,
          kind: "full",
          method: "single",
          agreement: "",
          note: "",
          is_current: true,
          zones_reviewed: reviewed,
          rows,
        },
      ],
    }) as never;
  const marks = (out: string) =>
    [...out.matchAll(/aria-label="([^"]+)"[^>]*data-mark="(\w+)"/g)].map((m) => [m[2], m[1]]);

  const read = [
    row(1, "Sundowns", { zone: "title", place: null, description: "Title" }),
    row(2, "Amazulu"),
    row(15, "Galaxy", { zone: "relegation", place: "relegation_playoff" }),
    row(16, "Polokwane", { zone: "relegation", place: "relegation" }),
  ];

  test("by the season's rules, as a club's page and a match say it, with where they come from", async () => {
    const out = await html(<ProviderTables table={tableOf(read, true)} />);
    expect(marks(out)).toEqual([
      ["up", "Clasifica o asciende: Título"],
      ["playoff", "Promoción o playoff de permanencia: Playoff de permanencia"],
      ["down", "Desciende: Descenso directo"],
    ]);
    expect(out).toContain('data-testid="table-marks"');
    expect(out).toContain("Según el reglamento de la temporada");
  });

  test("the marks belong to the whole table: none at home or away", async () => {
    const out = await html(<ProviderTables table={tableOf(read, true)} initialSplit="home" />);
    expect(marks(out)).toEqual([]);
    expect(out).not.toContain('data-testid="table-marks"');
  });

  test("a table nobody reviewed, by the provider's words and saying so; without words, no mark and no legend", async () => {
    const provider = await html(
      <ProviderTables
        table={tableOf([
          row(1, "Alfa", { description: "Relegation - Division 1" }),
          row(2, "Beta"),
        ])}
      />,
    );
    expect(marks(provider)).toEqual([["down", "Desciende"]]);
    expect(provider).toContain("Según la tabla de la competición");
    const none = await html(<ProviderTables table={tableOf([row(1, "Alfa"), row(2, "Beta")])} />);
    expect(marks(none)).toEqual([]);
    expect(none).not.toContain('data-testid="table-marks"');
  });
});
