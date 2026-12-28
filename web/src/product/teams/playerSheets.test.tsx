/**
 * Módulo de Jugadores, fase 2 with the sheets of fase 0 (UX-335; láminas J02 a J04 aprobadas por el dueño el 18-dic):
 * the model of `player-matches-v1` (BE-126) and the blocks drawn from it - Partidos with the sheet that opens, Estadísticas
 * in total, per match and per 90 with its families and splits, and the shots of «Temporada».
 */
import { describe, expect, test } from "bun:test";
import type {
  MatchFigures,
  PlayerMatchesOut,
  SheetMatch,
  SheetSplit,
  SplitFigure,
  SplitKey,
} from "@/lib/api/v1/types_playermatches";
import type { PlayerDetail } from "@/lib/api/v1/types_center";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import {
  detailLines,
  divisionRows,
  familiesFor,
  familyCells,
  scoreLine,
  sheetSum,
  splitOf,
  startsIn,
  venueMatches,
} from "./playerSheet";
import { PlayerPage } from "./PlayerPage";
import { SheetMatches, SheetStats } from "./SheetBlocks";

setLocale("es");

const figs = (o: Partial<MatchFigures> = {}): MatchFigures => ({
  goals: 0,
  assists: 0,
  shots_total: 0,
  shots_on_target: 0,
  passes_total: 20,
  passes_key: 0,
  passes_accurate: 15,
  tackles: 0,
  blocks: 0,
  interceptions: 0,
  duels_total: 5,
  duels_won: 2,
  dribbles_attempts: 1,
  dribbles_success: 0,
  dribbled_past: 0,
  fouls_drawn: 0,
  fouls_committed: 0,
  yellow_cards: 0,
  red_cards: 0,
  offsides: null,
  saves: null,
  goals_conceded: null,
  penalties_scored: 0,
  penalties_missed: 0,
  penalties_won: 0,
  penalties_committed: 0,
  penalties_saved: null,
  ...o,
});

const NONE: MatchFigures = Object.fromEntries(
  Object.keys(figs()).map((k) => [k, null]),
) as unknown as MatchFigures;

function match(
  id: number,
  day: string,
  venue: "home" | "away",
  gf: number,
  ga: number,
  started: boolean,
  minutes: number,
  rating: number | null,
  f: MatchFigures,
  detailed = true,
): SheetMatch {
  return {
    fixture_id: id,
    kickoff_at: `2026-${day}T15:00:00Z`,
    team: { id: 50, name: "Manchester City", provider_team_id: 50 },
    opponent: { id: 100 + id, name: `Rival ${id}`, provider_team_id: 100 + id },
    venue,
    goals_for: gf,
    goals_against: ga,
    result: gf > ga ? "W" : gf === ga ? "D" : "L",
    started,
    minutes,
    captain: false,
    rating,
    detailed,
    figures: f,
  };
}

const THREE: SheetMatch[] = [
  match(
    3,
    "12-14",
    "away",
    2,
    0,
    true,
    90,
    6.9,
    figs({
      goals: 1,
      shots_total: 3,
      shots_on_target: 1,
      passes_total: 21,
      passes_accurate: 16,
      dribbles_attempts: 3,
      dribbles_success: 2,
      duels_total: 15,
      duels_won: 7,
    }),
  ),
  match(2, "12-07", "home", 1, 1, false, 24, 6.4, figs({ assists: 1, shots_total: 1 })),
  match(1, "11-30", "home", 0, 1, true, 136 - 90, null, NONE, false),
];

function fig(key: string, total: number | null, per90: number | null, short = false): SplitFigure {
  return {
    key,
    total,
    matches_with_data: 19,
    minutes_with_data: 1512,
    per_match: total === null ? null : Math.round((total / 19) * 1000) / 1000,
    per90,
    short_sample: short,
  };
}

const SEASON_FIGURES: SplitFigure[] = [
  fig("goals", 9, 0.54),
  fig("shots_total", 52, 3.1),
  fig("shots_on_target", 24, 1.43),
  fig("assists", 4, 0.24),
  fig("passes_key", 17, 1.01),
  fig("passes_total", 412, 24.5),
  fig("dribbles_success", 14, 0.83),
  fig("duels_won", 82, 4.9),
  fig("fouls_drawn", 29, 1.73),
  fig("tackles", 9, 0.54),
  fig("interceptions", 4, 0.24),
  fig("blocks", 3, 0.18),
  fig("fouls_committed", 21, 1.25),
  fig("offsides", null, null),
  fig("yellow_cards", 3, 0.18),
  fig("red_cards", 0, 0),
  fig("penalties_scored", 2, 0.12),
  fig("penalties_missed", 0, 0),
  fig("penalties_won", 1, 0.06),
  fig("saves", null, null),
  fig("goals_conceded", null, null),
  fig("penalties_saved", null, null),
];

function split(key: SplitKey, matches: number, minutes: number, short: boolean): SheetSplit {
  if (key === "season")
    return {
      key,
      matches,
      minutes,
      figures: SEASON_FIGURES,
      ratios: [
        {
          key: "shots_on_target_pct",
          value: 46.2,
          numerator: 24,
          denominator: 52,
          matches_with_data: 19,
        },
        {
          key: "conversion_pct",
          value: 17.3,
          numerator: 9,
          denominator: 52,
          matches_with_data: 19,
        },
        {
          key: "pass_accuracy_pct",
          value: 74,
          numerator: 305,
          denominator: 412,
          matches_with_data: 19,
        },
        {
          key: "duels_won_pct",
          value: 41.8,
          numerator: 82,
          denominator: 196,
          matches_with_data: 19,
        },
        {
          key: "dribbles_success_pct",
          value: 45.2,
          numerator: 14,
          denominator: 31,
          matches_with_data: 19,
        },
        { key: "save_pct", value: null, numerator: 0, denominator: 0, matches_with_data: 0 },
      ],
    };
  return {
    key,
    matches,
    minutes,
    figures: [
      fig("shots_total", 30, 3.33, short),
      fig("shots_on_target", 15, 1.66, short),
      fig("goals", 6, 0.67, short),
    ],
    ratios: [],
  };
}

function sheet(matches: SheetMatch[], over: Partial<PlayerMatchesOut> = {}): PlayerMatchesOut {
  return {
    version: "player-matches-v1",
    player_id: 4168,
    player_name: "E. Haaland",
    competition: { id: 39, name: "Premier League", country: "England" },
    season: 2026,
    choices: [
      {
        competition: { id: 39, name: "Premier League", country: "England" },
        season: 2026,
        matches: 19,
        minutes: 1512,
      },
      {
        competition: { id: 2, name: "UEFA Champions League", country: "World" },
        season: 2026,
        matches: 6,
        minutes: 520,
      },
    ],
    matches,
    splits: [
      split("season", 19, 1512, false),
      split("last5", 5, 363, true),
      split("last10", 10, 790, false),
      split("home", 10, 812, false),
      split("away", 9, 700, false),
      split("starter", 16, 1427, false),
      split("bench", 3, 85, true),
    ],
    min_minutes: 450,
    rule: "Una cifra vacía en un partido con estadísticas por jugador cuenta como 0.",
    rating_label: "Valoración, de 1 a 10.",
    source: "",
    ...over,
  };
}

/**
 * The answers in the cache: one competition season (the API's default) and `scope=all` (BE-133). Without `all`, the second
 * answers like an API before BE-133, which ignores `scope` and gives the same competition season.
 */
const seed =
  (out: PlayerMatchesOut | null, all?: PlayerMatchesOut) =>
  (c: import("@tanstack/react-query").QueryClient) => {
    c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
    if (out) {
      c.setQueryData(["v1", "player-matches", "4168", null, null], { status: "ok", data: out });
      c.setQueryData(["v1", "player-matches-all", "4168", 20], { status: "ok", data: all ?? out });
    }
  };

/** BE-133's answer: his latest matches of every competition, each naming its own. */
function everyCompetition(): PlayerMatchesOut {
  const cl = { id: 2, name: "UEFA Champions League", country: "World" };
  const pl = { id: 39, name: "Premier League", country: "England" };
  return sheet(
    THREE.map((m, i) => ({ ...m, competition: i === 1 ? cl : pl, season: 2026 })),
    {
      scope: "all",
      competition: null,
      season: null,
      splits: [split("last5", 3, 160, true), split("last10", 3, 160, true)],
    },
  );
}

describe("UX-335 · the sheets' model", () => {
  test("venue, sums that never turn an unmeasured figure into 0, the score as the fixture reads, starts by window", () => {
    expect(venueMatches(THREE, "home").map((m) => m.fixture_id)).toEqual([2, 1]);
    expect(sheetSum(THREE)).toEqual({
      matches: 3,
      minutes: 160,
      goals: 1,
      assists: 1,
      shots: 4,
      onTarget: 1,
      saves: null,
      conceded: null,
      cleanSheets: 0,
    });
    expect(sheetSum([THREE[2]!]).shots).toBeNull();
    expect(scoreLine(THREE[0]!)).toEqual({
      home: "Rival 3",
      away: "Manchester City",
      score: "0 – 2",
    });
    expect(startsIn(sheet(THREE), "last5")).toBe(2);
  });

  test("a family keeps only what the split measures; cards and penalties stay in total; a goalkeeper sees his own", () => {
    const s = splitOf(sheet(THREE), "season")!;
    const [attack, , , , discipline, penalties] = familiesFor("Attacker");
    const a = familyCells(s, attack!, "p90");
    expect(a.map((c) => c.cell.key)).toEqual([
      "goals",
      "shots_total",
      "shots_on_target",
      "shots_on_target_pct",
      "conversion_pct",
    ]);
    expect(a[0]).toMatchObject({ value: 0.54, total: 9, short: false });
    expect(a[3]).toMatchObject({ value: 46.2, of: { numerator: 24, denominator: 52 } });
    const d = familyCells(s, discipline!, "p90");
    expect(d.map((c) => c.cell.key)).toEqual(["fouls_committed", "yellow_cards", "red_cards"]);
    expect(d[1]).toMatchObject({ value: 3, total: null });
    expect(familyCells(s, penalties!, "match")[0]).toMatchObject({
      value: 2,
      of: { numerator: 2, denominator: 2 },
    });
    expect(familiesFor("Goalkeeper").map((f) => f.key)).toEqual([
      "goalkeeping",
      "creation",
      "discipline",
    ]);
    expect(divisionRows(sheet(THREE)).map((r) => r.key)).toEqual([
      "home",
      "away",
      "starter",
      "bench",
      "last5",
      "last10",
    ]);
  });

  test("the sheet that opens: passes with their accuracy, dribbles and duels as «a of b», only what was measured", () => {
    const lines = detailLines(THREE[0]!);
    expect(lines.find((l) => l.key === "passes_total")).toEqual({
      key: "passes_total",
      value: 21,
      accuracy: 76,
    });
    expect(lines.find((l) => l.key === "dribbles_success")).toEqual({
      key: "dribbles_success",
      value: 2,
      of: 3,
    });
    expect(lines.some((l) => l.key === "offsides")).toBe(false);
    expect(detailLines(THREE[2]!)).toEqual([]);
  });

  test("a player's goalkeeping figures read 0 since BE-125 (seen in Haaland on 19-dic): left out, a goalkeeper keeps them", () => {
    const m = {
      ...THREE[0]!,
      figures: { ...THREE[0]!.figures, saves: 0, goals_conceded: 0, penalties_saved: 0 },
    };
    const keys = (position: Parameters<typeof detailLines>[1]) =>
      detailLines(m, position).map((l) => l.key);
    for (const k of ["saves", "goals_conceded", "penalties_saved"] as const) {
      expect(keys("Attacker")).not.toContain(k);
      expect(keys(null)).not.toContain(k);
      expect(keys("Goalkeeper")).toContain(k);
    }
    // a player who did keep goal: his saves show
    const keeping = { ...m, figures: { ...m.figures, saves: 2 } };
    expect(detailLines(keeping, "Defender").map((l) => l.key)).toContain("saves");
  });
});

describe("UX-335 · lámina J03, Partidos", () => {
  test("the list and the table: result, the score as played, minutes, goals and shots, the rating; nothing open", async () => {
    const html = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={<p>LISTA ANTERIOR</p>} />,
      seed(sheet(THREE)),
    );
    expect(html).not.toContain("LISTA ANTERIOR");
    expect(html).toContain('data-testid="sheet-pick"');
    expect(html).toContain("UEFA Champions League · 2026");
    expect(html).toContain('data-testid="sheet-venue"');
    expect(html).toContain("3 partidos · 160 minutos · 1 gol · 1 asistencia · 4 tiros, 1 al arco");
    expect(html).toContain("Rival 3 0 – 2 Manchester City");
    expect(html).toContain("90′ · 1 gol · 3 tiros, 1 al arco");
    expect(html).toContain("24′ desde la banca · 1 asistencia · 1 tiro, 0 al arco");
    expect(html).toContain("Victoria");
    expect(html).toContain("Derrota");
    expect(html).toContain('aria-expanded="false"');
    expect(html).not.toContain('data-testid="sheet-detail"');
    for (const head of ["Tiros", "Al arco", "Pases clave", "Regates", "Faltas rec.", "Tarj."])
      expect(html).toContain(head);
    expect(html).not.toContain("Atajadas");
    expect(html).not.toContain('data-testid="sheet-more"');
  });

  test("the selector: a name that two competitions share carries its country, two seasons of one do not", async () => {
    const pl = { id: 39, name: "Premier League", country: "England" };
    const seasons = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} />,
      seed(
        sheet(THREE, {
          choices: [
            { competition: pl, season: 2026, matches: 19, minutes: 1512 },
            { competition: pl, season: 2025, matches: 31, minutes: 2600 },
          ],
        }),
      ),
    );
    expect(seasons).toContain("Premier League · 2025");
    expect(seasons).not.toContain("(Inglaterra)");
    const two = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} />,
      seed(
        sheet(THREE, {
          choices: [
            { competition: pl, season: 2026, matches: 19, minutes: 1512 },
            {
              competition: { id: 999, name: "Premier League", country: "Canada" },
              season: 2026,
              matches: 3,
              minutes: 200,
            },
          ],
        }),
      ),
    );
    expect(two).toContain("Premier League (Inglaterra) · 2026");
    expect(two).toContain("Premier League (Canadá) · 2026");
  });

  test("an open match: every measured figure, how he played and the link; a match without player figures says so", async () => {
    const html = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} initialOpen={[3, 1]} />,
      seed(sheet(THREE)),
    );
    expect(html).toContain('data-testid="sheet-detail"');
    expect(html).toContain("21 · 76");
    expect(html).toContain("2 de 3");
    expect(html).toContain("7 de 15");
    expect(html).toContain("Duelos ganados");
    expect(html).not.toContain("Fueras de lugar");
    expect(html).toContain('href="/matches/3"');
    expect(html).toContain("Ver el partido");
    expect(html).toContain("Titular · Cifras al terminar el partido.");
    expect(html).toContain(">Minutos<");
    expect(html).toContain("Cobertura limitada: de este partido solo hay minutos.");
  });

  test("by venue, ten at first with a button for the rest, a goalkeeper's columns, the old list without sheets", async () => {
    const home = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} initialVenue="home" />,
      seed(sheet(THREE)),
    );
    expect(home).toContain("2 partidos · 70 minutos");
    expect(home).not.toContain("Rival 3 0 – 2");
    const twelve = Array.from({ length: 12 }, (_, i) =>
      match(
        20 + i,
        `10-${String(10 + i).padStart(2, "0")}`,
        "home",
        1,
        0,
        true,
        90,
        7,
        figs({ saves: 3, goals_conceded: 0 }),
      ),
    );
    const many = await renderPage(
      <SheetMatches playerId="4168" position="Goalkeeper" fallback={null} />,
      seed(sheet(twelve)),
    );
    expect(many).toContain("Ver 2 partidos más");
    expect(many).toContain("Atajadas");
    expect(many).toContain("Recibidos");
    expect(many).not.toContain("Pases clave");
    expect((many.match(/data-testid="sheet-list"/g) ?? []).length).toBe(1);
    const none = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={<p>LISTA ANTERIOR</p>} />,
      seed(sheet([])),
    );
    expect(none).toContain("LISTA ANTERIOR");
  });
});

describe("UX-335 · lámina J04, Estadísticas", () => {
  test("the season in total first: whole goals, the terms of each percentage and nothing said twice (UX-511)", async () => {
    const html = await renderPage(
      <SheetStats playerId="4168" position="Attacker" />,
      seed(sheet(THREE)),
    );
    expect(html).toContain("19 partidos · 1512 minutos · 2 de titular");
    expect(html).toMatch(/aria-checked="true"[^>]*>Total</);
    expect(html).toMatch(/>Goles<\/dt><dd[^>]*><span[^>]*>9<\/span><\/dd>/);
    expect(html).toContain("24 de 52");
    expect(html).not.toContain("en total");
    expect(html).not.toContain("Por 90 minutos; debajo");
  });

  test("a player who has nothing to do with penalties is not told four zeros of them (UX-511)", async () => {
    const without = sheet(THREE);
    without.splits = without.splits.map((s) => ({
      ...s,
      figures: s.figures.map((f) =>
        f.key.startsWith("penalties") ? { ...f, total: 0, per_match: 0, per90: 0 } : f,
      ),
    }));
    const html = await renderPage(
      <SheetStats playerId="4168" position="Attacker" />,
      seed(without),
    );
    expect(html).toContain("Disciplina");
    expect(html).not.toContain("Penaltis");
  });

  test("per 90: the families of a forward, the total under each rate, percentages with their terms", async () => {
    const html = await renderPage(
      <SheetStats playerId="4168" position="Attacker" initialMode="p90" />,
      seed(sheet(THREE)),
    );
    expect(html).toContain('data-testid="sheet-mode"');
    expect(html).toContain('data-testid="sheet-window"');
    expect(html).toContain("19 partidos · 1512 minutos · 2 de titular");
    for (const family of [
      "Ataque",
      "Creación",
      "Regate y duelos",
      "Defensa",
      "Disciplina",
      "Penaltis",
    ])
      expect(html).toContain(family);
    expect(html).not.toContain("Portería");
    expect(html).toContain("0,54");
    expect(html).toContain("9 en total");
    expect(html).toContain("46\u00a0%");
    expect(html).toContain("24 de 52");
    expect(html).toContain("0,17");
    expect(html).toContain("9 de 52");
    expect(html).toContain("14 de 31");
    expect(html).toContain("3 en total");
    expect(html).not.toContain("Fueras de lugar");
    expect(html).toContain(
      "Por 90 minutos; debajo, el total. Tarjetas y penaltis, siempre en total.",
    );
    expect(html).not.toContain("proveedor");
  });

  test("the splits: their order, minutes and per 90, the short samples in grey", async () => {
    const html = await renderPage(
      <SheetStats playerId="4168" position="Attacker" />,
      seed(sheet(THREE)),
    );
    const at = (s: string) => html.indexOf(s, html.indexOf('data-testid="sheet-divisions"'));
    expect(at("Local")).toBeLessThan(at("Visitante"));
    expect(at("Visitante")).toBeLessThan(at("Titular"));
    expect(at("Titular")).toBeLessThan(at("Desde la banca"));
    expect(at("Desde la banca")).toBeLessThan(at("Últimos 10"));
    expect(html).toContain("3 partidos · pocos minutos");
    expect(html).toContain('data-short="1"');
    expect(html).toContain("3,33");
    expect(html).toContain("En gris, con menos de 450 minutos");
  });

  test("in total, for the last 5; a goalkeeper; a league without player figures", async () => {
    const total = await renderPage(
      <SheetStats playerId="4168" position="Attacker" initialMode="total" initialWindow="last5" />,
      seed(sheet(THREE)),
    );
    expect(total).toContain("5 partidos · 363 minutos · 2 de titular");
    const keeper = await renderPage(
      <SheetStats playerId="4168" position="Goalkeeper" />,
      seed(sheet(THREE)),
    );
    expect(keeper).not.toContain("Ataque");
    expect(keeper).toContain("Creación");
    const empty = sheet(THREE);
    empty.splits = empty.splits.map((s) => ({
      ...s,
      figures: s.figures.map((f) => ({ ...f, total: null, per_match: null, per90: null })),
      ratios: s.ratios.map((r) => ({ ...r, value: null })),
    }));
    const none = await renderPage(<SheetStats playerId="4168" position="Attacker" />, seed(empty));
    expect(none).toContain("Cobertura limitada: en esta competición solo hay minutos.");
  });

  test("English", async () => {
    setLocale("en");
    try {
      const html = await renderPage(
        <SheetMatches playerId="4168" position="Attacker" fallback={null} />,
        seed(sheet(THREE)),
      );
      expect(html).toContain("90′ · 1 goal · 3 shots, 1 on target");
      const stats = await renderPage(
        <SheetStats playerId="4168" position="Attacker" />,
        seed(sheet(THREE)),
      );
      expect(stats).toContain("Per 90");
      expect(stats).toContain("Dribbles and duels");
    } finally {
      setLocale("es");
    }
  });
});

describe("UX-335 · lámina J02, «Temporada» with his shots", () => {
  const detail = {
    player: {
      id: 4168,
      name: "E. Haaland",
      position: "F",
      nationality: "Norway",
      birth_date: "2000-07-21",
      team: "Manchester City",
      team_id: 50,
      team_logo: null,
      national_team: null,
    },
    height_cm: 195,
    seasons: {
      status: "ok",
      data: [
        {
          competition: "Premier League",
          season: 2026,
          team: "Manchester City",
          apps: 15,
          starts: 15,
          minutes: 1340,
          goals: 13,
          assists: 0,
          yellow_cards: 1,
          red_cards: 0,
          avg_rating: "7.5",
        },
      ],
      reason: null,
    },
    matches: { status: "ok", data: [], reason: null },
    club_history: { status: "ok", data: [], reason: null },
    transfers: { status: "ok", data: [], reason: null },
    trophies: { status: "ok", data: [], reason: null },
    national_caps: { status: "ok", data: [], reason: null },
  } as unknown as PlayerDetail;

  test("eight figures when that season has its sheets, six when it has none", async () => {
    const withSheet = await renderPage(<PlayerPage playerId="4168" />, (c) => {
      seed(sheet(THREE))(c);
      c.setQueryData(["v1", "player", "4168"], { status: "ok", data: detail });
    });
    expect(withSheet).toContain('data-testid="player-season-figures"');
    expect(withSheet).toContain("tiros");
    expect(withSheet).toContain("al arco");
    expect(withSheet).toContain(">52<");
    expect(withSheet).toContain("grid-cols-4");
    const without = await renderPage(<PlayerPage playerId="4168" />, (c) => {
      seed(
        sheet(THREE, {
          competition: { id: 2, name: "UEFA Champions League", country: "World" },
          choices: [],
        }),
      )(c);
      c.setQueryData(["v1", "player", "4168"], { status: "ok", data: detail });
    });
    expect(without).toContain('data-testid="player-season-figures"');
    expect(without).not.toContain(">tiros<");
  });

  test("while his sheets arrive, their figures keep their place, and a goalkeeper is not told his goals (UX-383)", async () => {
    const waiting = (position: string, rating: string | null) =>
      renderPage(<PlayerPage playerId="4168" />, (c) => {
        seed(null)(c);
        const row = { ...detail.seasons.data![0]!, goals: 0, avg_rating: rating };
        const his = {
          ...detail,
          player: { ...detail.player, position },
          seasons: { ...detail.seasons, data: [row] },
          matches: {
            status: "ok",
            reason: null,
            data: [
              {
                fixture_id: 3,
                kickoff_at: "2026-12-14T15:00:00Z",
                competition: "Premier League",
                team: "Manchester City",
                opponent: "Rival 3",
                minutes: 90,
                rating,
                goals: 0,
                assists: 0,
                substitute: false,
              },
            ],
          },
        };
        c.setQueryData(["v1", "player", "4168"], { status: "ok", data: his });
      });
    const labels = (html: string) =>
      [...html.matchAll(/<dt[^>]*>([^<]+)<\/dt>/g)].map((m) => m[1]).slice(-8);
    const forward = await waiting("F", "7.5");
    expect(labels(forward)).toEqual([
      "partidos",
      "de titular",
      "minutos",
      "valoración",
      "goles",
      "asistencias",
      "tiros",
      "al arco",
    ]);
    expect(forward).toContain('data-testid="player-form-coming"');
    expect(forward).not.toContain('data-testid="player-form-chart"');
    const keeper = await waiting("G", "6.9");
    expect(labels(keeper).slice(4)).toEqual([
      "atajadas",
      "goles recibidos",
      "% de atajadas",
      "arcos en cero",
    ]);
    expect(keeper).not.toContain(">goles<");
    expect(labels(await waiting("F", null)).slice(-2)).toEqual(["goles", "asistencias"]);
  });
});

describe("UX-335 · BE-133, every competition", () => {
  test("Partidos opens on «Todas las competiciones»: each match names its competition", async () => {
    const html = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} />,
      seed(sheet(THREE), everyCompetition()),
    );
    expect(html).toContain("Todas las competiciones · últimos 20");
    expect(html).toMatch(/<option value="all" selected="">/);
    expect(html).toContain("UEFA Champions League · Local");
    expect(html).toContain("Premier League · Visitante");
    expect(html).toContain("3 partidos · 160 minutos");
  });

  test("an API before BE-133 answers one competition season: the list shows it as such", async () => {
    const html = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} />,
      seed(sheet(THREE)),
    );
    expect(html).not.toMatch(/<option value="all" selected="">/);
    expect(html).toMatch(/<option value="39:2026" selected="">/);
    expect(html).not.toContain("Premier League · Visitante");
  });

  test("the form of the Resumen with his shots across competitions; without BE-133, the form it had", async () => {
    const detail = {
      player: {
        id: 4168,
        name: "E. Haaland",
        position: "F",
        nationality: "Norway",
        birth_date: "2000-07-21",
        team: "Manchester City",
        team_id: 50,
        team_logo: null,
        national_team: null,
      },
      height_cm: 195,
      seasons: { status: "ok", data: [], reason: null },
      matches: {
        status: "ok",
        reason: null,
        data: [
          {
            fixture_id: 3,
            kickoff_at: "2026-12-14T15:00:00Z",
            competition: "Premier League",
            team: "Manchester City",
            opponent: "Rival 3",
            minutes: 90,
            rating: "6.9",
            goals: 1,
            assists: 0,
            substitute: false,
          },
        ],
      },
      club_history: { status: "ok", data: [], reason: null },
      transfers: { status: "ok", data: [], reason: null },
      trophies: { status: "ok", data: [], reason: null },
      national_caps: { status: "ok", data: [], reason: null },
    } as unknown as PlayerDetail;
    const withShots = await renderPage(<PlayerPage playerId="4168" />, (c) => {
      seed(sheet(THREE), everyCompetition())(c);
      c.setQueryData(["v1", "player", "4168"], { status: "ok", data: detail });
    });
    expect(withShots).toContain('data-testid="player-form-shots"');
    expect(withShots).not.toContain('data-testid="player-form-chart"');
    expect(withShots).toContain(
      "Todas las competiciones · 160 minutos · titular en 2 de 3 · 1 gol · 4 tiros, 1 al arco",
    );
    expect(withShots).toContain("Al arco");
    const before = await renderPage(<PlayerPage playerId="4168" />, (c) => {
      seed(sheet(THREE))(c);
      c.setQueryData(["v1", "player", "4168"], { status: "ok", data: detail });
    });
    expect(before).toContain('data-testid="player-form-chart"');
    expect(before).not.toContain('data-testid="player-form-shots"');
  });
});

describe("UX-379 · a league whose matches come without the provider's sheets of players", () => {
  // his minutes, his goals, his assists and his cards, from the line-ups and the events; nothing else
  const told = (o: Partial<MatchFigures>): MatchFigures => ({
    ...NONE,
    goals: 0,
    assists: 0,
    yellow_cards: 0,
    red_cards: 0,
    ...o,
  });
  const matches: SheetMatch[] = [
    match(5, "12-17", "home", 2, 1, true, 70, null, told({ goals: 2 }), false),
    match(4, "12-10", "away", 0, 1, false, 29, null, told({ yellow_cards: 1 }), false),
  ];
  const known: Record<string, number> = { goals: 30, assists: 4, yellow_cards: 5, red_cards: 0 };
  const season: SheetSplit = {
    key: "season",
    matches: 38,
    minutes: 3105,
    figures: SEASON_FIGURES.map((f) => ({
      ...fig(f.key, known[f.key] ?? null, null),
      matches_with_data: f.key in known ? 38 : 0,
    })),
    ratios: [],
  };
  const second = { id: 50, name: "Primera B", country: "Colombia" };
  const out = sheet(matches, {
    competition: second,
    choices: [{ competition: second, season: 2026, matches: 38, minutes: 3105 }],
    splits: [season],
  });
  const all: PlayerMatchesOut = {
    ...out,
    scope: "all",
    competition: null,
    season: null,
    matches: matches.map((m) => ({ ...m, competition: second, season: 2026 })),
  };
  const detail = (position: string): PlayerDetail =>
    ({
      player: {
        id: 4168,
        name: "F. Montero",
        position,
        nationality: "Colombia",
        birth_date: "1987-07-26",
        team: "Real Cartagena",
        team_id: 60,
        team_logo: null,
        national_team: null,
      },
      height_cm: 176,
      seasons: {
        status: "ok",
        reason: null,
        data: [
          {
            competition: "Primera B",
            season: 2026,
            team: "Real Cartagena",
            apps: 38,
            starts: 36,
            minutes: 3105,
            goals: 30,
            assists: 4,
            yellow_cards: 5,
            red_cards: 0,
            avg_rating: null,
          },
        ],
      },
      matches: {
        status: "ok",
        reason: null,
        data: matches.map((m) => ({
          fixture_id: m.fixture_id,
          kickoff_at: m.kickoff_at,
          competition: "Primera B",
          team: "Real Cartagena",
          opponent: m.opponent.name,
          minutes: m.minutes,
          rating: null,
          goals: m.figures.goals,
          assists: m.figures.assists,
          substitute: !m.started,
        })),
      },
      club_history: { status: "ok", data: [], reason: null },
      transfers: { status: "ok", data: [], reason: null },
      trophies: { status: "ok", data: [], reason: null },
      national_caps: { status: "ok", data: [], reason: null },
    }) as unknown as PlayerDetail;
  const page = (position: string, one = out, every = all) =>
    renderPage(<PlayerPage playerId="4168" />, (c) => {
      seed(one, every)(c);
      c.setQueryData(["v1", "player", "4168"], { status: "ok", data: detail(position) });
    });

  test("«Temporada» has six figures and no shots, and the form is his minutes and his goals", async () => {
    const html = await page("F");
    expect(html).toContain(">30<");
    expect(html).toContain(">3105<");
    expect(html).toContain("grid-cols-3 sm:grid-cols-6");
    expect(html).not.toContain(">tiros<");
    expect(html).toContain('data-testid="player-form-chart"');
    expect(html).not.toContain('data-testid="player-form-shots"');
    expect(html).toContain("Todas las competiciones · 99 minutos · titular en 1 de 2 · 2 goles<");
  });

  test("a goalkeeper: the goals of the score, and nothing where not even that is known", async () => {
    const conceded = {
      ...season,
      figures: season.figures.map((f) =>
        f.key === "goals_conceded"
          ? { ...fig("goals_conceded", 21, 0.6), matches_with_data: 37 }
          : f,
      ),
    };
    const clean = match(
      6,
      "12-17",
      "home",
      1,
      0,
      true,
      90,
      null,
      told({ goals_conceded: 0 }),
      false,
    );
    const kept = await page(
      "G",
      { ...out, matches: [clean], splits: [conceded] },
      { ...all, matches: [clean] },
    );
    expect(kept).toContain(">21<");
    expect(kept).toContain("arcos en cero");
    expect(kept).not.toContain("% de atajadas");
    expect(kept).toContain('data-testid="player-form-keeper"');
    expect(kept).not.toContain(">Atajadas<");
    const unknown = await page("G");
    expect(unknown).not.toContain("arcos en cero");
    expect(unknown).toContain('data-testid="player-form-chart"');
  });

  test("Partidos: a match opens with what is known, and the table has only the columns something fills", async () => {
    const html = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} initialOpen={[5]} />,
      seed(out, all),
    );
    expect(html).toContain("70′ · 2 goles<");
    expect(html).toContain("29′ desde la banca<");
    expect(html).toContain(">Amarillas<");
    expect(html).not.toContain("solo los minutos");
    const table = html.slice(html.indexOf("<table"), html.indexOf("</table>"));
    expect(table).toContain("Goles");
    expect(table).not.toContain("Tiros");
    expect(table).not.toContain("Regates");
    expect(table).not.toContain("Valoración");
    const stats = await renderPage(
      <SheetStats playerId="4168" position="Attacker" />,
      seed(
        { ...out, splits: [season, { ...season, key: "home", matches: 19, minutes: 1558 }] },
        all,
      ),
    );
    const divisions = stats.slice(stats.indexOf('data-testid="sheet-divisions"'));
    expect(divisions).toContain(">Goles<");
    expect(divisions).not.toContain(">Tiros<");
  });

  // UX-558: one match of sixteen with a sheet, and an empty one: his season read «0 tiros» beside his 10 goals, and 0 passes in 1230 minutes
  test("a sheet now and then is not his season: no total of what one match of many says", async () => {
    const measured = (f: SplitFigure, n: number, minutes: number): SplitFigure => ({
      ...f,
      matches_with_data: n,
      minutes_with_data: minutes,
      short_sample: minutes < 450,
    });
    const at = (n: number, minutes: number): SheetSplit => ({
      ...season,
      matches: 16,
      minutes: 1230,
      figures: [
        measured(fig("goals", 10, 0.73), 16, 1230),
        measured(fig("shots_total", 12, 1.8), n, minutes),
        measured(fig("passes_total", 200, 30), n, minutes),
      ],
      ratios: [
        {
          key: "pass_accuracy_pct",
          value: 80,
          numerator: 160,
          denominator: 200,
          matches_with_data: n,
        },
      ],
    });
    const attack = familiesFor("Attacker")[0]!;
    const creation = familiesFor("Attacker")[1]!;
    const said = (s: SheetSplit, mode: "total" | "p90") =>
      [...familyCells(s, attack, mode), ...familyCells(s, creation, mode)].map((v) => v.cell.key);
    expect(said(at(1, 54), "total")).toEqual(["goals"]);
    expect(said(at(1, 54), "p90")).toEqual(["goals"]);
    // half of his matches: no total of the season, but a mean over 700 minutes is one
    expect(said(at(8, 700), "total")).toEqual(["goals", "pass_accuracy_pct"]);
    const means = familyCells(at(8, 700), attack, "p90");
    expect(means.map((v) => [v.cell.key, v.total])).toEqual([
      ["goals", 10],
      ["shots_total", null],
    ]);
    // the season of a league that gives them, but for one match
    expect(said(at(15, 1150), "total")).toEqual([
      "goals",
      "shots_total",
      "passes_total",
      "pass_accuracy_pct",
    ]);

    // and the same in his list and his form: one sheet of four matches is not «0 tiros» of the four
    const rows = [3, 4, 5, 6].map((id) =>
      match(id, `12-0${id}`, "home", 1, 0, true, 90, null, told({ goals: 1 }), false),
    );
    const one = [
      match(7, "12-17", "home", 1, 0, true, 54, null, figs({ shots_total: 0, shots_on_target: 0 })),
      ...rows,
    ];
    expect(sheetSum(one)).toMatchObject({ matches: 5, goals: 4, shots: null, onTarget: null });
    const html = await page("F", { ...out, matches: one }, { ...all, matches: one });
    expect(html).toContain('data-testid="player-form-chart"');
    expect(html).not.toContain("0 tiros");
    expect(html).not.toContain(">valoración<");
  });

  // UX-385: a league without line-ups knows him for the matches that name him: his goals, and not how many he played
  const named: SheetMatch[] = matches.map((m) => ({
    ...m,
    started: null,
    minutes: null,
    figures: told({ goals: 2 }),
  }));
  const partly = "Cobertura limitada: de muchos partidos solo se sabe quién marcó";
  const totals: SheetSplit = {
    ...season,
    matches: null,
    minutes: null,
    figures: season.figures.map((f) => ({ ...f, per_match: null, per90: null })),
  };

  test("a season that does not say how many he played shows his goals and no count of matches", async () => {
    const d = detail("F");
    const unknown = {
      ...d,
      seasons: {
        ...d.seasons,
        data: d.seasons.data.map((r) => ({ ...r, apps: null, starts: null, minutes: null })),
      },
      matches: { ...d.matches, data: [] },
    } as PlayerDetail;
    const html = await renderPage(<PlayerPage playerId="4168" />, (c) => {
      seed({ ...out, matches: named, splits: [totals] }, { ...all, matches: [] })(c);
      c.setQueryData(["v1", "player", "4168"], { status: "ok", data: unknown });
    });
    const block = html.slice(html.indexOf('data-testid="player-season-figures"'));
    const figures = block.slice(0, block.indexOf("</dl>"));
    expect(figures).toContain(">30<");
    for (const name of ["partidos", "de titular", "minutos", "valoración"])
      expect(figures).not.toContain(`>${name}<`);
    expect(html).not.toContain('data-testid="player-form-chart"');
    const stats = await renderPage(
      <PlayerPage playerId="4168" />,
      (c) => {
        seed({ ...out, matches: named, splits: [totals] }, { ...all, matches: [] })(c);
        c.setQueryData(["v1", "player", "4168"], { status: "ok", data: unknown });
      },
      "/players/4168?tab=stats",
    );
    const table = stats.slice(stats.indexOf('data-testid="player-seasons"'));
    const heads = table.slice(0, table.indexOf("</thead>"));
    expect(heads).toContain(">Goles<");
    for (const name of ["PJ", "Tit.", "Min"]) expect(heads).not.toContain(`>${name}<`);
  });

  test("a match nobody wrote his minutes of: his goals, and neither «0′» nor «desde la banca»", async () => {
    const html = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} initialOpen={[5]} />,
      seed(
        { ...out, matches: named },
        { ...all, matches: named.map((m) => ({ ...m, competition: second, season: 2026 })) },
      ),
    );
    expect(html).toContain(">2 goles<");
    expect(html).not.toContain("0′");
    expect(html).not.toContain("null");
    expect(html).not.toContain("desde la banca");
    expect(html).not.toContain("De titular");
  });

  test("Partidos where nobody knows which were his last: the season's that name him, and why they are not all", async () => {
    const html = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} />,
      seed({ ...out, matches: named, splits: [totals] }, { ...all, matches: [] }),
    );
    const sum = html.slice(html.indexOf('data-testid="sheet-sum"'));
    expect(sum.slice(0, sum.indexOf("</p>"))).toMatch(/>4 goles · 0 asistencias$/);
    expect(html).toContain(partly);
    const known = await renderPage(
      <SheetMatches playerId="4168" position="Attacker" fallback={null} />,
      seed(out, all),
    );
    expect(known).not.toContain(partly);
  });

  test("Estadísticas without a mean to give: the totals, nothing to choose and no splits", async () => {
    const stats = await renderPage(
      <SheetStats playerId="4168" position="Attacker" />,
      seed({ ...out, matches: named, splits: [totals, { ...totals, key: "home" }] }, all),
    );
    expect(stats).toContain(">30<");
    expect(stats).not.toContain('data-testid="sheet-mode"');
    expect(stats).not.toContain('data-testid="sheet-divisions"');
    expect(stats).not.toContain('data-testid="sheet-window"');
    expect(stats).not.toContain('data-testid="sheet-meta"');
    expect(stats).toContain(partly);
  });
});
