/// <reference types="bun" />
/**
 * The readers' global search (UX-153): grouping in the maqueta's order, honest kick-off reading, where a hit leads, the
 * recents kept on this device only, and the keys that open it.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { SearchHit } from "@/lib/api/v1/types";
import type { SearchV2 } from "@/lib/api/v1/types_search";
import {
  cleanQuery,
  entriesOfV2,
  leadOf,
  mineFirst,
  groupHits,
  hitKickoff,
  hitLink,
  hitPlace,
  hitTitle,
  MAX_RECENT,
  opensSearch,
  pushRecent,
  readRecent,
  withMine,
  RECENT_KEY,
  saysTyped,
  suggestionsOfV2,
  withSides,
  writeRecent,
  type SearchGroup,
} from "./model";
import { SearchButton } from "./SearchButton";

setLocale("es");

const hits: SearchHit[] = [
  { type: "fixture", id: 9, label: "Millonarios v Santa Fe", sublabel: "2026-11-20 01:30 UTC" },
  { type: "competition", id: 3, label: "Liga BetPlay", sublabel: "Colombia" },
  { type: "team", id: 7, label: "Millonarios", sublabel: "Colombia" },
];

function memory(seed: Record<string, string> = {}) {
  const m = new Map(Object.entries(seed));
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k),
    m,
  };
}

describe("the answer", () => {
  test("while the next answer comes, only the rows that still say what is typed stay (UX-592)", () => {
    const nacional = {
      type: "team",
      id: 1,
      label: "Atlético Nacional",
      sublabel: "Colombia",
    } as const;
    expect(["na", "NACIO", "atletico nac", "atl"].every((q) => saysTyped(nacional, q))).toBe(true);
    expect(
      ["nacionales", "cional", "millonarios", "atletico m"].some((q) => saysTyped(nacional, q)),
    ).toBe(false);
    // a match, by either of its teams
    expect(
      saysTyped({ type: "fixture", id: 9, label: "Millonarios v Santa Fe", sublabel: "" }, "santa"),
    ).toBe(true);
  });

  test("grouped as the maqueta: teams, competitions, matches; empty groups are not drawn", () => {
    expect(groupHits(hits).map((g) => g.group)).toEqual(["team", "competition", "fixture"]);
    expect(groupHits([hits[1]!]).map((g) => g.group)).toEqual(["competition"]);
    expect(groupHits([])).toEqual([]);
  });

  test("the kick-off is read as an instant, or not at all", () => {
    expect(hitKickoff("2026-11-20 01:30 UTC")).toBe("2026-11-20T01:30:00Z");
    expect(hitKickoff("Colombia")).toBeNull();
    expect(hitKickoff("2026-11-20 01:30")).toBeNull();
  });

  test("where a hit leads: the match, the competition's matches, the team's matches (profiles come later)", () => {
    expect(hitLink(hits[0]!)).toEqual({ to: "/matches/$fixtureId", params: { fixtureId: "9" } });
    expect(hitLink(hits[1]!)).toEqual({ to: "/matches", search: { competition: 3 } });
    expect(hitLink(hits[2]!)).toEqual({ to: "/matches", search: { q: "Millonarios" } });
    // with the profiles open (UX-154), a team opens its profile
    expect(hitLink(hits[2]!, true)).toEqual({ to: "/teams/$teamId", params: { teamId: "7" } });
  });

  test("the query: spaces folded, at most 60 characters", () => {
    expect(cleanQuery("  real   madrid ")).toBe("real madrid");
    expect(cleanQuery("x".repeat(90))).toHaveLength(60);
  });
});

const group = <T,>(items: T[] = []) => ({
  items,
  missing_reason: items.length ? null : "sin_resultados",
});
const v2 = (over: Partial<SearchV2["groups"]> = {}, mean: string[] = []): SearchV2 => ({
  query: "atletico",
  normalized: "atletico",
  groups: {
    teams: group([{ kind: "team", id: 101, label: "Atlético Ejemplo", sublabel: "Ejemplandia" }]),
    national_teams: group([{ kind: "national_team", id: 5, label: "España", sublabel: "España" }]),
    players: group([
      { kind: "player", id: 301, label: "J. Atletiquez", sublabel: "Atlético Ejemplo" },
    ]),
    competitions: group([
      { kind: "competition", id: 3, label: "Liga BetPlay", sublabel: "Colombia" },
    ]),
    fixtures: group([
      {
        id: 901,
        label: "Atlético Ejemplo v Deportivo Ficticio",
        sublabel: "Liga Ficticia",
        kickoff_at: "2026-11-23T20:00:00Z",
      },
    ]),
    ...over,
  },
  did_you_mean: group(mean.map((text) => ({ text }))),
});

describe("the search v2 (C-10, AP-B07)", () => {
  test("teams, national teams, players, competitions and matches, in the maqueta's order", () => {
    const entries = entriesOfV2(v2(), { profiles: true });
    expect(groupHits(entries).map((g) => g.group)).toEqual([
      "team",
      "national_team",
      "player",
      "competition",
      "fixture",
    ]);
    // a match reads its kick-off the way the list always did
    const fixture = entries.find((e) => e.type === "fixture")!;
    expect(hitKickoff(fixture.sublabel)).toBe("2026-11-23T20:00:00Z");
  });

  test("C-10 1.1: «España» is the national team itself, which leads; «Real Espana» stays below it", () => {
    const answer = v2();
    answer.query = "España";
    answer.normalized = "espana";
    answer.groups.teams = group([
      {
        kind: "team",
        id: 8624,
        label: "Real Espana",
        sublabel: "Honduras",
        alias_type: "official",
      },
    ]);
    answer.groups.national_teams = group([
      {
        kind: "national_team",
        id: 3367,
        label: "Spain",
        sublabel: "Spain",
        matched: "España",
        alias_type: "localized",
      },
      {
        kind: "national_team",
        id: 8391,
        label: "Spain U17",
        sublabel: "Spain",
        matched: "España Sub-17",
        alias_type: "localized",
      },
    ]);
    const entries = entriesOfV2(answer, { profiles: false });
    expect(entries.map((e) => e.label).slice(0, 3)).toEqual(["Spain", "Real Espana", "Spain U17"]);
    expect(leadOf(entries)).toBe("national_team");
    expect(groupHits(entries, leadOf(entries)).map((g) => g.group)[0]).toBe("national_team");
  });

  test("UX-354: countries, national sides and tournaments in the reader's language, in the recent searches too", () => {
    const said = (type: SearchGroup, label: string, sublabel: string) =>
      [hitTitle({ type, label, sublabel }), hitPlace({ type, label, sublabel })].join(" · ");
    expect(said("team", "Real Madrid", "Spain")).toBe("Real Madrid · España");
    expect(said("team", "Real Espana", "Honduras")).toBe("Real Espana · Honduras");
    expect(said("competition", "Premier League", "England")).toBe("Premier League · Inglaterra");
    expect(said("competition", "World Cup", "World")).toBe("Mundial · Internacional");
    // the provider's common noun, by its country (IA-511)
    expect(said("competition", "Super Cup", "Spain")).toBe("Supercopa de España · España");
    expect(said("competition", "Mundial", "World")).toBe("Mundial · Internacional");
    expect(said("national_team", "Norway U19", "Norway")).toBe("Noruega Sub-19 · Noruega");
    expect(said("national_team", "Noruega", "Noruega")).toBe("Noruega · ");
    expect(said("player", "E. Haaland", "Manchester City")).toBe("E. Haaland · Manchester City");
    expect(hitTitle({ type: "fixture", label: "Arsenal v Chelsea" })).toBe("Arsenal – Chelsea");
  });

  test("a competition found by a word inside its names goes first when the reader sees that word in it", () => {
    const names = (query: string, hits: [string, string][]) => {
      const competitions = hits.map(([label, match], i) => ({
        kind: "competition" as const,
        id: i + 1,
        label,
        sublabel: "Colombia",
        match,
      }));
      const answer = { ...v2({ competitions: group(competitions) }), query, normalized: query };
      return entriesOfV2(answer, { profiles: false })
        .filter((e) => e.type === "competition")
        .map(hitTitle);
    };
    const colombia: [string, string][] = [
      ["Liga Femenina", "palabras"],
      ["Primera A", "palabras"],
      ["Copa Colombia", "palabras"],
    ];
    expect(names("betplay", colombia)).toEqual(["Liga BetPlay", "Liga Femenina", "Copa Colombia"]);
    expect(names("dimayor", colombia)).toEqual(["Liga Femenina", "Liga BetPlay", "Copa Colombia"]);
    // «Primera A» is how it is stored: its name begins so, though it is not the one the reader sees
    expect(
      names("primera", [
        ["Primera A", "prefijo"],
        ["Primera B", "prefijo"],
      ]),
    ).toEqual(["Liga BetPlay", "Primera B"]);
  });

  test("what the reader follows goes first in its group, and nothing else moves", () => {
    const at = (type: SearchGroup, ...ids: number[]) => ({
      group: type,
      hits: ids.map((id) => ({ type, id, label: `${type} ${id}`, sublabel: "" })),
    });
    const groups = [at("team", 1, 2, 3), at("competition", 1, 2), at("fixture", 1, 2)];
    const mine = {
      teams: [{ id: 3 }, { id: 9 }],
      leagues: [{ id: 2, name: "Primera A", country: "Colombia" }],
      players: [],
    };
    expect(mineFirst(groups, mine).map((g) => [g.group, g.hits.map((h) => h.id)])).toEqual([
      ["team", [3, 1, 2]],
      ["competition", [2, 1]],
      ["fixture", [1, 2]], // a match's number is no team's
    ]);
    expect(mineFirst(groups, undefined)).toEqual(groups);
  });

  test("a competition or a player they follow comes even if the answer had no room for it", () => {
    const mine = {
      teams: [{ id: 7 }],
      leagues: [
        { id: 3, name: "La Liga", country: "Spain" },
        { id: 49, name: "Primera A", country: "Colombia" },
        { id: 4, name: "Bundesliga", country: "Germany" },
      ],
      players: [{ id: 50, name: "Luis Díaz", team: "Bayern München" }],
    };
    const came = [
      { type: "competition" as const, id: 900, label: "Liga MX", sublabel: "Mexico" },
      { type: "competition" as const, id: 3, label: "La Liga", sublabel: "Spain" },
    ];
    const names = (typed: string, hits = came) =>
      withMine(hits, mine, typed).map((h) => `${hitTitle(h)} · ${hitPlace(h)}`);
    // the Liga BetPlay is stored as «Primera A»; «Bundesliga» does not begin like that; La Liga had come
    expect(names("liga")).toEqual([
      "Liga MX · México",
      "La Liga · España",
      "Liga BetPlay · Colombia",
    ]);
    expect(names("diaz", [])).toEqual(["Luis Díaz · Bayern München"]);
    expect(names("nacional", [])).toEqual([]);
    expect(withMine(came, undefined, "liga")).toEqual(came);
  });

  test("an answer of 1.0 (no matched name) keeps the maqueta's order", () => {
    const entries = entriesOfV2(v2(), { profiles: false });
    expect(leadOf(entries)).toBeUndefined();
    expect(groupHits(entries, leadOf(entries)).map((g) => g.group)[0]).toBe("team");
  });

  test("a player is listed only with the profiles open; coaches, referees and stadiums never are", () => {
    expect(entriesOfV2(v2(), { profiles: false }).some((e) => e.type === "player")).toBe(false);
    // the contract also carries coaches, referees, stadiums and news: none is read, so none is drawn
    const full = v2();
    (full.groups as unknown as Record<string, unknown>)["venues"] = group([
      { kind: "venue", id: 9, label: "Estadio Ejemplo", sublabel: "Villaejemplo" },
    ]);
    (full.groups as unknown as Record<string, unknown>)["coaches"] = group([
      { kind: "coach", id: 8, label: "Entrenador Ejemplo", sublabel: "" },
    ]);
    const labels = entriesOfV2(full, { profiles: true }).map((e) => e.label);
    expect(labels).not.toContain("Estadio Ejemplo");
    expect(labels).not.toContain("Entrenador Ejemplo");
  });

  test("each hit leads to its own page; without the profiles, to the matches as before", () => {
    const [team, nation, player, competition, fixture] = groupHits(
      entriesOfV2(v2(), { profiles: true }),
    ).map((g) => g.hits[0]!);
    expect(hitLink(team!, true)).toEqual({ to: "/teams/$teamId", params: { teamId: "101" } });
    expect(hitLink(nation!, true)).toEqual({ to: "/nations/$teamId", params: { teamId: "5" } });
    expect(hitLink(player!, true)).toEqual({
      to: "/players/$playerId",
      params: { playerId: "301" },
    });
    expect(hitLink(competition!, true, true)).toEqual({
      to: "/competitions/$competitionId",
      params: { competitionId: "3" },
    });
    expect(hitLink(competition!, true, false)).toEqual({
      to: "/matches",
      search: { competition: 3 },
    });
    expect(hitLink(fixture!, true)).toEqual({
      to: "/matches/$fixtureId",
      params: { fixtureId: "901" },
    });
    expect(hitLink(nation!, false)).toEqual({ to: "/matches", search: { q: "España" } });
  });

  test("«arsenal femenino» brings the women's side and its matches, asked for as it is stored (UX-549)", () => {
    // as the API answers both on 27-dic-2026: nothing to the first, and the men's side, the youth one and their matches to the second
    const none = v2({
      teams: group(),
      national_teams: group(),
      players: group(),
      competitions: group(),
      fixtures: group(),
    });
    const team = (id: number, label: string) => ({
      kind: "team" as const,
      id,
      label,
      sublabel: "England",
      matched: label,
    });
    const match = (id: number, label: string, home: number, away: number) => ({
      id,
      label,
      sublabel: "FA WSL",
      kickoff_at: "2027-01-10T12:30:00Z",
      home_team_id: home,
      away_team_id: away,
    });
    const marked = v2({
      teams: group([team(77, "Arsenal W"), team(42, "Arsenal"), team(79, "Arsenal U21")]),
      fixtures: group([
        match(901, "Crystal Palace v Arsenal", 52, 42),
        match(902, "Arsenal W v Brighton W", 77, 80),
      ]),
    });
    const both = withSides(none, marked, "arsenal w");
    expect(both.groups.teams.items.map((t) => t.label)).toEqual(["Arsenal W"]);
    expect(both.groups.fixtures.items.map((f) => f.id)).toEqual([902]);
    // what was typed goes after, and nothing twice
    const again = withSides(
      { ...both, groups: { ...both.groups, ...v2().groups } },
      marked,
      "arsenal w",
    );
    expect(again.groups.teams.items.map((t) => t.id)).toEqual([77, 101]);
    expect(withSides(both, marked, "arsenal w").groups.teams.items).toHaveLength(1);
    // the name it is stored with decides, whatever language its label comes in
    const named = { ...team(77, "Arsenal W"), label: "Arsenal Femenino" };
    expect(withSides(none, v2({ teams: group([named]) }), "arsenal w").groups.teams.items).toEqual([
      named,
    ]);
    // nothing with the mark, or no second answer: what was typed, as it came
    expect(withSides(none, v2(), "arsenal w")).toBe(none);
    expect(withSides(none, undefined, "arsenal w")).toBe(none);
  });

  test("«¿Quisiste decir…?»: up to three close names, only from an answer that has them", () => {
    expect(suggestionsOfV2(v2({}, ["Deportivo Ficticio", "B", "C", "D"]))).toEqual([
      "Deportivo Ficticio",
      "B",
      "C",
    ]);
    expect(suggestionsOfV2(v2())).toEqual([]);
    expect(suggestionsOfV2(undefined)).toEqual([]);
  });

  test("the recents of before still read, and a new kind is kept", () => {
    const store = memory({ [RECENT_KEY]: JSON.stringify([hits[2]]) });
    expect(readRecent(store)).toEqual([hits[2]!]);
    const player = {
      type: "player" as const,
      id: 301,
      label: "J. Atletiquez",
      sublabel: "Atlético",
    };
    expect(pushRecent(readRecent(store), player).map((r) => r.type)).toEqual(["player", "team"]);
  });
});

describe("recent searches, on this device only", () => {
  test("newest first, never twice, at most six", () => {
    let list = pushRecent([], hits[0]!);
    list = pushRecent(list, hits[2]!);
    list = pushRecent(list, hits[0]!);
    expect(list.map((r) => r.id)).toEqual([9, 7]);
    for (let i = 0; i < 10; i++) list = pushRecent(list, { ...hits[2]!, id: 100 + i });
    expect(list).toHaveLength(MAX_RECENT);
  });

  test("written and read back; a damaged or blocked store is an empty list", () => {
    const store = memory();
    writeRecent(store, [hits[2]!]);
    expect(readRecent(store)).toEqual([hits[2]!]);
    writeRecent(store, []);
    expect(store.m.has(RECENT_KEY)).toBe(false);
    expect(readRecent(memory({ [RECENT_KEY]: "{not json" }))).toEqual([]);
    expect(readRecent(memory({ [RECENT_KEY]: JSON.stringify([{ type: "x", id: 1 }]) }))).toEqual(
      [],
    );
    const broken = {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => {
        throw new Error("blocked");
      },
      removeItem: () => undefined,
    };
    expect(readRecent(broken)).toEqual([]);
    expect(() => writeRecent(broken, [hits[0]!])).not.toThrow();
    expect(readRecent(null)).toEqual([]);
  });
});

describe("the door", () => {
  test("«/» outside a field and Ctrl/⌘ K anywhere open it", () => {
    const k = (key: string, mod: Partial<KeyboardEvent> = {}) => ({
      key,
      metaKey: false,
      ctrlKey: false,
      altKey: false,
      ...mod,
    });
    expect(opensSearch(k("/"), false)).toBe(true);
    expect(opensSearch(k("/"), true)).toBe(false);
    expect(opensSearch(k("k", { ctrlKey: true }), true)).toBe(true);
    expect(opensSearch(k("K", { metaKey: true }), false)).toBe(true);
    expect(opensSearch(k("k"), false)).toBe(false);
    expect(opensSearch(k("k", { ctrlKey: true, altKey: true }), false)).toBe(false);
  });

  test("a 44 px button with a name and its keys; the layer is not loaded until it is used", () => {
    const html = renderToStaticMarkup(<SearchButton />);
    expect(html).toContain('data-testid="search-open"');
    expect(html).toContain('aria-label="Buscar"');
    expect(html).toContain('aria-keyshortcuts="/ Control+K Meta+K"');
    expect(html).toContain("h-11 w-11");
    expect(html).not.toContain("reader-search");
  });
});
