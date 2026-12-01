/**
 * Whose fact it is, for a pick on one side of a match: the chosen team's or the rival's. Kept apart from the explanation's
 * text so a leg's line can say it without bringing the whole explanation into the first visit's JS.
 */
import type { ReadingFact } from "@/lib/api/v1/types_reading";

export type FactSubject = "chosen" | "rival" | null;

export function factSubject(
  pick: { market_key: string; selection: string },
  fact: Pick<ReadingFact, "params">,
): FactSubject {
  if (pick.market_key !== "1X2") return null;
  const backed = pick.selection.toLowerCase();
  const side = fact.params["side"];
  if ((backed !== "home" && backed !== "away") || (side !== "home" && side !== "away")) {
    return null;
  }
  return side === backed ? "chosen" : "rival";
}
