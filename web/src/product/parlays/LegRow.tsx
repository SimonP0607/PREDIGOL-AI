/**
 * One leg of a parlay, laid out the same wherever a parlay is shown in full: the match (a link to it), the
 * selection, why it is there (REVIEW point 15) and its price - a price chosen the Cuotas way while the match has not
 * started (REVIEW point 18), the price as taken once it has.
 */
import { t } from "@/lib/i18n";
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { EvBadge, Kickoff, OddsPill } from "@/product/shared/Bits";
import { marketName } from "@/product/shared/markets";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { hasStarted } from "@/product/records/model";
import { LegFact } from "./LegFact";
import { LegWhy } from "./LegWhy";
import { legLabel, pickableOfView, type LegView } from "./legs";

export function LegNumber({ n }: { n: number }) {
  return (
    <span
      aria-hidden
      className="numeric flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-gold text-xs font-extrabold leading-none text-gold-foreground"
    >
      {n}
    </span>
  );
}

/** The price, chosen the Cuotas way before kick-off; as it was taken after. */
export function LegPrice({ leg, size = "md" }: { leg: LegView; size?: "sm" | "md" }) {
  const started = hasStarted({ kickoff_at: leg.kickoff_at, status_group: leg.status_group });
  return started ? (
    <OddsPill odds={leg.odds} size={size} />
  ) : (
    <SelectablePrice sel={pickableOfView(leg)} size={size} />
  );
}

export function LegRow({
  leg,
  state,
  status,
}: {
  leg: LegView;
  /** The leg's result or the match's state, for a recorded parlay. */
  state?: ReactNode;
  /** data-status, for the records' tests. */
  status?: string | undefined;
}) {
  // Lámina L01: one line per selection - its number, the selection, the match and its time, then the price and how it
  // stands; the one fact in view and the full «Por qué está» one tap away, so the card reads like the sheet.
  return (
    <li data-testid="parlay-leg" data-status={status} className="px-4 py-3.5 sm:px-5">
      {/* the longest word of a name («Mönchengladbach») fits beside the price, or the price goes under it (320 px) */}
      <div className="flex flex-wrap items-start gap-x-3 gap-y-2">
        <LegNumber n={leg.n} />
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(leg.fixture_id) }}
          className="min-w-[min(100%,8.875rem)] flex-1 basis-0 rounded-md focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          <div
            className="font-display text-base font-bold leading-snug"
            data-testid="parlay-leg-selection"
          >
            {legLabel(leg)}
          </div>
          <div className="mt-0.5 text-caption text-muted-foreground">
            {leg.home.name} – {leg.away.name}{" "}
            {leg.score ? (
              <b className="numeric text-foreground">
                {leg.score.home}–{leg.score.away}
              </b>
            ) : null}{" "}
            {/* its clock separates it: a dot before it stayed alone at the end of the line on a phone */}
            <Kickoff at={leg.kickoff_at} className="inline-flex whitespace-nowrap" />
          </div>
          <div className="mt-0.5 text-caption text-subtle-foreground">
            {marketName(leg.market_key)}
            {leg.bookmaker ? ` · ${leg.bookmaker}` : ""}
          </div>
        </Link>
        <div className="ml-auto flex shrink-0 flex-col items-end gap-1.5">
          <LegPrice leg={leg} />
          {state}
        </div>
      </div>
      {leg.serverWhy ? (
        // IA-295: the leg's why as Intelligence wrote it - the same sentence as its pick's card
        <p
          className="ml-9 mt-2 text-caption leading-snug text-muted-foreground"
          data-testid="leg-server-why"
        >
          {leg.serverWhy}
        </p>
      ) : (
        <LegFact fact={leg.fact} pick={leg} className="ml-9 mt-2" />
      )}
      <details className="group ml-9 mt-1.5">
        <summary className="tap-y relative w-fit cursor-pointer list-none py-1 text-xs font-semibold text-primary hover:underline">
          {t("parlays.why.title")}
        </summary>
        <div className="mt-2 space-y-2">
          <EvBadge ev={leg.why.ev} />
          <LegWhy why={leg.why} frozen={leg.frozen} />
        </div>
      </details>
    </li>
  );
}
