/** UX-355: a goalkeeper's goals conceded and share of saves are not shown while C-13 counts the provider's blanks as 0. */
import { describe, expect, it } from "bun:test";
import { keeperFiguresHeld } from "./keeperFigures";
import type { StatsProfile } from "./types_stats";

const KEYS = ["saves", "save_pct", "goals_conceded", "passes", "pass_accuracy"];

function answer(calcVersion: string, player: unknown = null): { data: StatsProfile } {
  const body = {
    position: "portero",
    figures: KEYS.map((key) => ({ key, value: 1 })),
    last5: [
      {
        fixture_id: 1,
        values: ["saves", "goals_conceded", "passes"].map((key) => ({ key, value: 0 })),
      },
    ],
  };
  return {
    data: { entities: [{ calc_version: calcVersion, player: player ?? body }] },
  } as unknown as { data: StatsProfile };
}

const figures = (a: { data: StatsProfile }) =>
  (a.data.entities[0]!.player as { figures: { key: string }[] }).figures.map((f) => f.key);
const strip = (a: { data: StatsProfile }) =>
  (a.data.entities[0]!.player as { last5: { values: { key: string }[] }[] }).last5[0]!.values.map(
    (v) => v.key,
  );

describe("a goalkeeper's figures that were counted wrong", () => {
  it("leaves them out of player-agg-v2, in the figures and in the last five", () => {
    const held = keeperFiguresHeld(answer("player-agg-v2"));
    expect(figures(held)).toEqual(["saves", "passes", "pass_accuracy"]);
    expect(strip(held)).toEqual(["saves", "passes"]);
  });

  it("shows them again with the next version, and touches nothing before it", () => {
    for (const v of ["player-agg-v1", "player-agg-v3", "team-agg-v1"]) {
      expect(figures(keeperFiguresHeld(answer(v)))).toEqual(KEYS);
      expect(strip(keeperFiguresHeld(answer(v)))).toEqual(["saves", "goals_conceded", "passes"]);
    }
  });

  it("lets through an answer without a player, or without entities", () => {
    const missing = answer("player-agg-v2", { missing: true, missing_reason: "sin_datos" });
    expect(keeperFiguresHeld(missing)).toBe(missing);
    const empty = { data: { entities: [] } } as unknown as { data: StatsProfile };
    expect(keeperFiguresHeld(empty)).toBe(empty);
  });
});
