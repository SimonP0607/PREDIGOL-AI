/**
 * Who won the last final of a competition and how (UX-629), in the words its card says it with. Pure: the figures are the tie's own, which the
 * backend read with the goals of extra time in and the shoot-out apart.
 */
import type { Champion, FinalScore } from "@/lib/api/v1/types_champion";

/** «3-1», the champion's goals first: it is its story. */
const said = (s: FinalScore) => `${s.champion}-${s.runner_up}`;

/** The sentence of how it was won and what it says: «en penaltis, 4-3, después de un 3-3 en el global». */
export function wayOf(told: Pick<Champion, "decided_by" | "goals" | "shootout" | "matches">): {
  key: string;
  score: string;
  pens: string;
} {
  const score = told.goals ? said(told.goals) : "";
  const pens = told.shootout ? said(told.shootout) : "";
  const both = told.matches.length > 1 ? "both" : "one";
  const way = told.decided_by;
  if (!score) return { key: "plain", score, pens };
  if (way === "penalties") return { key: pens ? `${both}.penalties` : "plain", score, pens };
  if (way === "extra_time") return { key: `${both}.extraTime`, score, pens };
  if (way === "normal_time" || way === "aggregate") return { key: `${both}.goals`, score, pens };
  return { key: way === "away_goals" ? "both.awayGoals" : "plain", score, pens };
}

/** The tournament of the season a final is of, from its label: «Clausura - Final» is Clausura's; null, the season's own. */
export function tournamentOf(round: string): string | null {
  const parts = round.split(/\s+-\s+/);
  return parts.length > 1 ? parts.slice(0, -1).join(" - ") : null;
}
