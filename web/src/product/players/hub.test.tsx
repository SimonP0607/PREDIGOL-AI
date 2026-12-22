/// <reference types="bun" />
/** «Jugadores» beside «Equipos» (UX-339; lámina J01; BE-127): the lists, the filters, the squad table and the switch. */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { CompetitionSummary } from "@/lib/api/v1/types";
import type { Leader, LeaderList, PlayerSummary } from "@/lib/api/v1/types_center";
import type { ComputedLeaderList } from "@/lib/api/v1/types_playerleaders";
import { parseTeamsSearch } from "@/product/teams/teamsSearch";
import { filterPlayers, formatValue, hubCompetitions, hubLists, nationalities } from "./hubModel";
import { LeadersBlock, TeamSquad } from "./PlayersHub";
import { sortSquad } from "./squad";
import "./hubText";

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <>{node}</> }),
    history: createMemoryHistory({ initialEntries: ["/teams?tab=players"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const leader = (rank: number, name: string, over: Partial<Leader> = {}): Leader => ({
  rank,
  provider_player_id: rank,
  player_id: rank * 10,
  name,
  photo_url: "https://media.example/p.png",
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

const PROVIDER: LeaderList[] = [
  {
    kind: "topscorers",
    rows: [leader(1, "S. Quintero"), leader(2, "J. Ramírez", { goals: 9 })],
    provenance: { source: "x" } as LeaderList["provenance"],
  },
  { kind: "topassists", rows: [], provenance: { source: "x" } as LeaderList["provenance"] },
];

const entry = (rank: number, name: string, value: number) => ({
  rank,
  player_id: rank * 100,
  player_name: name,
  team: { id: 2, name: "Cordillera", provider_team_id: 2 },
  value,
  matches_with_data: 18,
  minutes_with_data: 1512,
});

const COMPUTED: ComputedLeaderList[] = [
  {
    metric: "shots_total",
    mode: "total",
    min_minutes: 0,
    entries: [entry(1, "R. Pacheco", 49)],
  },
  {
    metric: "shots_total",
    mode: "per90",
    min_minutes: 450,
    entries: [entry(1, "A. Torres", 2.853)],
  },
  { metric: "shots_on_target", mode: "per90", min_minutes: 450, entries: [] },
  { metric: "rating", mode: "mean", min_minutes: 450, entries: [entry(1, "M. Villamil", 7.52)] },
];

describe("the leaders mix the provider's lists and PrediGol's, each as it is", () => {
  test("«Total»: J01's order, a list without rows left out", () => {
    const lists = hubLists("total", PROVIDER, COMPUTED);
    expect(lists.map((l) => l.kind)).toEqual(["goals", "shots_total", "rating"]);
    expect(lists[0]?.entries[0]).toMatchObject({ name: "S. Quintero", value: 11, playerId: 10 });
    expect(lists[2]?.mode).toBe("mean");
  });

  test("«Por 90 minutos»: only the lists PrediGol ranks itself, never a rate from the provider's top 20", () => {
    const lists = hubLists("per90", PROVIDER, COMPUTED);
    expect(lists.map((l) => l.kind)).toEqual(["shots_total", "rating"]);
    expect(lists[0]?.minMinutes).toBe(450);
    expect(lists[0]?.entries[0]?.value).toBe(2.853);
  });

  test("a figure reads as a whole total, a rate with two decimals and a mean with one or two", () => {
    expect(formatValue(1604, "total", "es-CO")).toBe("1.604");
    expect(formatValue(2.853, "per90", "es-CO")).toBe("2,85");
    expect(formatValue(7.5, "mean", "es-CO")).toBe("7,5");
    expect(formatValue(7.52, "mean", "es-CO")).toBe("7,52");
  });

  test("the block names the source's rules and draws the provider's photo", async () => {
    const lists = hubLists("total", PROVIDER, COMPUTED);
    const markup = await html(
      <LeadersBlock
        lists={lists}
        minMinutes={450}
        season={2026}
        matches={120}
        footer={["Regla del vacío.", "Valoración del proveedor, de 1 a 10.", "Fuente."]}
      />,
    );
    expect(markup).toContain('data-testid="hub-leaders-list"');
    expect(markup).toContain('href="/players/10"');
    expect(markup).toContain("Temporada 2026");
    expect(markup).toContain("450 minutos o más");
    expect(markup).toContain("Valoración del proveedor, de 1 a 10.");
    expect(markup).toContain("solo en total");
    // the provider's photo, by the owner's decision of 21-dic (UX-342)
    expect(markup).toContain('src="https://media.example/p.png"');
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

describe("the players a list keeps and how the squad sorts", () => {
  const all = [
    player(1, { position: "G", nationality: "Argentina", minutes: 1800, goals: 0 }),
    player(2, { minutes: 400, goals: 5 }),
    player(3, { position: "Midfielder", minutes: null, goals: null, avg_rating: null }),
  ];

  test("position reads the provider's letter and word alike; nationality as sent", () => {
    expect(
      filterPlayers(all, { position: "Goalkeeper", nationality: "all" }).map((p) => p.id),
    ).toEqual([1]);
    expect(
      filterPlayers(all, { position: "all", nationality: "Colombia" }).map((p) => p.id),
    ).toEqual([2, 3]);
    expect(nationalities(all, (e) => (e === "Argentina" ? "Argentina" : "Colombia"))).toEqual([
      { value: "Argentina", label: "Argentina" },
      { value: "Colombia", label: "Colombia" },
    ]);
  });

  test("a column sorts highest first and a figure the API does not tell goes last, never as 0", () => {
    expect(sortSquad(all, "minutes").map((p) => p.id)).toEqual([1, 2, 3]);
    expect(sortSquad(all, "goals").map((p) => p.id)).toEqual([2, 1, 3]);
    expect(sortSquad(all, "rating").map((p) => p.id)).toEqual([1, 2, 3]);
  });

  test("the table: every column on a phone, a «—» for what the API does not tell, each row to the profile", async () => {
    const markup = await html(<TeamSquad team="Unión Caribe" players={all} />);
    expect(markup).toContain("Plantilla de Unión Caribe");
    expect(markup).toContain('aria-sort="descending"');
    expect(markup).toContain("Ordenar por minutos");
    expect(markup).toContain('href="/players/3"');
    expect(markup).toContain("Portero");
    expect(markup).toContain("—");
    expect(markup).not.toContain("overflow-x-auto");
    expect(markup).not.toContain("min-w-[34rem]");
  });
});

describe("the competitions, the address and the switch", () => {
  test("the competitions PrediGol follows with a season, top tier and most matches first", () => {
    const c = (id: number, over: Partial<CompetitionSummary>) =>
      ({
        id,
        name: `C${id}`,
        is_tracked: true,
        tier: 1,
        fixtures: 10,
        current_season: 2026,
        ...over,
      }) as CompetitionSummary;
    const out = hubCompetitions([
      c(1, { tier: 2 }),
      c(2, { fixtures: 300 }),
      c(3, { current_season: null }),
      c(4, { is_tracked: false }),
      c(5, {}),
    ]);
    expect(out.map((x) => x.id)).toEqual([2, 5, 1, 4]);
  });

  test("the address opens «Jugadores» only with valid values", () => {
    expect(parseTeamsSearch({ tab: "players", c: "39", team: "33" })).toEqual({
      tab: "players",
      c: 39,
      team: 33,
    });
    expect(parseTeamsSearch({ tab: "x", c: "-1", team: "a" })).toEqual({});
  });

  test("off, «Equipos» is the page it was; on, the tab sits in the same section, inside the page's own chunk", () => {
    const src = readFileSync(new URL("../teams/TeamsPage.tsx", import.meta.url), "utf8");
    expect(src).toContain("if (!playersHub || !open) return <TeamsDirectory />;");
    expect(src).toContain('from "@/product/players/PlayersHub"');
    const nav = readFileSync(new URL("../../components/layout/nav.ts", import.meta.url), "utf8");
    expect(nav).not.toContain("players_hub");
  });

  test("no probability of a player in the tab's code", () => {
    const src = readFileSync(new URL("./PlayersHub.tsx", import.meta.url), "utf8");
    for (const banned of ["probab", "player_markets", "forecast"]) {
      expect(src.replace(/^ \*.*$/gm, "")).not.toContain(banned);
    }
  });
});
