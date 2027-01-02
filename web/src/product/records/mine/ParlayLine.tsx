/**
 * A parlay in a line (Mis picks, UX-512; the earlier ones of PrediGol, UX-513): its name, how it ended and how many it got right, its odds and
 * its units; its selections - each opens its match (UX-490) -, one tap away.
 */
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import type { ParlayTogether, ResultCorrection, UserParlayLeg } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { selectionLabel } from "@/product/shared/markets";
import { Units } from "../Badges";
import { CorrectionNote } from "../CorrectionNote";
import { JointOdds } from "../JointOdds";
import { LegMarket } from "../LegMarket";
import { byMatch, RESULT_TERM, type ParlayOutcome } from "../model";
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

/** What was chosen, with its market when its words do not say it. */
function Chosen({ leg }: { leg: Leg }) {
  return (
    <>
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
          home: leg.match.home.name,
          away: leg.match.away.name,
        })}
      </span>
      <LegMarket market={leg.market_key} />
    </>
  );
}

/** The odds it was taken at and, once decided in a way of its own, how: «Devuelta», «Media ganada». */
function TakenAt({ leg }: { leg: Leg }) {
  return (
    <>
      <span className="numeric block text-sm font-semibold leading-snug text-gold-strong">
        {formatOdds(leg.odds)}
      </span>
      {leg.status !== "PENDING" && RESULT_TERM[leg.status] ? (
        <span className="block text-caption text-muted-foreground">
          {t(`records.status.${leg.status}`)}
        </span>
      ) : null}
    </>
  );
}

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
          <Chosen leg={leg} />
          <MatchLine>
            <MatchSides match={m} status={leg.status} />
          </MatchLine>
        </span>
        <span className="max-w-24 shrink-0 text-right">
          <TakenAt leg={leg} />
          {leg.status === "PENDING" ? <MatchWhen match={m} /> : null}
        </span>
      </Link>
    </li>
  );
}

/**
 * Two or more of one match (UX-650): its name and how it stands said once - and there is where it opens -, what was chosen in it, and what
 * they paid together as the one bet they were when it was saved. One given back changes that, and then it is not said.
 */
function SameMatch({ legs, joint }: { legs: readonly Leg[]; joint: ParlayTogether | undefined }) {
  const open = legs.find((l) => l.status === "PENDING");
  const { match: m, status } = open ?? legs[0]!;
  return (
    <li data-testid="my-parlay-same-match" className="px-4 py-2.5 sm:px-5">
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(m.fixture_id) }}
        {...(open ? {} : { hash: "postmatch" })}
        data-testid="my-parlay-match"
        className="group/match flex items-start justify-between gap-3 rounded-md focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        <span className="min-w-0 flex-1">
          <MatchLine>
            <MatchSides match={m} status={status} />
          </MatchLine>
        </span>
        {open ? (
          <span className="max-w-24 shrink-0 text-right">
            <MatchWhen match={m} />
          </span>
        ) : null}
      </Link>
      <div className="mt-1.5 border-l-2 border-gold/50 pl-3">
        <ol className="space-y-2">
          {legs.map((leg) => (
            <li key={leg.leg_no} data-testid="my-parlay-leg" className="flex items-start gap-3">
              <ResultMark status={leg.status} n={leg.leg_no} testId="my-parlay-leg-mark" />
              <span className="min-w-0 flex-1">
                <Chosen leg={leg} />
              </span>
              <span className="max-w-24 shrink-0 text-right">
                <TakenAt leg={leg} />
              </span>
            </li>
          ))}
        </ol>
        {legs.some((l) => legEnd(l.status) === "back") ? null : (
          <JointOdds of={joint} className="mt-2" />
        )}
      </div>
    </li>
  );
}

/** The selections of a parlay, one under the other; those of one match, under its name. */
export function ParlayLegs({
  legs,
  together,
}: {
  legs: readonly Leg[];
  together?: readonly ParlayTogether[] | undefined;
}) {
  return (
    <ol className="divide-y divide-border/60">
      {byMatch(
        legs,
        (l) => l.match.fixture_id,
        (l) => l.leg_no,
      ).map(({ match, legs: of }) =>
        of.length === 1 ? (
          <LegRow key={match} leg={of[0]!.leg} />
        ) : (
          <SameMatch
            key={match}
            legs={of.map((x) => x.leg)}
            joint={together?.find((g) => g.legs.includes(of[0]!.n))}
          />
        ),
      )}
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
    together?: readonly ParlayTogether[] | undefined;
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
        <ParlayLegs legs={parlay.legs} together={parlay.together} />
      </div>
      <CorrectionNote
        corrections={parlay.corrections}
        record="parlay"
        className="border-t border-border/60 px-4 py-2.5 sm:px-5"
      />
    </details>
  );
}
