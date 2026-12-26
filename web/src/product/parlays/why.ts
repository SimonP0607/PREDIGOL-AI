/** The numbers behind "Por qué" (REVIEW point 15), kept apart from the component so they are tested on their own. */
import type { Dec } from "@/lib/api/v1/types";
import { toNumber } from "@/lib/i18n/format";

/** What the odds are worth according to the bookmakers, without their margin: 1 / p_market. */
export function fairOf(pMarket: Dec): number | null {
  const p = toNumber(pMarket);
  return p === null || p <= 0 ? null : 1 / p;
}
