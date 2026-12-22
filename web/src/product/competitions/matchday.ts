/**
 * «Jornada X de Y» in the head of a competition's table (plan PM, PM-05-08; BE-121, UX-330). The API sends it only when the stage's
 * whole calendar is known (`whole_calendar`), so a table without it says nothing: the page never counts rounds itself.
 */
import type { StageMatchday } from "@/lib/api/v1/types_center";
import { t } from "./text";

/** The words for a table's matchday, or null when there is none to say (absent, null or not a sound pair of numbers). */
export function matchdayText(md: StageMatchday | null | undefined): string | null {
  if (!md) return null;
  const { current, total } = md;
  if (!Number.isInteger(total) || total < 1) return null;
  if (md.basis === "stage_finished")
    return t("competitions.table.matchdayFinished", { count: total });
  if (md.basis !== "current_round" || !Number.isInteger(current) || current < 1 || current > total)
    return null;
  return t("competitions.table.matchday", { current, total });
}
