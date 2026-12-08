/**
 * PrediGol's daily or multi-day parlay as recorded: built once from the legs worth combining,
 * frozen, followed to the end (BUILDING -> READY -> ACTIVE -> WON / LOST / VOID /
 * PARTIAL_VOID). No record, a parlay still being looked for and a day without one each say
 * so plainly - never a padded parlay.
 *
 * `compact` is Home (one line per leg); `full` is the Parlays page.
 */
import { Link } from "@tanstack/react-router";
import { ChevronDown, Clock, ListX, Search } from "lucide-react";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatOdds, fmtPct, toNumber } from "@/lib/i18n/format";
import { countLegs } from "./model";
import { formatDate, formatKickoff, formatRelative, formatTime } from "@/lib/time";
import type { ParlayRecord, ParlayRecordLeg, RecordKind } from "@/lib/api/v1/types_records";
import { TeamLogo } from "@/components/football/Logos";
import { PARLAY_ICON, parlayTitle } from "@/product/parlays/parlayText";
import { LegFact } from "@/product/parlays/LegFact";
import { MultiDayProgress } from "@/product/parlays/MultiDayProgress";
import { LegNumber, LegPrice, LegRow } from "@/product/parlays/LegRow";
import { legLabel, viewOfRecord } from "@/product/parlays/legs";
import { EvaluationBadge, ParlayOutcomeBadge, RecordState, Units } from "./Badges";
import { CorrectionNote } from "./CorrectionNote";
import { dayRange, groupByDay } from "./parlayDays";

type Variant = "compact" | "full";

function CompactLeg({ leg, kind }: { leg: ParlayRecordLeg; kind: RecordKind }) {
  const m = leg.match;
  const view = viewOfRecord(leg);
  return (
    <li
      data-testid="parlay-leg"
      data-status={leg.status}
      className="flex flex-wrap items-start gap-x-3 gap-y-1.5 px-4 py-3 transition-colors hover:bg-elevated/40 sm:px-5 pointer-coarse:py-2"
    >
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(m.fixture_id) }}
        className="flex min-w-0 flex-1 basis-48 items-start gap-3 rounded-md focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:min-h-11"
      >
        <LegNumber n={leg.leg_no} />
        <div className="min-w-0 flex-1">
          {/* Second audit (Inicio): the selection, the match («A contra B») and the hour - a multi-day parlay already says the
              day over its legs, so a leg of it says the hour only. */}
          <div className="break-words text-title" data-testid="parlay-leg-selection">
            {legLabel(view)}
          </div>
          <div className="mt-0.5 flex min-w-0 items-start gap-1.5 text-caption text-muted-foreground">
            <span className="mt-px flex shrink-0 items-center gap-0.5">
              <TeamLogo src={m.home.logo_url} name={m.home.name} size={14} />
              <TeamLogo src={m.away.logo_url} name={m.away.name} size={14} />
            </span>
            <span className="min-w-0 break-words">
              {t("home.parlays.versus", { home: m.home.name, away: m.away.name })}
            </span>
          </div>
          <div className="numeric mt-0.5 text-caption text-muted-foreground" data-testid="leg-hour">
            {kind === "multiday" ? formatTime(m.kickoff_at) : formatKickoff(m.kickoff_at)}
          </div>
          <LegFact fact={leg.why} pick={leg} size="md" className="mt-1.5" />
        </div>
      </Link>
      {/* The state of the leg goes to the left of its price (second audit); on a phone, under the leg when there is no room
          beside it («En juego · 63' · 1–0» is wider than what a phone leaves next to the text, UX-100). */}
      <div className="ml-auto flex shrink-0 flex-wrap items-center justify-end gap-2">
        <RecordState status={leg.status} match={m} hidePending />
        <LegPrice leg={view} size="sm" />
      </div>
    </li>
  );
}

/** A parlay that has reached its end: its legs fold away (the summary already says how it ended). */
export function isSettled(status: string): boolean {
  return ["WON", "LOST", "VOID", "PARTIAL_VOID"].includes(status);
}

const STAT_LABEL = "text-label leading-tight text-subtle-foreground";
/** Under 26 rem a figure is a row - its name on the left in plain words, its value on the right (lámina L01, 390). */
const NARROW_ROW =
  "flex items-center justify-between gap-x-3 gap-y-1 border-t border-gold/15 pt-3 @[26rem]:block @[26rem]:border-0 @[26rem]:pt-0";
const NARROW_LABEL = `${STAT_LABEL} @max-[26rem]:font-sans @max-[26rem]:text-caption @max-[26rem]:font-normal @max-[26rem]:normal-case @max-[26rem]:tracking-normal @max-[26rem]:text-muted-foreground`;

function Summary({
  parlay,
  top = false,
  progress = false,
}: {
  parlay: ParlayRecord;
  top?: boolean;
  /** A multi-day parlay says how far it is (sheet L02). */
  progress?: boolean;
}) {
  const p = toNumber(parlay.p_all_low);
  const settled = isSettled(parlay.status);
  const legs = countLegs(parlay.legs);
  const standing = [
    legs.won > 0 ? t("records.parlay.legsWon", { count: legs.won }) : null,
    legs.lost > 0 ? t("records.parlay.legsLost", { count: legs.lost }) : null,
    legs.pending > 0 ? t("records.parlay.legsPending", { count: legs.pending }) : null,
    legs.void > 0 ? t("records.parlay.legsVoid", { count: legs.void }) : null,
  ].filter((x): x is string => x !== null);
  return (
    <div
      // the combined price as a tile set into the card (the system's sheet 4), not a band across it. AP-K02: the three
      // figures go by the card's own width, not the screen's: three columns from 26 rem, one under the other below it.
      className={cn(
        "mx-4 rounded-field border border-gold/30 bg-black/20 px-3.5 py-3.5 sm:mx-5",
        top ? "mb-3 mt-3" : "mb-4 mt-1",
      )}
      data-testid="parlay-summary"
    >
      <dl className="grid grid-cols-1 gap-x-4 gap-y-3 @[26rem]:grid-cols-3 @[26rem]:gap-y-1">
        <div>
          <dt className={STAT_LABEL}>{t("parlays.combinedOdds")}</dt>
          <dd
            className="numeric mt-1.5 text-[2.5rem] font-extrabold leading-none tracking-tight text-gold-strong"
            data-testid="parlay-combined-odds"
          >
            {formatOdds(parlay.combined_odds)}
          </dd>
        </div>
        {/* Lámina L01 at 390: under 26 rem the big price has its cell and the other two are label-and-value rows. */}
        <div className={NARROW_ROW}>
          <dt className={NARROW_LABEL} title={t("records.parlay.pAllLowHelp")}>
            {t("records.parlay.pAllLow")}
          </dt>
          <dd className="numeric text-lg font-semibold leading-none @[26rem]:mt-1.5">
            {fmtPct(p, p !== null && p < 0.01 ? 2 : 1)}
          </dd>
        </div>
        <div className={cn(NARROW_ROW, "flex-wrap")}>
          <dt className={NARROW_LABEL}>{t("records.labels.result")}</dt>
          <dd className="flex flex-wrap items-center gap-2 @[26rem]:mt-1.5">
            <ParlayOutcomeBadge status={parlay.status} progress={parlay.progress} />
            {settled ? <Units value={parlay.profit_units} className="text-sm" /> : null}
          </dd>
          {legs.pending < legs.total ? (
            <dd
              className="basis-full text-caption text-muted-foreground @[26rem]:mt-1"
              data-testid="parlay-legs-standing"
            >
              {standing.join(" · ")}
            </dd>
          ) : null}
        </div>
      </dl>
      {progress ? (
        <div className="mt-3 flex justify-end border-t border-gold/20 pt-3">
          <MultiDayProgress parlay={parlay} />
        </div>
      ) : null}
      {parlay.ready_at ? (
        <p className="mt-3 inline-flex items-center gap-1 text-caption text-muted-foreground">
          <Clock aria-hidden className="h-3 w-3" />
          {parlay.settled_at
            ? t("records.parlay.settledAt", { when: formatRelative(parlay.settled_at) })
            : t("records.parlay.builtAt", { when: formatRelative(parlay.ready_at) })}
        </p>
      ) : null}
      <CorrectionNote corrections={parlay.corrections} record="parlay" className="mt-3" />
    </div>
  );
}

/**
 * No parlay, honestly (plan UX, A9): why - nothing yet passes all the rules, or nothing that passes them grows together,
 * or the day ended without one - and what a parlay is. Never padded.
 */
function NoParlay({ state, min }: { state: "none" | "building" | "void"; min: number }) {
  const Icon = state === "building" ? Search : ListX;
  return (
    <div
      data-empty-state
      data-testid={`parlay-${state}`}
      className="flex flex-1 items-start gap-3 px-4 pb-5 pt-4 sm:px-5"
    >
      <span
        aria-hidden
        className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-gold/30 bg-gold-soft text-gold"
      >
        <Icon className="h-5 w-5" />
      </span>
      <div className="min-w-0 pt-0.5">
        <p className="font-display text-sm font-bold uppercase tracking-wider text-foreground">
          {t(`records.parlay.${state}.title`)}
        </p>
        <p className="mt-1 text-sm text-muted-foreground">
          {t(`records.parlay.${state}.body`, { min })}
        </p>
        <p className="mt-3 text-caption text-subtle-foreground">
          {t("parlays.empty.never")}{" "}
          <GlossaryTerm term="parlay">{t("parlays.empty.what")}</GlossaryTerm>
        </p>
      </div>
    </div>
  );
}

function scope(parlay: ParlayRecord | null, kind: RecordKind): string {
  if (parlay && parlay.legs.length > 0) {
    const count = t("parlays.legs", { count: parlay.legs.length });
    // A multi-day parlay says its span before anything else (plan de Inicio, 2.4).
    const span = kind === "multiday" ? dayRange(groupByDay(parlay.legs)) : null;
    return span ? `${count} · ${span}` : count;
  }
  const min = parlay?.min_legs ?? (kind === "daily" ? 2 : 3);
  const max = parlay?.max_legs ?? (kind === "daily" ? 5 : 7);
  return t("parlays.legsRange", { min, max });
}

/** The day a run of legs is played, over them, in a multi-day parlay. */
function DayHeading({ at, count }: { at: string; count: number }) {
  return (
    <li
      data-testid="parlay-day"
      className="flex items-center justify-between gap-2 bg-elevated/50 px-4 py-1.5 sm:px-5"
    >
      <h3 className="text-label text-subtle-foreground">{formatDate(at)}</h3>
      <span className="numeric text-caption text-subtle-foreground">
        {t("parlays.legs", { count })}
      </span>
    </li>
  );
}

/**
 * The selections of the Parlays page folded into a native disclosure (UX-252, decision C-04): the summary above says the
 * price, the joint probability and the result; each selection keeps its reason. Open while the parlay is still running or
 * waiting, folded once it ended. A multi-day parlay folds one disclosure per day.
 */
function Fold({
  title,
  count,
  open,
  testId,
  children,
}: {
  title: ReactNode;
  count: number;
  open: boolean;
  testId: string;
  children: ReactNode;
}) {
  return (
    <details open={open} data-testid={testId} className="group/fold border-t border-gold/20">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-2.5 hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:px-5 [&::-webkit-details-marker]:hidden">
        <span className="text-sm font-semibold">{title}</span>
        <span className="flex items-center gap-2">
          <span className="numeric text-caption text-subtle-foreground">
            {t("parlays.legs", { count })}
          </span>
          <ChevronDown
            aria-hidden
            className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open/fold:rotate-180"
          />
        </span>
      </summary>
      {children}
    </details>
  );
}

export function ParlayRecordCard({
  kind,
  parlay,
  evaluation = false,
  variant = "full",
  showTitle = true,
  className,
  footer,
}: {
  kind: RecordKind;
  parlay: ParlayRecord | null;
  evaluation?: boolean;
  variant?: Variant;
  showTitle?: boolean;
  className?: string | undefined;
  footer?: ReactNode;
}) {
  const built = parlay !== null && parlay.legs.length > 0;
  const state: "none" | "building" | "void" =
    parlay === null ? "none" : parlay.status === "BUILDING" ? "building" : "void";
  const title = parlayTitle(kind);
  const Icon = PARLAY_ICON[kind];
  return (
    <article
      aria-label={title}
      data-testid={`parlay-record-${kind}`}
      data-guide="parlays-official"
      data-status={parlay?.status ?? "NONE"}
      className={cn(
        // «Noche de partido» (plan maestro UX/UI 2026, PR-13): a parlay PrediGol built, on the gold card
        "@container flex flex-col overflow-hidden rounded-feature",
        // an evaluation record is never dressed as PrediGol's recommendation (auditoría correctiva, regla 7)
        built && !evaluation
          ? "surface-gold hairline-gold"
          : built
            ? "card-surface"
            : "border border-gold/25 bg-gradient-to-b from-gold-soft/50 to-card",
        className,
      )}
    >
      <header className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2 px-4 pt-4 sm:px-5">
        <div className="min-w-0">
          {showTitle ? (
            <h2 className="flex items-center gap-2 font-display text-lg font-semibold tracking-tight">
              <Icon aria-hidden className="h-5 w-5 shrink-0 text-gold" />
              <span className="truncate">{title}</span>
            </h2>
          ) : null}
          <p
            className={showTitle ? "mt-0.5 text-xs text-muted-foreground" : "text-label text-gold"}
          >
            {scope(parlay, kind)}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {evaluation ? <EvaluationBadge /> : null}
        </div>
      </header>
      {built ? (
        variant === "full" ? (
          kind === "multiday" ? (
            <>
              <Summary parlay={parlay} top progress />
              {groupByDay(parlay.legs).map((group) => (
                <Fold
                  key={`day-${group.day}`}
                  testId="parlay-day"
                  title={<h3>{formatDate(group.at)}</h3>}
                  count={group.legs.length}
                  open
                >
                  <ol
                    aria-label={t("parlays.legsList")}
                    className="divide-y divide-gold/20 border-t border-gold/20"
                  >
                    {group.legs.map((leg) => (
                      <LegRow
                        key={leg.leg_no}
                        leg={viewOfRecord(leg)}
                        status={leg.status}
                        state={<RecordState status={leg.status} match={leg.match} />}
                      />
                    ))}
                  </ol>
                </Fold>
              ))}
            </>
          ) : (
            // The day's parlay as the sheet L01 draws it: its selections, each with the reason it is there and how it stands,
            // always in view (they are what a reader came for, and a lost leg is never folded away), then the combined price,
            // the joint probability and the result.
            <>
              <ol
                aria-label={t("parlays.legsList")}
                data-testid="parlay-legs"
                className="mt-3 divide-y divide-gold/20 border-t border-gold/20"
              >
                {parlay.legs.map((leg) => (
                  <LegRow
                    key={leg.leg_no}
                    leg={viewOfRecord(leg)}
                    status={leg.status}
                    state={<RecordState status={leg.status} match={leg.match} />}
                  />
                ))}
              </ol>
              <Summary parlay={parlay} top />
            </>
          )
        ) : (
          <>
            <ol
              aria-label={t("parlays.legsList")}
              className="mt-3 flex-1 divide-y divide-gold/20 border-t border-gold/20"
            >
              {(kind === "multiday"
                ? groupByDay(parlay.legs)
                : [{ day: "", at: "", legs: parlay.legs }]
              ).flatMap((group) => [
                kind === "multiday" ? (
                  <DayHeading key={`day-${group.day}`} at={group.at} count={group.legs.length} />
                ) : null,
                ...group.legs.map((leg) => <CompactLeg key={leg.leg_no} leg={leg} kind={kind} />),
              ])}
            </ol>
            <Summary parlay={parlay} />
          </>
        )
      ) : (
        <NoParlay state={state} min={parlay?.min_legs ?? (kind === "daily" ? 2 : 3)} />
      )}
      {footer}
    </article>
  );
}
