/**
 * BE-124 (plan PM, PM-09-06): the expected table of a competition, `GET /competitions/{id}/expected-table` (`expected-table-v1`,
 * contract 1.0.0). The points each team would have from the provider's xG of its matches already played, with a 95 % margin, next
 * to the points it got. Never a forecast nor a signal of value: `note` says so, and `label` names whose xG it is. Rows only for a
 * league whose xG the matrix grades B or better (`visible`); otherwise `not_available` with the reason and no rows. 404 while
 * FBI_EXPECTED_TABLE is off.
 */
import type { Iso } from "./types";

export interface ExpectedRow {
  team: { id: number; name: string | null };
  /** Its matches with the xG of both teams. */
  matches: number;
  /** Expected points: the sum of 3 · P(win) + P(draw), each team's goals Poisson with mean its xG. */
  xpts: number;
  /** 1.96 · sqrt(sum of the variances): how far the real points may fall by chance alone. */
  margin95: number;
  /** The points it got in the same matches. */
  points: number;
  points_minus_xpts: number;
  xg_for: number;
  xg_against: number;
  xgd: number;
  goals_for: number;
  goals_against: number;
}

export interface ExpectedTableOut {
  version: "expected-table-v1";
  /** «xG de cada partido»: what the points come from; never who supplies it (UX-401). */
  label: string;
  formula: string;
  note: string;
  competition_id: number;
  competition_season_id: number;
  name: string;
  season: number;
  as_of: Iso;
  xg_level: string | null;
  visibility: "visible" | "sin_cobertura" | "sin_medir" | "no_es_liga";
  /** Finished matches with the xG of both teams. */
  matches: number;
  /** Finished matches left out because a team's xG is missing. */
  without_xg: number;
  /** By expected points, then expected goal difference, expected goals for and name. Empty when not visible. */
  rows: ExpectedRow[];
}
