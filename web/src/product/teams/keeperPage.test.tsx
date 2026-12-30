/**
 * UX-358: a goalkeeper's page speaks of his saves and the goals he let in where the others' speaks of shots: «Temporada», «Forma» and
 * every match of Partidos. Until then it said «90′ · 0 tiros, 0 a puerta» under each of his matches.
 */
import { describe, expect, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import type { PlayerDetail } from "@/lib/api/v1/types_center";
import type { MatchFigures, PlayerMatchesOut, SheetMatch } from "@/lib/api/v1/types_playermatches";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { PlayerPage } from "./PlayerPage";
import { SheetMatches } from "./SheetBlocks";
import { cleanSheet, detailLines, keeperPoints, sheetSum } from "./playerSheet";

setLocale("es");

const EMPTY = {
  goals: 0,
  assists: 0,
  shots_total: 0,
  shots_on_target: 0,
  passes_total: 25,
} as MatchFigures;

/** [saves, goals he let in, goals of the rival, minutes, started] */
type Night = [number | null, number | null, number, number?, boolean?];
const NIGHTS: Night[] = [
  [3, 1, 1],
  [0, 3, 3],
  [4, 0, 0],
  [2, null, 2, 60],
  [1, 0, 1, 30, false],
];

const MATCHES: SheetMatch[] = NIGHTS.map(
  ([saves, conceded, against, minutes = 90, started = true], i) => ({
    fixture_id: 10 + i,
    kickoff_at: `2026-12-${String(19 - i * 3).padStart(2, "0")}T15:00:00Z`,
    team: { id: 16, name: "Atlético Cordillera", provider_team_id: 50 },
    opponent: { id: 100 + i, name: `Rival ${i + 1}`, provider_team_id: 100 + i },
    venue: "home",
    goals_for: 1,
    goals_against: against,
    result: against > 1 ? "L" : against === 1 ? "D" : "W",
    started,
    minutes,
    captain: false,
    rating: 6.9,
    detailed: true,
    figures: { ...EMPTY, saves, goals_conceded: conceded },
    competition: { id: 1, name: "Liga Andina", country: "Colombia" },
    season: 2026,
  }),
);

const answer = (scope: "all" | "season"): PlayerMatchesOut =>
  ({
    version: "player-matches-v1",
    player_id: 4116,
    player_name: "J. Quiceno",
    scope,
    competition: scope === "all" ? null : { id: 1, name: "Liga Andina", country: "Colombia" },
    season: scope === "all" ? null : 2026,
    choices: [
      {
        competition: { id: 1, name: "Liga Andina", country: "Colombia" },
        season: 2026,
        matches: 5,
        minutes: 360,
      },
    ],
    matches: MATCHES,
    splits: [
      {
        key: "season",
        matches: 5,
        minutes: 360,
        figures: [
          {
            key: "saves",
            total: 10,
            matches_with_data: 5,
            minutes_with_data: 360,
            per_match: 2,
            per90: 2.5,
            short_sample: true,
          },
          {
            key: "goals_conceded",
            total: 4,
            matches_with_data: 4,
            minutes_with_data: 300,
            per_match: 1,
            per90: 1.2,
            short_sample: true,
          },
        ],
        ratios: [
          { key: "save_pct", value: 66.667, numerator: 8, denominator: 12, matches_with_data: 4 },
        ],
      },
    ],
    min_minutes: 450,
    rule: "",
    rating_label: "",
    source: "",
  }) as unknown as PlayerMatchesOut;

const sec = <T,>(data: T) => ({ status: "ok", data, reason: null });
const detail = {
  player: {
    id: 4116,
    name: "J. Quiceno",
    position: "Goalkeeper",
    team: "Atlético Cordillera",
    team_id: null,
  },
  seasons: sec([
    {
      competition: "Liga Andina",
      season: 2026,
      team: "Atlético Cordillera",
      apps: 5,
      starts: 4,
      minutes: 360,
      goals: 0,
      assists: 0,
      avg_rating: "6.9",
    },
  ]),
  matches: sec([]),
  club_history: sec([]),
  transfers: sec([]),
  trophies: sec([]),
  national_caps: sec([]),
} as unknown as PlayerDetail;

const seed = (c: QueryClient) => {
  c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
  c.setQueryData(["v1", "player", "4116"], { status: "ok", data: detail });
  c.setQueryData(["v1", "player-matches", "4116", null, null], {
    status: "ok",
    data: answer("season"),
  });
  c.setQueryData(["v1", "player-matches-all", "4116", 20], { status: "ok", data: answer("all") });
};

const words = (html: string) =>
  html
    .replace(/<title>.*?<\/title>/g, "")
    .replace(/<[^>]+>/g, "|")
    .replace(/\|+/g, "|");

describe("a goalkeeper's matches, in numbers", () => {
  test("a clean sheet is a whole match without a goal; what nobody says is not counted", () => {
    expect(MATCHES.map(cleanSheet)).toEqual([false, false, true, false, false]);
    const sum = sheetSum(MATCHES);
    expect([sum.saves, sum.conceded, sum.cleanSheets]).toEqual([10, 4, 1]);
    expect(keeperPoints(answer("all"), 3).map((p) => [p.saves, p.conceded])).toEqual([
      [4, 0],
      [0, 3],
      [3, 1],
    ]);
  });
});

describe("the sheet that opens under a goalkeeper's match", () => {
  const night = (figures: Partial<MatchFigures>): SheetMatch => ({
    ...MATCHES[0]!,
    figures: { ...MATCHES[0]!.figures, penalties_saved: 0, yellow_cards: 0, ...figures },
  });
  const keys = (m: SheetMatch) => detailLines(m, "Goalkeeper").map((l) => l.key);

  test("opens with his own figures, and a 0 in shots is left out", () => {
    expect(keys(night({}))).toEqual([
      "saves",
      "goals_conceded",
      "penalties_saved",
      "passes_total",
      "yellow_cards",
    ]);
  });

  test("the goal he scored is there", () => {
    expect(keys(night({ goals: 1, shots_total: 1 }))).toContain("goals");
  });
});

describe("a goalkeeper's page", () => {
  test("Partidos: his saves and the goals under each match and over the list; never his shots", async () => {
    const html = words(
      await renderPage(
        <SheetMatches playerId="4116" position="Goalkeeper" fallback={null} />,
        seed,
      ),
    );
    expect(html).toContain(
      "5 partidos · 360 minutos · 10 atajadas · 4 goles recibidos · 1 arco en cero",
    );
    expect(html).toContain("90′ · 3 atajadas · 1 gol recibido");
    expect(html).toContain("90′ · 0 atajadas · 3 goles recibidos");
    expect(html).toContain("60′ · 2 atajadas|");
    expect(html).toContain("30′ desde la banca · 1 atajada · 0 goles recibidos");
    expect(html).not.toContain("tiros");
  });

  test("Resumen at a desk: the season and the form on the left, the next match and his clubs beside them; on a phone the next match first (UX-590)", async () => {
    const blocks = (part: string) => [...part.matchAll(/data-block="(\w+)"/g)].map((m) => m[1]);
    const columns = (page: string) => {
      const side = page.indexOf("<aside");
      return [blocks(page.slice(0, side)), blocks(page.slice(side))];
    };
    const phone = (page: string) =>
      [...page.matchAll(/data-block="(\w+)" class="[^"]*\border-(\d+)\b/g)]
        .sort((a, b) => Number(a[2]) - Number(b[2]))
        .map((m) => m[1]);
    const page = await renderPage(<PlayerPage playerId="4116" />, seed);
    expect(columns(page)).toEqual([
      ["season", "form"],
      ["next", "clubs"],
    ]);
    expect(phone(page)).toEqual(["next", "season", "form", "clubs"]);
    // of a player whose league keeps no figures the season is one line: his next match leads the page
    const bare = await renderPage(<PlayerPage playerId="4116" />, (c) => {
      seed(c);
      const none = { ...detail, seasons: { status: "empty", data: [], reason: null } };
      c.setQueryData(["v1", "player", "4116"], { status: "ok", data: none });
    });
    expect(columns(bare)).toEqual([["next", "season", "form"], ["clubs"]]);
    expect(phone(bare)).toEqual(["next", "season", "form", "clubs"]);
  });

  test("Resumen: the season's four figures of his own, and the form with what came to his goal", async () => {
    const page = await renderPage(<PlayerPage playerId="4116" />, seed);
    expect(page).toContain('data-testid="player-form-keeper"');
    expect(page).not.toContain('data-testid="player-form-shots"');
    // under each bar, the rival's crest (lámina J02), the oldest first
    const rivals = page.split('data-testid="player-form-rivals"')[1]!;
    expect([...rivals.matchAll(/title="(Rival \d)"/g)].map((r) => r[1])).toEqual([
      "Rival 5",
      "Rival 4",
      "Rival 3",
      "Rival 2",
      "Rival 1",
    ]);
    const html = words(page);
    for (const w of ["atajadas|10", "goles recibidos|4", "% de atajadas|67", "arcos en cero|1"])
      expect(html).toContain(w);
    expect(html).toContain(
      "Todas las competiciones · 360 minutos · titular en 4 de 5 · 10 atajadas · 4 goles recibidos · 1 arco en cero",
    );
    expect(html).toContain("Goles recibidos");
    expect(html).not.toContain("al arco");
  });
});
