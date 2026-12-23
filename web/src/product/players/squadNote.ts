/** What a squad's figures are, under its table (UX-350): where the list comes from decides it (`club_source`). */
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { t } from "@/product/teams/teamTableText";
import { measured } from "./squad";

export function squadNote(players: readonly PlayerSummary[]): string {
  // who has played for the side in the window: a national side, or a club whose squad the provider does not give
  if (!players.some((p) => p.club_source === "squad")) return t("teamtable.squad.notePlayed");
  return t(measured(players) ? "teamtable.squad.note" : "teamtable.squad.noteNames");
}
