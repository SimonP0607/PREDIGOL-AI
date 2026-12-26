/** What a match is, over its card in a profile (lámina 11, lámina J02): the competition, its phase and its matchday. */
import type { MatchSummary } from "@/lib/api/v1/types";
import { matchRound, repeatsCompetition, stageLabel } from "@/product/shared/rounds";
import { t as tt } from "./teamTableText";

/** «jornada 5» from the provider's round («Clausura - Quadrangular - 5»), over each result of lámina 11. */
export function matchday(round: string | null): string | null {
  const n = round?.match(/ - (\d+)$/)?.[1];
  return n ? tt("teamtable.matchday", { n }) : null;
}

/** A league's own round robin: «Premier League · jornada 17» says it, without «Fase regular» between the two (UX-511). */
const REGULAR = /^regular season$/i;

/** «Premier League · jornada 17», «Primera A · Clausura · jornada 5». */
export function matchHead(m: Pick<MatchSummary, "competition" | "round" | "round_name">): string {
  if (m.round_name) return `${m.competition.name} · ${matchRound(m)}`;
  const phase = m.round?.replace(/ - \d+$/, "") ?? "";
  const said = phase && !REGULAR.test(phase) && !repeatsCompetition(phase, m.competition.name);
  const stage = said ? stageLabel(phase) : null;
  return [m.competition.name, stage, matchday(m.round)].filter(Boolean).join(" · ");
}
