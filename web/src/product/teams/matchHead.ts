/** What a match is, over its card in a profile (lámina 11, lámina J02): the competition, its phase and its matchday. */
import type { MatchSummary } from "@/lib/api/v1/types";
import { getLocale } from "@/lib/i18n";
import { stageLabel } from "./phaseTable";
import { t as tt } from "./teamTableText";

/** «fecha 5» from the provider's round («Clausura - Quadrangular - 5»), as lámina 11 writes each result. */
export function matchday(round: string | null): string | null {
  const n = round?.match(/ - (\d+)$/)?.[1];
  return n ? tt("teamtable.matchday", { n }) : null;
}

/** «Premier League · Fase regular · fecha 17». */
export function matchHead(m: Pick<MatchSummary, "competition" | "round">): string {
  const stage = m.round ? stageLabel(m.round.replace(/ - \d+$/, ""), getLocale() === "es") : null;
  return [m.competition.name, stage, matchday(m.round)].filter(Boolean).join(" · ");
}
