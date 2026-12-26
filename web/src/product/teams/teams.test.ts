/// <reference types="bun" />
/** The profiles' model (UX-154 to UX-157): the last results, the table excerpt, the squad by position, the age. */
import { describe, expect, test } from "bun:test";
import type { CompetitionSummary, MatchSummary } from "@/lib/api/v1/types";
import type {
  CompetitionTable,
  PlayerSummary,
  StandingsTable,
  TableRow,
} from "@/lib/api/v1/types_center";
import { nationsInWords } from "@/lib/api/v1/nations";
import { setLocale, t } from "@/lib/i18n";
import {
  ageOf,
  countryName,
  excerpt,
  formOf,
  isNation,
  parseTab,
  squadGroups,
  teamLabel,
} from "./model";
import { groupRows, mixedGroups, phaseTable, splitGroups, zoneMark } from "./phaseTable";
import {
  byCountry,
  byRegion,
  NATION_SHORTCUTS,
  NATIONS_SHOWN,
  countsCountries,
  firstLeagues,
  nationOf,
} from "./TeamsPage";
import { REGIONS } from "@/product/competitions/region";
import { stageLabel } from "@/product/shared/rounds";
import { t as tc } from "@/product/competitions/text";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const m = (id: number, home: number, away: number, score: [number, number] | null) =>
  ({
    id,
    home: { id: home, name: `T${home}` },
    away: { id: away, name: `T${away}` },
    score: score ? { home: score[0], away: score[1] } : null,
  }) as unknown as MatchSummary;

describe("the profiles", () => {
  test("the last results from the team's side; matches without a score are skipped", () => {
    const f = formOf(
      [m(1, 7, 2, [2, 0]), m(2, 3, 7, [1, 1]), m(3, 7, 4, null), m(4, 5, 7, [3, 1])],
      7,
    );
    expect(f.map((x) => [x.match.id, x.result, x.goalsFor, x.goalsAgainst])).toEqual([
      [1, "W", 2, 0],
      [2, "D", 1, 1],
      [4, "L", 1, 3],
    ]);
  });

  test("the table excerpt keeps five rows around the team, inside the table", () => {
    const rows = Array.from(
      { length: 10 },
      (_, i) => ({ rank: i + 1, team_id: 100 + i }) as TableRow,
    );
    expect(excerpt(rows, 100).map((r) => r.rank)).toEqual([1, 2, 3, 4, 5]);
    expect(excerpt(rows, 105).map((r) => r.rank)).toEqual([4, 5, 6, 7, 8]);
    expect(excerpt(rows, 109).map((r) => r.rank)).toEqual([6, 7, 8, 9, 10]);
    expect(excerpt(rows, 999)).toEqual([]);
  });

  test("the squad in the order a line-up reads, most minutes first", () => {
    const p = (id: number, position: string | null, minutes: number) =>
      ({ id, name: `P${id}`, position, minutes }) as PlayerSummary;
    const g = squadGroups([
      p(1, "Attacker", 90),
      p(2, "Goalkeeper", 900),
      p(3, "Attacker", 500),
      p(4, null, 1),
    ]);
    expect(g.map((x) => [x.group, x.players.map((y) => y.id)])).toEqual([
      ["Goalkeeper", [2]],
      ["Attacker", [3, 1]],
      ["Other", [4]],
    ]);
  });

  test("a national side, the age, the tab and the countries", () => {
    expect(isNation({ name: "Colombia", country: "Colombia" })).toBe(true);
    expect(isNation({ name: "Millonarios", country: "Colombia" })).toBe(false);
    expect(ageOf("2000-11-17", Date.parse("2026-11-16T12:00:00Z"))).toBe(25);
    expect(ageOf("2000-11-16", Date.parse("2026-11-16T12:00:00Z"))).toBe(26);
    expect(ageOf(null)).toBeNull();
    expect(parseTab("squad")).toBe("squad");
    expect(parseTab("x")).toBe("summary");
    const c = (id: number, country: string | null, tracked = true) =>
      ({ id, name: `C${id}`, country, is_tracked: tracked, tier: 1 }) as CompetitionSummary;
    expect(
      byCountry([c(1, "Spain"), c(2, "Colombia"), c(3, "Argentina", false)]).map((g) => g.country),
    ).toEqual(["Colombia", "Spain"]);
  });
});

describe("AP-T02: the countries in the reader's language", () => {
  const c = (id: number, country: string | null) =>
    ({ id, name: `C${id}`, country, is_tracked: true, tier: 1 }) as CompetitionSummary;

  test("es: «Belgium» and «Brazil» are «Bélgica» and «Brasil»; a national side is named like its country", () => {
    setLocale("es");
    expect(countryName("Belgium")).toBe("Bélgica");
    expect(countryName("Brazil")).toBe("Brasil");
    expect(countryName("World")).toBe("Internacional");
    expect(countryName(null)).toBeNull();
    expect(countryName("Atlantis")).toBe("Atlantis");
    expect(teamLabel({ name: "Belgium", country: "Belgium" })).toBe("Bélgica");
    expect(teamLabel({ name: "Brazil", country: "Brazil" })).toBe("Brasil");
    expect(teamLabel({ name: "Millonarios", country: "Colombia" })).toBe("Millonarios");
    setLocale("es");
  });

  test("en: the English names stay", () => {
    setLocale("en");
    expect(countryName("Belgium")).toBe("Belgium");
    expect(teamLabel({ name: "Brazil", country: "Brazil" })).toBe("Brazil");
    setLocale("es");
  });

  test("the groups carry their label, Colombia first, the rest by the label in the reader's language", () => {
    setLocale("es");
    const groups = byCountry([c(1, "Spain"), c(2, "Colombia"), c(3, "Belgium"), c(4, "Germany")]);
    expect(groups.map((g) => g.label)).toEqual(["Colombia", "Alemania", "Bélgica", "España"]);
    expect(groups.map((g) => g.country)).toEqual(["Colombia", "Germany", "Belgium", "Spain"]);
  });
});

describe("Equipos como portada (AP-E02)", () => {
  const c = (id: number, country: string, code: string | null) =>
    ({
      id,
      name: `C${id}`,
      country,
      country_code: code,
      is_tracked: true,
      tier: 1,
    }) as CompetitionSummary;

  test("los países se agrupan por región, la del lector primero, y no se inventa una región", () => {
    setLocale("es");
    const groups = byCountry([
      c(1, "Spain", "ES"),
      c(2, "Colombia", "CO"),
      c(3, "Brazil", "BR"),
      c(4, "Japan", "JP"),
      c(5, "Atlantis", null),
      c(6, "World", null),
    ]);
    const regions = byRegion(groups);
    expect(regions.map((r) => r.region)).toEqual([
      "sudamerica",
      "europa",
      "asia",
      "internacional",
      "otras",
    ]);
    expect(regions[0]!.countries.map((g) => g.country)).toEqual(["Colombia", "Brazil"]);
    expect(regions[4]!.countries.map((g) => g.country)).toEqual(["Atlantis"]);
  });

  test("las selecciones de atajo salen con su nombre en español y en inglés", () => {
    setLocale("es");
    expect(NATION_SHORTCUTS.map((n) => countryName(n))).toEqual([
      "Colombia",
      "Brasil",
      "España",
      "Alemania",
      "Países Bajos",
      "Sudáfrica",
      "Argentina",
      "Inglaterra",
    ]);
    setLocale("en");
    expect(countryName("Spain")).toBe("Spain");
    setLocale("es");
  });
});

describe("Equipos · las palabras de las regiones (26-nov-2026)", () => {
  test("cada región y «Mundo» se traducen en es y en en, nunca se muestra la clave", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const r of REGIONS) {
        const key = `competitions.directory.region.${r}`;
        expect(tc(key)).not.toBe(key);
      }
      expect(countryName("World")).toBe(locale === "es" ? "Internacional" : "International");
    }
    setLocale("es");
  });

  test("ningún módulo registra un catálogo con un `import` sin nombres (package.json dice sideEffects:false y el empaquetador lo descarta)", () => {
    const bare = /^import\s+"@\/[^"]*";\s*$/m;
    const bad: string[] = [];
    const walk = (dir: string) => {
      for (const f of readdirSync(dir)) {
        const p = join(dir, f);
        if (statSync(p).isDirectory()) walk(p);
        else if (/\.(ts|tsx)$/.test(f) && !/\.test\./.test(f) && bare.test(readFileSync(p, "utf8")))
          bad.push(p);
      }
    };
    walk(join(import.meta.dir, "..", ".."));
    expect(bad).toEqual([]);
  });
});

describe("Equipos · selecciones con escudo y título de la lista por región (UX-249)", () => {
  const team = (id: number, name: string, country: string | null) =>
    ({ id, name, country, logo_url: `https://x/${id}.png` }) as never;

  test("la selección es el equipo que se llama como su país, no un club que contiene la palabra", () => {
    const answers = [
      team(1, "Colombia U20", "Colombia"),
      team(2, "Deportivo Colombia", "Colombia"),
      team(3, "Colombia", "Colombia"),
    ];
    expect(nationOf(answers, "Colombia")?.id).toBe(3);
    expect(nationOf(answers, "colombia ")?.id).toBe(3);
  });

  test("los nombres llegan en el idioma del lector (UX-354) y cada atajo encuentra a su selección, en los dos idiomas (UX-381)", () => {
    for (const language of ["es", "en"] as const) {
      setLocale(language);
      for (const [i, country] of NATION_SHORTCUTS.entries()) {
        const asGiven = country.replace(" ", "-"); // «South-Africa», as the provider writes the country
        const answers = nationsInWords([
          { id: 1, name: `${country} U20`, country: asGiven, logo_url: null },
          { id: 2, name: `${country} W`, country: asGiven, logo_url: null },
          { id: 3, name: `Deportivo ${country}`, country: asGiven, logo_url: null },
          { id: 10 + i, name: country, country: asGiven, logo_url: null },
        ]) as never[];
        expect(answers.map((x) => isNation(x))).toEqual([false, false, false, true]);
        expect(nationOf(answers, country)?.id).toBe(10 + i);
        expect(teamLabel(answers[3]!)).toBe(countryName(country)!);
      }
    }
    setLocale("es");
  });

  test("sin respuesta o sin selección, ninguna: no se inventa un escudo", () => {
    expect(nationOf([], "Brazil")).toBeNull();
    expect(nationOf([team(2, "Brazil FC", "Brazil")], "Brazil")).toBeNull();
  });

  test("cada atajo es un país conocido y el título de la lista dice que va por región", () => {
    expect(NATION_SHORTCUTS.length).toBe(8);
    setLocale("es");
    expect(t("profiles.teams.competitions")).toBe("Todas las ligas, por región");
  });
});

describe("Equipos · portada según la lámina E01 (UX-280)", () => {
  test("seis selecciones a la vista, en el orden de la lámina; el resto, tras «Ver todas»", () => {
    setLocale("es");
    expect(NATIONS_SHOWN).toBe(6);
    expect(NATION_SHORTCUTS.slice(0, NATIONS_SHOWN).map((n) => countryName(n))).toEqual([
      "Colombia",
      "Brasil",
      "España",
      "Alemania",
      "Países Bajos",
      "Sudáfrica",
    ]);
    expect(t("profiles.teams.nationsAll")).toBe("Ver todas las selecciones");
  });

  test("cada región dice cuántos países y cuántas ligas trae, con singular y plural", () => {
    setLocale("es");
    expect(t("profiles.teams.countriesCount", { count: 1 })).toBe("1 país");
    expect(t("profiles.teams.countriesCount", { count: 10 })).toBe("10 países");
    expect(t("profiles.teams.leaguesCount", { count: 1 })).toBe("1 liga");
    expect(t("profiles.teams.leaguesCount", { count: 24 })).toBe("24 ligas");
    setLocale("en");
    expect(t("profiles.teams.leaguesCount", { count: 24 })).toBe("24 leagues");
    setLocale("es");
  });
});

describe("Equipos · las ligas a la vista (UX-511)", () => {
  const c = (
    id: number,
    provider_league_id: number,
    country: string,
    type = "league",
    is_tracked = true,
  ) =>
    ({
      id,
      provider_league_id,
      name: `C${id}`,
      country,
      type,
      is_tracked,
      tier: 1,
    }) as CompetitionSummary;
  // the owner's first list has the Premier League (39) and the Primera A (239); not the J1 League (98)
  const list = [
    c(1, 98, "Japan"),
    c(2, 39, "England"),
    c(3, 239, "Colombia"),
    c(4, 241, "Colombia", "cup"),
    c(5, 140, "Spain", "league", false),
  ];

  test("las que sigue el lector, en su orden, y después las principales; ninguna dos veces", () => {
    expect(firstLeagues(list, []).map((x) => x.id)).toEqual([3, 2]);
    expect(firstLeagues(list, [1, 2]).map((x) => x.id)).toEqual([1, 2, 3]);
  });

  test("ni copas ni ligas que PrediGol no sigue: los equipos de una copa son los de sus ligas", () => {
    expect(firstLeagues(list, [4, 5]).map((x) => x.id)).toEqual([3, 2]);
    const colombia = byCountry(list).find((g) => g.country === "Colombia");
    expect(colombia?.competitions.map((x) => x.id)).toEqual([3]);
    // un país que solo trae su copa la conserva
    expect(byCountry([list[3]!])[0]?.competitions.map((x) => x.id)).toEqual([4]);
  });
});

describe("Equipos · el conteo de las regiones (UX-282)", () => {
  test("«Torneos internacionales» no tiene países: solo cuenta ligas", () => {
    expect(countsCountries("internacional")).toBe(false);
    expect(countsCountries("sudamerica")).toBe(true);
    expect(countsCountries("europa")).toBe(true);
  });
});

describe("the phase table (fifth audit: Bucaramanga in the cuadrangular)", () => {
  const row = (
    team_id: number,
    rank: number,
    points: number,
    extra: Partial<TableRow> = {},
  ): TableRow =>
    ({
      rank,
      team_id,
      team: `T${team_id}`,
      played: 4,
      wins: 1,
      draws: 2,
      losses: 1,
      goals_for: 5,
      goals_against: 5,
      points,
      form: null,
      group: "Clausura - Quadrangular",
      ...extra,
    }) as TableRow;
  const table = (stage: string | null, rows: TableRow[], is_current = false, kind = "full") =>
    ({
      key: stage ?? "anual",
      label: stage ?? "anual",
      stage,
      stages: [],
      phase: null,
      kind,
      method: "label",
      agreement: "",
      note: "",
      is_current,
      rows,
    }) as unknown as StandingsTable;
  const match = (id: number, home: number, away: number, round: string, kickoff: string) =>
    ({
      id,
      round,
      kickoff_at: kickoff,
      home: { id: home },
      away: { id: away },
    }) as unknown as MatchSummary;
  const apertura = table(
    "Apertura",
    Array.from({ length: 20 }, (_, i) => row(100 + i, i + 1, 40 - i)).map((r, i) =>
      i === 12 ? { ...r, team_id: 5 } : r,
    ),
  );
  const quad = table(
    "Clausura - Quadrangular",
    [
      row(1, 1, 6),
      row(2, 1, 8),
      row(5, 2, 5),
      row(3, 2, 6),
      row(6, 3, 5),
      row(4, 3, 5),
      row(7, 4, 2),
      row(8, 4, 4),
    ],
    true,
  );
  const ct = {
    competition_id: 49,
    season: 2026,
    snapshot_at: "",
    tables: [apertura, quad],
    rows: [...apertura.rows, ...quad.rows],
  } as unknown as CompetitionTable;
  const matches = [
    match(1, 5, 2, "Clausura - Quadrangular - 1", "2026-11-20T00:00:00Z"),
    match(2, 7, 5, "Clausura - Quadrangular - 2", "2026-11-24T00:00:00Z"),
    match(3, 5, 6, "Clausura - Quadrangular - 3", "2026-11-28T00:00:00Z"),
    match(4, 5, 109, "Clausura - 19", "2026-11-10T00:00:00Z"),
  ];

  test("the current stage wins over the first table, and mixed groups are cut to the team's rivals", () => {
    const p = phaseTable(ct, 5, matches);
    expect(p.table?.stage).toBe("Clausura - Quadrangular");
    expect(p.grouped).toBe(true);
    expect(p.rows.map((r) => r.team_id)).toEqual([2, 5, 6, 7]);
  });

  test("without the rivals of that stage it says so rather than show eight teams as one group", () => {
    const p = phaseTable(ct, 5, [matches[3]!]);
    expect(p.unresolved).toBe(true);
    expect(p.rows).toEqual([]);
  });

  test("a single league table keeps the excerpt around the team; an answer without tables falls back to rows", () => {
    const one = { ...ct, tables: [apertura] } as CompetitionTable;
    const p = phaseTable(one, 5, []);
    expect(p.rows.length).toBe(5);
    expect(p.rows.some((r) => r.team_id === 5)).toBe(true);
    const legacy = { ...ct, tables: undefined } as unknown as CompetitionTable;
    expect(phaseTable(legacy, 5, []).table).toBeNull();
  });

  test("IA-348: the competition's page splits a mixed table into its groups from the stage's matches", () => {
    const stage = "Clausura - Quadrangular";
    const all = [
      match(11, 1, 5, `${stage} - 1`, "2026-11-20T00:00:00Z"),
      match(12, 6, 7, `${stage} - 1`, "2026-11-20T00:00:00Z"),
      match(13, 1, 6, `${stage} - 2`, "2026-11-24T00:00:00Z"),
      match(14, 2, 3, `${stage} - 1`, "2026-11-20T00:00:00Z"),
      match(15, 4, 8, `${stage} - 1`, "2026-11-20T00:00:00Z"),
      match(16, 2, 4, `${stage} - 2`, "2026-11-24T00:00:00Z"),
      // a match of another stage joins nothing
      match(17, 1, 2, "Clausura - 19", "2026-11-10T00:00:00Z"),
    ];
    const groups = splitGroups(quad.rows, stage, all);
    expect(groups?.map((g) => g.map((r) => r.team_id))).toEqual([
      [1, 5, 6, 7],
      [2, 3, 4, 8],
    ]);
    expect(groups?.every((g) => g.map((r) => r.rank).join() === "1,2,3,4")).toBe(true);
  });

  test("IA-348: when the matches do not tell the groups apart, the table stays as the provider sent it", () => {
    const stage = "Clausura - Quadrangular";
    // after one round: pairs, not groups - a pair ranked 1 and 3 is no group
    const oneRound = [
      match(21, 1, 6, `${stage} - 1`, "2026-11-20T00:00:00Z"),
      match(22, 5, 7, `${stage} - 1`, "2026-11-20T00:00:00Z"),
      match(23, 2, 4, `${stage} - 1`, "2026-11-20T00:00:00Z"),
      match(24, 3, 8, `${stage} - 1`, "2026-11-20T00:00:00Z"),
    ];
    expect(splitGroups(quad.rows, stage, oneRound)).toBeNull();
    expect(splitGroups(quad.rows, stage, [])).toBeNull();
    // a table without repeated ranks is not split at all
    expect(splitGroups(apertura.rows, "Apertura", [])).toBeNull();
  });

  test("the stage is told in the reader's words", () => {
    expect(stageLabel("Clausura - Quadrangular")).toBe("Clausura · Cuadrangular");
    expect(stageLabel("Regular Season")).toBe("Fase regular");
    // the profiles read the Match Center's words since UX-351: whole phrases, never half of one («Championship Grupo»)
    expect(stageLabel("League Stage")).toBe("Fase liga");
    expect(stageLabel("Apertura - Round of 16")).toBe("Apertura · Octavos de final");
    expect(stageLabel("Championship Round")).toBe("Ronda por el título");
    // the groups of the Copa Colombia: a round by its number, before it said «Round 1 · Grupo A» (IA-508)
    expect(stageLabel("Round 1 - Group A")).toBe("Ronda 1 · Grupo A");
    setLocale("en");
    expect(stageLabel("Clausura - Quadrangular")).toBe("Clausura · Quadrangular");
    setLocale("es");
  });

  test("UX-301: the Match Center cuts a mixed table the same way, from either side's matches", () => {
    expect(mixedGroups(quad.rows)).toBe(true);
    expect(mixedGroups(apertura.rows)).toBe(false);
    expect(groupRows(quad.rows, quad.stage, 5, matches)?.map((r) => r.team_id)).toEqual([
      2, 5, 6, 7,
    ]);
    expect(groupRows(quad.rows, quad.stage, 5, [matches[3]!])).toBeNull();
  });
});

describe("the mark of a table row (UX-325)", () => {
  test("the provider's relegation goes down, its play-offs and groups are a play-off, the rest goes up", () => {
    // descriptions read from production on 15-dic (70 leagues)
    expect(zoneMark("Relegation - National League")).toBe("down");
    expect(zoneMark("Relegation - LaLiga2")).toBe("down");
    expect(zoneMark("Relegation")).toBe("down");
    expect(zoneMark("Relegation Playoffs")).toBe("playoff");
    expect(zoneMark("Relegation Play-offs")).toBe("playoff");
    expect(zoneMark("Ligue 2 (Relegation)")).toBe("playoff");
    expect(zoneMark("Eredivisie (Relegation)")).toBe("playoff");
    expect(zoneMark("Serie B (Play Out)")).toBe("playoff");
    expect(zoneMark("Bundesliga (Relegation Group)")).toBe("playoff");
    expect(zoneMark("Promotion - Bundesliga (Relegation)")).toBe("up");
    expect(zoneMark("Promotion - Champions League (League phase)")).toBe("up");
    expect(zoneMark("Promotion - Ligue 1 (Promotion - Play Offs: Final)")).toBe("up");
    expect(zoneMark("Champions League league stage")).toBe("up");
    expect(zoneMark("Play-offs")).toBe("up");
    expect(zoneMark(null)).toBeNull();
    expect(zoneMark("  ")).toBeNull();
  });
});
