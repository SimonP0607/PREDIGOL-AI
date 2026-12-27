/** What a parlay of the reader says of itself (Mis picks, UX-512; Parlays): its name, how it is going, how it ended and when its prices were read. */
import type { UserParlay } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatKickoffInside } from "@/lib/time";
import { legTally, type WithLegs } from "../parlayHistory";
import { goingOf, pricesRead } from "./standing";

/** Its own name, or how many selections it has. */
export const parlayName = (p: UserParlay) =>
  p.name ?? t("records.mine.parlays.unnamed", { count: p.legs.length });

/** How an open parlay is going: «Empieza hoy 7:30 am», «En juego · 2 de 4 acertadas». */
export function goingText(p: UserParlay): string {
  const g = goingOf(p);
  if (g.state === "starts")
    return t("records.mine.open.starts", { when: formatKickoffInside(g.at) });
  const hit = t("records.mine.open.hit", { won: g.won, total: g.total });
  if (g.state === "goesOn")
    return `${hit} · ${t("records.mine.open.goesOn", { when: formatKickoffInside(g.at) })}`;
  return `${t(`records.mine.open.${g.state}`)} · ${hit}`;
}

/** When the prices of the parlay were read: one moment, or from which to which. */
export function pricesText(p: UserParlay): string | null {
  const read = pricesRead(p);
  if (!read) return null;
  return read.same
    ? t("records.mine.open.pricesAt", { when: formatKickoffInside(read.to) })
    : t("records.mine.open.pricesBetween", {
        from: formatKickoffInside(read.from),
        to: formatKickoffInside(read.to),
      });
}

/** «Acertó 3 de 4»; one lost with others still to play: «Falló 1 de 3» (UX-479); not over yet: «1 de 3 acertadas», or how many it has. */
export function hitText(p: WithLegs & { status: string }): string {
  const tally = legTally(p);
  if (p.status === "LOST" && tally.open > 0) return t("records.mine.done.missed", tally);
  if (tally.open === tally.total) return t("parlays.legs", { count: tally.total });
  return tally.open > 0
    ? t("records.mine.open.hit", { won: tally.won, total: tally.total })
    : t("records.mine.done.hit", tally);
}
