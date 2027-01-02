/**
 * One leg of a parlay of PrediGol, laid out as the reader's own in Mis picks (UX-513): what was chosen and its match - a link to it - on the
 * left; its odds and the hour, the minute or how it stands on the right. Under it, why it is there in a sentence, and the rest of the
 * reasons (REVIEW point 15) one tap away. Before kick-off the odds are chosen the Cuotas way (REVIEW point 18); after, as they were taken.
 */
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { MatchLine, MatchSides, MatchWhen } from "@/product/records/mine/MatchBits";
import { ResultMark } from "@/product/records/mine/ResultMark";
import { hasStarted, RESULT_TERM } from "@/product/records/model";
import { LegFact } from "./LegFact";
import { LegWhy } from "./LegWhy";
import { legLabel, pickableOfView, type LegView } from "./legs";

/** Its number, on PrediGol's gold. */
export function LegNumber({ n }: { n: number }) {
  return (
    <span
      aria-hidden
      className="numeric mt-px flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-gold text-xs font-extrabold leading-none text-gold-foreground"
    >
      {n}
    </span>
  );
}

export function LegRow({ leg }: { leg: LegView }) {
  const m = leg.match;
  const settled = leg.status !== "PENDING";
  return (
    <li data-testid="parlay-leg" data-status={leg.status} className="px-4 py-3 sm:px-5">
      {/* on the narrowest phones the odds go under the match: beside it they cut «Mönchengladbach» in two */}
      <div className="flex flex-wrap items-start gap-x-3 gap-y-1">
        {settled ? (
          <ResultMark status={leg.status} testId="parlay-leg-mark" />
        ) : (
          <LegNumber n={leg.n} />
        )}
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(m.fixture_id) }}
          {...(settled ? { hash: "postmatch" } : {})}
          data-testid="parlay-leg-match"
          className="group/match -my-1 min-w-0 grow basis-34 rounded-md py-1 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          <span
            className="block break-words text-sm font-semibold leading-snug"
            data-testid="parlay-leg-selection"
          >
            {legLabel(leg)}
          </span>
          <MatchLine>
            <MatchSides match={m} status={leg.status} />
          </MatchLine>
        </Link>
        <span className="ml-auto flex max-w-28 shrink-0 flex-col items-end gap-0.5 text-right">
          {hasStarted(m) ? (
            <span className="numeric text-sm font-semibold leading-snug text-gold-strong">
              {formatOdds(leg.odds)}
            </span>
          ) : (
            <SelectablePrice sel={pickableOfView(leg)} size="sm" />
          )}
          {settled ? (
            RESULT_TERM[leg.status] ? (
              <span className="text-caption text-muted-foreground">
                {t(`records.status.${leg.status}`)}
              </span>
            ) : null
          ) : (
            <MatchWhen match={m} />
          )}
        </span>
      </div>
      <div className="pl-9">
        {leg.serverWhy ? (
          // IA-295: the leg's why as Intelligence wrote it - the same sentence as its pick's card
          <p
            className="mt-1.5 text-caption leading-snug text-muted-foreground"
            data-testid="leg-server-why"
          >
            {leg.serverWhy}
          </p>
        ) : (
          <LegFact fact={leg.fact} pick={leg} className="mt-1.5" />
        )}
        {leg.now === "waits" || leg.now === "gone" ? (
          // the parlay stays as it was given: what its match's reading says now goes beside it (IA-726)
          <p
            className="mt-1 text-caption leading-snug text-warning"
            data-testid="leg-reading-now"
            data-now={leg.now}
          >
            {t(`parlays.reading.${leg.now}`)}
          </p>
        ) : null}
        {/* the tap's own height counts as the row's foot */}
        <details className="group/w -mb-2.5">
          <summary className="inline-flex min-h-9 cursor-pointer list-none items-center gap-1 text-caption font-semibold text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:min-h-11 [&::-webkit-details-marker]:hidden">
            {t("parlays.why.title")}
            <ChevronDown
              aria-hidden
              className="h-3.5 w-3.5 transition-transform group-open/w:rotate-180"
            />
          </summary>
          <LegWhy why={leg.why} className="pb-1" />
        </details>
      </div>
    </li>
  );
}
