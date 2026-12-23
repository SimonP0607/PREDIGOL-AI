/**
 * What a match of the list is for (UX-397): the code its competition's rules give its tie (`round_name.decides`, IA-519), when it is one
 * the list words.
 */
import type { RoundDecides } from "@/lib/api/v1/types";
import type { MatchItem } from "./model";

/** The codes the list words. `advance` - who goes on to the next round - is what every knock-out does: it says nothing here. */
const STAKES: ReadonlySet<RoundDecides> = new Set([
  "title",
  "promotion",
  "stay_up",
  "place",
  "position",
]);

/** What the match is for, by its competition's rules (`round_name.decides`, IA-519), or null: not said, or a match that is off. */
export function rowStake(item: MatchItem): RoundDecides | null {
  const code = item.match.round_name?.decides ?? null;
  return code && STAKES.has(code) && item.group !== "cancelled" ? code : null;
}
