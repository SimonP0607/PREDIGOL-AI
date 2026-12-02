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

/**
 * Which way a fact points for a 1X2 pick, when its own code says so: a run without a loss helps the side it belongs to and
 * hurts the other; a run without a win does the opposite. Every other fact (form, rest, xG, table) is neutral here: the card
 * does not guess a direction the reading did not give. Without a known side nothing is claimed.
 */
const UNBEATEN = "streak_unbeaten";
const WINLESS = "streak_winless";

export function leaning(code: string, subject: FactSubject): "for" | "against" | null {
  if (subject === null || (code !== UNBEATEN && code !== WINLESS)) return null;
  const good = (code === UNBEATEN) === (subject === "chosen");
  return good ? "for" : "against";
}
