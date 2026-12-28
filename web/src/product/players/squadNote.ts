/** What a squad's figures are, under its table (UX-350): where the list comes from decides it (`club_source`). */
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { t } from "@/product/teams/teamTableText";
import { measured } from "./squad";

export function squadNote(players: readonly PlayerSummary[]): string {
  // who has played for the side in the window: a national side, or a club whose squad the provider does not give
  const own = players.some((p) => p.club_source === "squad");
  if (own && !measured(players)) return t("teamtable.squad.noteNames");
  // how the rating is made, only under a table that has it: a league without it has no such column (UX-558)
  const rated = players.some((p) => p.avg_rating !== null);
  return [
    t(own ? "teamtable.squad.note" : "teamtable.squad.notePlayed"),
    rated ? t(own ? "teamtable.squad.noteRating" : "teamtable.squad.notePlayedRating") : null,
  ]
    .filter(Boolean)
    .join(" ");
}
