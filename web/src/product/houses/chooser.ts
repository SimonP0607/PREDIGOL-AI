/**
 * What the reader is offered in «Mis casas y mercados» (UX-568): the houses Colombia's regulator authorises first, the rest of the houses, and
 * the markets where people trade with each other. Pure.
 */
import { holds } from "@/lib/fold";
import type { BookmakerBadge, ExchangeBadge } from "@/lib/api/v1/types_favorites";

export interface Offer {
  licensed: BookmakerBadge[];
  others: BookmakerBadge[];
  markets: ExchangeBadge[];
}

/** The offer by groups; with something typed, only what it names. A house the reader keeps is always in it, whether or not it still prices. */
export function offerOf(
  options: { bookmakers: readonly BookmakerBadge[]; exchanges: readonly ExchangeBadge[] },
  kept: { bookmakers: readonly BookmakerBadge[]; exchanges: readonly ExchangeBadge[] },
  typed = "",
): Offer {
  const q = typed.trim();
  const named = (x: { name: string }) => q === "" || holds(x.name, q);
  const houses = [
    ...options.bookmakers,
    ...kept.bookmakers.filter((b) => !options.bookmakers.some((o) => o.id === b.id)),
  ].filter(named);
  const markets = [
    ...options.exchanges,
    ...kept.exchanges.filter((e) => !options.exchanges.some((o) => o.key === e.key)),
  ].filter(named);
  return {
    licensed: houses.filter((b) => b.licensed),
    others: houses.filter((b) => !b.licensed),
    markets,
  };
}

/** Of a group, at least this many are in sight before «Ver las otras»; the ones the reader keeps, always. */
export const IN_SIGHT = 3;

/** The rows in sight and how many wait behind a button: the kept ones first, and never a button for one or two more. */
export function inSight<T>(
  rows: readonly T[],
  isKept: (row: T) => boolean,
  all: boolean,
): { shown: T[]; rest: number } {
  const ordered = [...rows.filter(isKept), ...rows.filter((r) => !isKept(r))];
  const kept = ordered.filter(isKept).length;
  const some = Math.max(IN_SIGHT, kept);
  if (all || ordered.length - some <= 2) return { shown: ordered, rest: 0 };
  return { shown: ordered.slice(0, some), rest: ordered.length - some };
}
