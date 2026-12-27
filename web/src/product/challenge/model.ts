/** What «El reto del día» (UX-526) reads from its answer: pure, for the page, Inicio's line and the tests. */
import type { Challenge, ChallengeName } from "@/lib/api/v1/types_challenge";
import { dayKey, formatTime, zonedInstant } from "@/lib/time";
import { countryLabel } from "@/product/matches/country";
import { positionLabel } from "@/product/shared/position";
import { t } from "./text";

/** The address that is shared: short, and the page's own. */
export const CHALLENGE_PATH = "/reto";

/** «Delantero · 27 años», and his country once it is open. */
export function whoLine(c: Pick<Challenge, "position" | "age" | "country">): string {
  return [
    positionLabel(c.position),
    t("challenge.age", { count: c.age }),
    countryLabel(c.country, null),
  ]
    .filter(Boolean)
    .join(" · ");
}

export type Mark = "miss" | "hit" | "left";

/** The five tries as they went: the misses, the right one and the ones not used. */
export function marks(c: Pick<Challenge, "tries" | "tries_used" | "state">): Mark[] {
  return Array.from({ length: c.tries }, (_, i) =>
    i >= c.tries_used ? "left" : c.state === "solved" && i === c.tries_used - 1 ? "hit" : "miss",
  );
}

/** What goes to a chat: which one it was and in how many, never who he is. */
export function shareText(c: Pick<Challenge, "number" | "tries" | "tries_used" | "state">): string {
  return c.state === "solved"
    ? t("challenge.share.won", { number: c.number, tries: c.tries_used, of: c.tries })
    : t("challenge.share.lost", { number: c.number });
}

/** When the next one comes out, in the reader's hours: Colombia's midnight is another hour elsewhere. */
export function nextLine(next_at: string): string {
  return zonedInstant(dayKey(next_at)) === Date.parse(next_at)
    ? t("challenge.next.midnight")
    : t("challenge.next.hour", { time: formatTime(next_at) });
}

/** Two of one name are told apart by the year they were born; where the country already does, it is not said. */
export function namesToSay(
  found: readonly ChallengeName[],
): { id: number; name: string; note: string }[] {
  const same = (a: ChallengeName, b: ChallengeName) => a.name === b.name && a.country === b.country;
  return found.map((p) => ({
    id: p.id,
    name: p.name,
    note: [
      countryLabel(p.country, null),
      found.filter((x) => same(x, p)).length > 1 ? p.born : null,
    ]
      .filter(Boolean)
      .join(" · "),
  }));
}
