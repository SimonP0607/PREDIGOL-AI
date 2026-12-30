/**
 * A parlay in a line (Mis picks, UX-512; the earlier ones of PrediGol, UX-513): its name, how it ended and how many it got right, its odds and
 * its units; its selections - each opens its match (UX-490) -, one tap away.
 */
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import type { ResultCorrection, UserParlayLeg } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { selectionLabel } from "@/product/shared/markets";
import { Units } from "../Badges";
import { CorrectionNote } from "../CorrectionNote";
import { LegMarket } from "../LegMarket";
import { RESULT_TERM, type ParlayOutcome } from "../model";
import { legEnd, LegBars } from "../parlayHistory";
import { MatchLine, MatchSides, MatchWhen } from "./MatchBits";
import { ResultMark } from "./ResultMark";
import { hitText } from "./parlayText";

/** A selection of a parlay, the reader's or PrediGol's. */
type Leg = Pick<
  UserParlayLeg,
  "leg_no" | "match" | "market_key" | "selection" | "line" | "odds" | "status"
>;

/** A parlay that is over, by how it ended. */
export const OUTCOME = {
  WON: "won",
  PARTIAL_VOID: "won",
  LOST: "lost",
  VOID: "void",
} as const;

const TONE: Record<ParlayOutcome, string> = {
  won: "text-positive",
  lost: "text-negative",
  void: "text-muted-foreground",
  playing: "text-primary",
  winning: "text-primary",
  scheduled: "text-foreground",
  building: "text-foreground",
};

function LegRow({ leg }: { leg: Leg }) {
  const m = leg.match;
  return (
    <li data-testid="my-parlay-leg">
      {/* the whole selection opens its match; once settled, how it ended (UX-490) */}
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(m.fixture_id) }}
        {...(leg.status !== "PENDING" ? { hash: "postmatch" } : {})}
        data-testid="my-parlay-match"
        className="group/match flex items-start gap-3 px-4 py-2.5 hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:px-5"
      >
        <ResultMark status={leg.status} n={leg.leg_no} testId="my-parlay-leg-mark" />
        <span className="min-w-0 flex-1">
          <span
            className={cn(
              "block break-words text-sm font-semibold leading-snug",
              legEnd(leg.status) === "back" && "text-muted-foreground",
            )}
          >
            {selectionLabel({
              market_key: leg.market_key,
              selection: leg.selection,
              line: leg.line,
              home: m.home.name,
              away: m.away.name,
            })}
          </span>
          <LegMarket market={leg.market_key} />
          <MatchLine>
            <MatchSides match={m} status={leg.status} />
          </MatchLine>
        </span>
        <span className="max-w-24 shrink-0 text-right">
          <span className="numeric block text-sm font-semibold leading-snug text-gold-strong">
            {formatOdds(leg.odds)}
          </span>
          {leg.status === "PENDING" ? (
            <MatchWhen match={m} />
          ) : RESULT_TERM[leg.status] ? (
            <span className="block text-caption text-muted-foreground">
              {t(`records.status.${leg.status}`)}
            </span>
          ) : null}
        </span>
      </Link>
    </li>
  );
}

/** The selections of a parlay, one under the other. */
export function ParlayLegs({ legs }: { legs: readonly Leg[] }) {
  return (
    <ol className="divide-y divide-border/60">
      {legs.map((leg) => (
        <LegRow key={leg.leg_no} leg={leg} />
      ))}
    </ol>
  );
}

export function ParlayLine({
  name,
  outcome,
  parlay,
  testId,
  id,
  named = false,
}: {
  /** Its place in the page's address (`anchor.ts`). */
  id?: string | undefined;
  /** The address names it: it arrives open. */
  named?: boolean | undefined;
  name: string;
  outcome: ParlayOutcome;
  parlay: {
    status: string;
    combined_odds: string | null;
    profit_units: string | null;
    corrections?: readonly ResultCorrection[] | null | undefined;
    legs: readonly Leg[];
  };
  testId: string;
}) {
  return (
    <details
      id={id}
      open={named || undefined}
      className="group/p scroll-mt-[calc(var(--app-sticky-top,4rem)+1rem)]"
      data-testid={testId}
      data-status={parlay.status}
    >
      <summary className="flex min-h-14 cursor-pointer list-none items-start gap-3 px-4 py-3 hover:bg-elevated focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:px-5 [&::-webkit-details-marker]:hidden">
        <span className="min-w-0 flex-1">
          <span
            className="block break-words text-sm font-semibold leading-snug"
            data-testid={`${testId}-name`}
          >
            {name}
          </span>
          <span className="mt-0.5 block text-caption text-muted-foreground">
            <b className={TONE[outcome]} data-testid="parlay-status" data-status={parlay.status}>
              {t(`records.outcome.${outcome}`)}
            </b>
            {"\u00a0· "}
            {hitText(parlay)}
          </span>
          <LegBars parlay={parlay} className="mt-1.5" />
        </span>
        <span className="shrink-0 text-right">
          <span className="numeric block text-sm font-semibold leading-snug">
            {formatOdds(parlay.combined_odds)}
          </span>
          {parlay.profit_units === null ? null : (
            <Units value={parlay.profit_units} className="block text-caption" />
          )}
        </span>
        <ChevronDown
          aria-hidden
          className="mt-0.5 h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/p:rotate-180"
        />
      </summary>
      <div className="border-t border-border/60 bg-elevated/30">
        <ParlayLegs legs={parlay.legs} />
      </div>
      <CorrectionNote
        corrections={parlay.corrections}
        record="parlay"
        className="border-t border-border/60 px-4 py-2.5 sm:px-5"
      />
    </details>
  );
}
