/// <reference types="bun" />
/** «Jugadores» beside «Equipos» (UX-339, UX-373; lámina J01; BE-127): the leaders, the highlights, the table, the filters and the switch. */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { CompetitionSummary, TeamRef } from "@/lib/api/v1/types";
import type { Leader, LeaderList, PlayerSummary } from "@/lib/api/v1/types_center";
import type { ComputedLeaderList } from "@/lib/api/v1/types_playerleaders";
import type {
  PlayerHighlight,
  PlayerHighlightsOut,
  SeasonPlayerRow,
} from "@/lib/api/v1/types_seasonplayers";
import { parseTeamsSearch } from "@/product/teams/teamsSearch";
import { ExploreTable } from "./ExploreTable";
import { didText } from "./highlightText";
import { Highlights } from "./Highlights";
import {
  cellText,
  countedLists,
  filterPlayers,
  formatValue,
  hubChoices,
  hubCompetitions,
  hubLists,
  nationalityChoices,
  OPEN_KINDS,
  openLists,
  type HubList,
  type LeaderKind,
} from "./hubModel";
import { LeaderCard, LeadersBlock } from "./Leaders";
import { PillSelect } from "./pieces";
import { PlayerRows } from "./PlayersHub";
import "./hubText";

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <>{node}</> }),
    history: createMemoryHistory({ initialEntries: ["/teams?tab=players"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const club = (id: number, name: string): TeamRef => ({
  id,
  name,
  provider_team_id: 900 + id,
  logo_url: null,
});

const leader = (rank: number, name: string, over: Partial<Leader> = {}): Leader => ({
  rank,
  provider_player_id: rank,
  player_id: rank * 10,
  name,
  photo_url: "https://media.api-sports.io/football/players/9.png",
  team_id: 1,
  provider_team_id: 1,
  team: "Unión Caribe",
  team_logo: null,
  appearances: 19,
  minutes: 1604,
  goals: 11,
  assists: 2,
  penalties_scored: 0,
  yellow_cards: 3,
  yellowred_cards: 0,
  red_cards: 0,
  rating: null,
  unrated_matches: 0,
  ...over,
});

const COUNTED: LeaderList[] = [
  {
    kind: "topscorers",
    rows: [
      leader(1, "S. Quintero"),
      leader(2, "J. Ramírez", { goals: 9 }),
      leader(3, "M. Villamil", { goals: 9 }),
      leader(4, "R. Pacheco", { goals: 8 }),
      leader(5, "Sin dato", { goals: null }),
    ],
    provenance: { source: "x" } as LeaderList["provenance"],
  },
  { kind: "topassists", rows: [], provenance: { source: "x" } as LeaderList["provenance"] },
];

const entry = (rank: number, name: string, value: number, total: number | null = null) => ({
  rank,
  player_id: rank * 100,
  player_name: name,
  photo_url: `https://media.api-sports.io/football/players/${rank}.png`,
  team: club(2, "Cordillera"),
  value,
  total,
  matches_with_data: 18,
  minutes_with_data: 1512,
});

const COMPUTED: ComputedLeaderList[] = [
  { metric: "goals", mode: "total", min_minutes: 0, entries: [entry(1, "S. Quintero", 11, 11)] },
  {
    metric: "goals",
    mode: "per90",
    min_minutes: 450,
    entries: [entry(1, "R. Guerrero", 0.703, 4)],
  },
  {
    metric: "shots_total",
    mode: "total",
    min_minutes: 0,
    entries: [entry(1, "R. Pacheco", 49, 49)],
  },
  {
    metric: "shots_total",
    mode: "per90",
    min_minutes: 450,
    entries: [entry(1, "A. Torres", 2.853, 44)],
  },
  {
    metric: "shots_on_target",
    mode: "total",
    min_minutes: 0,
    entries: [entry(1, "S. Quintero", 29, 29)],
  },
  { metric: "shots_on_target", mode: "per90", min_minutes: 450, entries: [] },
  { metric: "rating", mode: "mean", min_minutes: 450, entries: [entry(1, "M. Villamil", 7.52)] },
];

describe("the leaders, each as its source gives it", () => {
  test("J01's order in both modes; a list without rows is left out, and the mean rating is in both", () => {
    expect(hubLists("total", COMPUTED).map((l) => l.kind)).toEqual([
      "goals",
      "shots_on_target",
      "shots_total",
      "rating",
    ]);
    const per90 = hubLists("per90", COMPUTED);
    expect(per90.map((l) => [l.kind, l.mode])).toEqual([
      ["goals", "per90"],
      ["shots_total", "per90"],
      ["rating", "mean"],
    ]);
    expect(per90[0]?.entries[0]).toMatchObject({
      name: "R. Guerrero",
      value: 0.703,
      total: 4,
      minutes: 1512,
      photo: "https://media.api-sports.io/football/players/1.png",
    });
    expect(hubLists("total", COMPUTED)[0]?.entries[0]?.total).toBeNull();
  });

  test("an answer from before the photo and the total still reads", () => {
    const { photo_url: _p, total: _t, ...old } = entry(1, "S. Quintero", 2.1);
    const lists = hubLists("per90", [
      { metric: "shots_total", mode: "per90", min_minutes: 450, entries: [old] },
    ]);
    expect(lists[0]?.entries[0]).toMatchObject({ photo: null, total: null });
  });

  test("the lists of its page, for a league without player statistics: equal values share a place, no figure no row", () => {
    const lists = countedLists(COUNTED);
    expect(lists.map((l) => l.kind)).toEqual(["goals"]);
    expect(lists[0]?.entries.map((e) => [e.rank, e.name])).toEqual([
      [1, "S. Quintero"],
      [2, "J. Ramírez"],
      [2, "M. Villamil"],
      [4, "R. Pacheco"],
    ]);
  });

  test("a figure reads as a whole total, a rate with two decimals and a mean with one or two", () => {
    expect(formatValue(1604, "total", "es-CO")).toBe("1.604");
    expect(formatValue(2.853, "per90", "es-CO")).toBe("2,85");
    expect(formatValue(7.5, "mean", "es-CO")).toBe("7,5");
    expect(formatValue(7.52, "mean", "es-CO")).toBe("7,52");
  });

  test("per 90, a row says the total and the minutes behind; the first five, and the rest when asked", async () => {
    const [goals] = hubLists("per90", COMPUTED);
    const markup = await html(<LeaderCard list={goals!} titled />);
    expect(markup).toContain("Cordillera · 4 en 1512 min");
    expect(markup).toContain("0,70");
    expect(markup).toContain('src="/media/football/players/1.png"');
    expect(markup).toContain('href="/players/100"');
    expect(markup).not.toContain("Lista completa");
    const many = {
      ...goals!,
      entries: Array.from({ length: 20 }, (_, i) => goals!.entries[0]!).map((e, i) => ({
        ...e,
        playerId: i + 1,
      })),
    };
    const long = await html(<LeaderCard list={many} titled />);
    expect(long).toContain("Lista completa");
    expect(long.match(/data-testid="hub-leader-value"/g)).toHaveLength(5);
  });

  test("a phone opens one list with its pills; without a rate there is no «Por 90 minutos»", async () => {
    const markup = await html(
      <LeadersBlock
        lists={hubLists("total", COMPUTED)}
        mode="total"
        onMode={() => {}}
        minMinutes={450}
        season={2026}
        told={{ matches: 120, played: 120 }}
        unnamed={0}
      />,
    );
    expect(markup).toContain('data-testid="hub-list-goals"');
    expect(markup).not.toContain('data-testid="hub-list-shots_on_target"');
    expect(markup).toContain('data-testid="hub-kind-shots_on_target"');
    expect(markup).toContain("Temporada 2026 · En 120 partidos");
    expect(markup).toContain("450 minutos o más");
    expect(markup).toContain("A igualdad, va antes quien jugó menos minutos.");
    expect(markup).not.toContain("no les pone autor");
    const page = await html(
      <LeadersBlock
        lists={countedLists(COUNTED)}
        mode="total"
        minMinutes={0}
        season={2026}
        told={null}
        unnamed={12}
        note="Lo que esta liga no da."
      />,
    );
    expect(page).not.toContain("Por 90 minutos");
    expect(page).not.toContain("estadísticas por jugador");
    expect(page).toContain("Lo que esta liga no da. 12 goles no tienen autor registrado.</p>");
  });

  test("a season without the statistics of every match says of how many, and a man without a page has no way to one", async () => {
    const [goals] = hubLists("total", [
      {
        metric: "goals",
        mode: "total",
        min_minutes: 0,
        entries: [
          {
            ...entry(1, "Sin Ficha", 9, 9),
            player_id: null,
            matches_with_data: null,
            minutes_with_data: null,
          },
        ],
      },
    ]);
    const markup = await html(
      <LeadersBlock
        lists={[goals!]}
        mode="total"
        onMode={() => {}}
        minMinutes={450}
        season={2026}
        told={{ matches: 199, played: 242 }}
        unnamed={1}
      />,
    );
    expect(markup).toContain("Temporada 2026 · En 199 de 242 partidos");
    expect(markup).toContain("1 gol no tiene autor registrado.");
    expect(markup).toContain("Sin Ficha");
    expect(markup).not.toContain('href="/players/');
    expect(markup).not.toContain(" min<");
  });
});

describe("the lists that open side by side (UX-390)", () => {
  const list = (kind: LeaderKind): HubList => ({ kind, mode: "total", entries: [] });
  const open = (kinds: LeaderKind[], drawn: readonly LeaderKind[]) =>
    openLists(kinds.map(list), drawn).map((x) => x.map((l) => l.kind));

  test("a league with every figure opens the ones J01 draws", () => {
    const all: LeaderKind[] = [
      "goals",
      "shots_on_target",
      "assists",
      "shots_total",
      "passes_key",
      "rating",
    ];
    expect(open(all, OPEN_KINDS.desktop)).toEqual([
      ["goals", "shots_on_target", "assists", "passes_key"],
      ["shots_total", "rating"],
    ]);
    expect(open(all, OPEN_KINDS.tablet)[0]).toEqual(["goals", "shots_on_target"]);
  });

  test("one with two or three shows them together, and none waits alone", () => {
    expect(open(["goals", "yellow_cards"], OPEN_KINDS.desktop)).toEqual([
      ["goals", "yellow_cards"],
      [],
    ]);
    expect(open(["goals", "yellow_cards"], OPEN_KINDS.tablet)).toEqual([
      ["goals", "yellow_cards"],
      [],
    ]);
    expect(open(["goals", "assists", "yellow_cards"], OPEN_KINDS.tablet)).toEqual([
      ["goals", "assists"],
      ["yellow_cards"],
    ]);
  });
});

const highlight = (over: Partial<PlayerHighlight> = {}): PlayerHighlight => ({
  rank: 1,
  player_id: 7,
  name: "A. Torres",
  photo_url: null,
  position: "Attacker",
  team: club(2, "Cordillera"),
  rating: 8.6,
  minutes: 90,
  fixture_id: 70,
  kickoff_at: "2026-12-20T20:00:00Z",
  home: club(1, "Sp. Sabana"),
  away: club(2, "Cordillera"),
  goals_home: 0,
  goals_away: 2,
  goals: 1,
  assists: 1,
  shots_total: 3,
  shots_on_target: 2,
  passes_key: 4,
  saves: null,
  clean_sheet: false,
  ...over,
});

describe("the highlights: the provider's rating and what he did", () => {
  test("goals and assists together, then his shots; a goalkeeper, his saves and his clean sheet", () => {
    expect(didText(highlight())).toBe("1 gol y 1 asistencia · 3 tiros, 2 al arco");
    expect(didText(highlight({ assists: null, goals: 2 }))).toBe("2 goles · 3 tiros, 2 al arco");
    expect(didText(highlight({ goals: null, assists: 0, shots_on_target: 0 }))).toBe(
      "3 tiros · 4 pases clave",
    );
    expect(
      didText(highlight({ position: "Goalkeeper", saves: 5, clean_sheet: true, goals: null })),
    ).toBe("5 atajadas · arco en cero");
    expect(
      didText(highlight({ goals: null, assists: null, shots_total: null, passes_key: null })),
    ).toBe("");
  });

  test("the round in the reader's words, the match with its score, and the way to both", async () => {
    const data: PlayerHighlightsOut = {
      version: "player-highlights-v1",
      competition: { id: 1, name: "Liga", country: null },
      season: 2026,
      round: "Regular Season - 5",
      matches: 10,
      entries: [highlight()],
      rating_label: "x",
      source: "x",
    };
    const markup = await html(<Highlights data={data} />);
    expect(markup).toMatch(/Destacados · (Fecha|Fecha) 5/);
    expect(markup).toContain("Sp. Sabana 0 – 2 Cordillera");
    expect(markup).toContain('href="/matches/70"');
    expect(markup).toContain('href="/players/7"');
    expect(markup).toContain("Delantero · Cordillera");
    expect(markup).toContain("8,6");
    expect(await html(<Highlights data={{ ...data, entries: [] }} />)).not.toContain("Destacados");
  });
});

const row = (id: number, over: Partial<SeasonPlayerRow> = {}): SeasonPlayerRow => ({
  player_id: id,
  name: `Jugador ${id}`,
  photo_url: null,
  team: club(1, "Unión Caribe"),
  position: "Attacker",
  nationality: "Colombia",
  matches: 19,
  minutes: 1604,
  goals: 11,
  assists: 2,
  shots_total: 61,
  shots_on_target: 29,
  shots_on_target_pct: 47.5,
  passes_key: 12,
  dribbles_success: null,
  yellow_cards: 4,
  rating: 7.43,
  short_sample: false,
  ...over,
});

describe("«Explorar»: every player of the season", () => {
  test("a cell: whole figures, the share in percent, the rating with one decimal and «—» for what nobody measured", () => {
    expect(cellText(row(1), "minutes", "es-CO")).toBe("1.604");
    expect(cellText(row(1), "shots_on_target_pct", "es-CO")).toBe("48\u00a0%");
    expect(cellText(row(1), "rating", "es-CO")).toBe("7,4");
    expect(cellText(row(1), "dribbles_success", "es-CO")).toBe("—");
    expect(cellText(row(1, { goals: 0 }), "goals", "es-CO")).toBe("0");
  });

  test("the first column stays, the column sorted says so, a short sample goes in grey and there is a way to the next ones", async () => {
    const markup = await html(
      <ExploreTable
        rows={[row(1), row(2, { short_sample: true })]}
        total={160}
        sort="shots_on_target"
        onSort={() => {}}
        onMore={() => {}}
        minMinutes={450}
      />,
    );
    expect(markup).toContain("sticky left-0");
    expect(markup).toContain('aria-sort="descending"');
    expect(markup).toContain('href="/players/2"');
    expect(markup).toContain("160 jugadores");
    expect(markup).toContain("ordenado por tiros al arco");
    expect(markup).toContain(
      "En gris, con menos de 450 minutos: un solo partido mueve mucho la media.",
    );
    expect(markup).toContain("Mostrar 20 más");
    expect(markup).toContain("overflow-x-auto");
    expect(markup).not.toContain('data-testid="hub-sort-yellow_cards"');
    // on a phone the order's own column is the first beside the name (UX-390): in its place it was beyond the edge
    const heads = [...markup.matchAll(/data-testid="hub-sort-(\w+)"/g)].map((m) => m[1]);
    expect(heads.slice(0, 4)).toEqual(["shots_on_target", "matches", "minutes", "goals"]);
    expect(heads.filter((c) => c === "shots_on_target")).toHaveLength(1);
    // on a phone the position is short, as lámina J01 has it, and no name is cut with «…» (UX-438)
    expect(markup).toContain('<abbr title="Delantero" class="no-underline">Del.</abbr>');
    expect(markup).not.toContain("truncate");
    const last = await html(
      <ExploreTable rows={[row(1)]} total={1} sort="goals" onSort={() => {}} minMinutes={450} />,
    );
    expect(last).not.toContain("Mostrar");
    expect(last).not.toContain("va en gris");
  });
});

const player = (id: number, over: Partial<PlayerSummary> = {}): PlayerSummary => ({
  id,
  provider_player_id: id,
  name: `Jugador ${id}`,
  nationality: "Colombia",
  position: "Attacker",
  birth_date: null,
  team_id: 1,
  team: "Unión Caribe",
  apps: 10,
  minutes: 900,
  goals: 3,
  assists: 1,
  avg_rating: "7.1",
  last_played: null,
  ...over,
});

describe("the search and its filters", () => {
  const all = [
    player(1, { position: "G", nationality: "Argentina" }),
    player(2),
    player(3, { position: "Midfielder" }),
  ];

  test("position reads the provider's letter and word alike; nationality as sent", () => {
    const ids = (f: Parameters<typeof filterPlayers>[1]) => filterPlayers(all, f).map((p) => p.id);
    expect(ids({ position: "Goalkeeper", nationality: null })).toEqual([1]);
    expect(ids({ position: null, nationality: "Colombia" })).toEqual([2, 3]);
    expect(ids({ position: null, nationality: null })).toEqual([1, 2, 3]);
  });

  test("the nationalities, each once and by the reader's name of it", () => {
    const label = (e: string) => (e === "Germany" ? "Alemania" : e);
    expect(nationalityChoices(["Colombia", null, "Germany", "Colombia"], label)).toEqual([
      { value: "Germany", label: "Alemania" },
      { value: "Colombia", label: "Colombia" },
    ]);
  });

  test("a player found: his team, his position and his country, and the way to his page", async () => {
    const markup = await html(<PlayerRows players={all} />);
    expect(markup).toContain('href="/players/1"');
    expect(markup).toContain("Unión Caribe · Arquero · Argentina");
  });
});

describe("the competitions, the address and the switch", () => {
  test("the competitions PrediGol follows with a season, top tier and most matches first; the friendlies are no season", () => {
    const c = (id: number, over: Partial<CompetitionSummary>) =>
      ({
        id,
        provider_league_id: 5000 + id,
        name: `Liga ${id}`,
        country: "Colombia",
        tier: 1,
        is_tracked: true,
        current_season: 2026,
        fixtures: 100,
        ...over,
      }) as CompetitionSummary;
    const ids = hubCompetitions([
      c(1, { tier: null }),
      c(2, { fixtures: 300 }),
      c(3, {}),
      c(4, { is_tracked: false }),
      c(5, { current_season: null }),
      c(6, { fixtures: 0 }),
      c(7, { provider_league_id: 667, fixtures: 8483 }),
      c(8, { provider_league_id: 10 }),
    ]).map((x) => x.id);
    expect(ids).toEqual([2, 3, 1, 4]);
  });

  test("the most followed open the list, and the rest go by region and country (UX-560)", () => {
    const c = (id: number, name: string, country: string | null, country_code: string | null) => ({
      id,
      name,
      country,
      country_code,
    });
    const all = [
      c(1, "Serie A", "Italy", "IT"),
      c(2, "Primera A", "Colombia", "CO"),
      c(3, "Liga Nacional", "Guatemala", "GT"),
      c(4, "Primera B", "Colombia", "CO"),
      c(5, "Copa Oro", null, null),
      c(6, "Super League", "Greece", null),
      c(7, "Serie B", "Bolivia", "BO"),
      c(8, "Liga", "Belgium", "BE"),
    ];
    const label = (x: (typeof all)[number]) => [x.country, x.name].filter(Boolean).join(" · ");
    const { first, regions } = hubChoices(all, label, 2);
    expect(first.map((x) => x.id)).toEqual([1, 2]);
    expect(regions.map((g) => [g.region, g.items.map((x) => x.id)])).toEqual([
      ["sudamerica", [7, 4]],
      ["europa", [8, 6]],
      ["norte", [3]],
      ["internacional", [5]],
    ]);
    expect(hubChoices(all.slice(0, 2), label)).toEqual({ first: all.slice(0, 2), regions: [] });
    const list = renderToStaticMarkup(
      <PillSelect
        label="Competición"
        text="Italia · Serie A"
        value="1"
        on
        options={[{ value: "1", label: "Italia · Serie A" }]}
        groups={[{ label: "Sudamérica", options: [{ value: "4", label: "Colombia · Primera B" }] }]}
        onChange={() => {}}
        testId="hub-competition"
      />,
    );
    expect(list).toContain('<optgroup label="Sudamérica"><option value="4">Colombia · Primera B<');
    expect(list).toMatch(/<option value="1" selected="">Italia · Serie A<\/option><optgroup/);
  });

  test("the address keeps the tab, the competition and the team, and nothing else", () => {
    expect(parseTeamsSearch({ tab: "players", c: "2", team: 16 })).toEqual({
      tab: "players",
      c: 2,
      team: 16,
    });
    expect(parseTeamsSearch({ tab: "other", c: "x", team: -1 })).toEqual({});
  });

  test("off, «Equipos» is the page it was; on, the tab sits in the same section, inside the page's own chunk", () => {
    const src = readFileSync(new URL("../teams/TeamsPage.tsx", import.meta.url), "utf8");
    expect(src).toContain("if (!playersHub || !open) return <TeamsDirectory />;");
    expect(src).toContain('from "@/product/players/PlayersHub"');
    const nav = readFileSync(new URL("../../components/layout/nav.ts", import.meta.url), "utf8");
    expect(nav).not.toContain("players_hub");
  });

  test("no probability of a player in the tab's code", () => {
    for (const file of readdirSync(new URL(".", import.meta.url))) {
      if (file.includes(".test.")) continue;
      const src = readFileSync(new URL(`./${file}`, import.meta.url), "utf8");
      for (const banned of ["probab", "player_markets", "forecast"]) {
        expect(src.replace(/^ \*.*$/gm, "")).not.toContain(banned);
      }
    }
  });
});
