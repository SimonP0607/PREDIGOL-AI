/**
 * What «Mi parlay» holds: the selections the user added and what the parlay adds up to - worked out at once on this
 * device, then refined by the server's deterministic check (POST /me/parlays/validate: rules and arithmetic) - and saving
 * it as a parlay of their own. Its sheet is SlipSheet.tsx, which brings this when it is needed (UX-367).
 *
 * Since UX-513 it says what the figures mean and not only the figures: of every hundred parlays like this, how many would be right, and
 * what they leave in the long run. A row reads as the ones of Mis picks: what was chosen and its match, the odds and the hour.
 *
 * The AI never analyses a user's own parlay: nothing here calls an AI endpoint.
 */
import { useMemo, type ReactNode } from "react";
import { Link, useNavigate } from "@tanstack/react-router";
import { useIsMutating, useMutation } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bookmark,
  CalendarDays,
  ChevronRight,
  Layers,
  Target,
  Trash2,
  TrendingUp,
  Undo2,
  X,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import { toast } from "@/lib/toast";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { DASH, fmtInt, formatOdds, fmtPct, toNumber } from "@/lib/i18n/format";
import { formatDate, formatRelative, formatTime, relativeDay } from "@/lib/time";
import { v1 } from "@/lib/api/v1/client";
import type { ParlayTogether, ParlayValidation, ValidationIssue } from "@/lib/api/v1/types_records";
import { ExplainButton } from "@/product/explain/ExplainSheet";
import { ParlayAtMine } from "@/product/houses/ParlayAtMine";
import { keepable } from "@/product/odds/parlay";
import { errorMessage } from "@/product/shared/States";
import { marketName, selectionLabel } from "@/product/shared/markets";
import { hundredsText, RiskPill } from "./chance";
import { useRefreshMine } from "./hooks";
import { JointOdds } from "./JointOdds";
import { KeepOne } from "./KeepOne";
import {
  MAX_SLIP_LEGS,
  MIN_SLIP_LEGS,
  byMatch,
  hasStarted,
  selectionKey,
  slipEstimate,
  savedBody,
  slipOdds,
  toProbability,
  type SlipEstimate,
  type SlipLeg,
} from "./model";
import { clashes, issueText, numbers, useSlipCheck } from "./slipCheck";
import { useSlip } from "./slipContext";
import { track } from "@/lib/track";

/** The user's parlays in "Mis picks". */
const HISTORY_HASH = "my-parlays";
const SAVING = ["v1", "me", "parlays", "create"];

type ServerLeg = ParlayValidation["legs"][number];

/** What the figures above already say: which selections go together, and how unlikely all of them are. */
const SAID: ReadonlySet<string> = new Set(["shared_team", "same_competition_day", "very_unlikely"]);

/** What the selections of one match pay together, which is not what multiplying them says (IA-726). */
function oneBetText(of: ParlayTogether): string {
  const legs = numbers(of.legs);
  const apart = of.measured ? "" : ` ${t("records.slip.together.unmeasured")}`;
  if (of.odds === null) return t("records.slip.together.oneBet", { legs }) + apart;
  const odds = formatOdds(of.odds);
  const multiplied = formatOdds(of.multiplied_odds);
  if (of.sold_by !== null)
    return t("records.slip.together.sold", { legs, odds, multiplied, house: of.sold_by }) + apart;
  return (
    t(odds === multiplied ? "records.slip.together.same" : "records.slip.together.about", {
      legs,
      odds,
      multiplied,
    }) + apart
  );
}

/** Whether some selections depend on others, naming them once the server has: null while nobody knows. */
function togetherText(
  dep: SlipEstimate["dependency"],
  validation: ParlayValidation | null,
  waiting: boolean,
): string | null {
  const named = (validation?.together ?? []).map(oneBetText);
  for (const w of validation?.warnings ?? []) {
    if (w.code === "shared_team")
      named.push(t("records.slip.together.sharedTeam", { legs: numbers([w.with, w.leg]) }));
    else if (w.code === "same_competition_day" && w.significant)
      named.push(t("records.slip.together.sameDay", { legs: numbers(w.legs ?? []) }));
  }
  if (named.length > 0) return named.join(" ");
  if (!dep) return waiting ? t("records.slip.together.pending") : null;
  if (dep.level === "low") return t("records.slip.together.low");
  return t(
    dep.reasons.includes("shared_team")
      ? "records.slip.together.team"
      : "records.slip.together.some",
  );
}

/** A probability with the digits it needs: 54,3 % · 0,42 % · < 0,01 %. */
function fmtProbability(p: number | null): string {
  if (p === null) return DASH;
  if (p < 0.0001) return `< ${fmtPct(0.0001, 2)}`;
  return fmtPct(p, p < 0.01 ? 2 : 1);
}

/** A selection as the sheet shows it: with the newest price the server gave, and PrediGol's probability. */
interface Shown {
  leg: SlipLeg;
  price: string | null;
  probability: number | null;
}

const matchOf = (leg: SlipLeg) => `${leg.home} – ${leg.away}`;

/** The match of a selection, which opens it. */
function MatchLink({ leg, onLeave }: { leg: SlipLeg; onLeave: () => void }) {
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(leg.fixture_id) }}
      onClick={onLeave}
      data-testid="slip-open-match"
      className="tap-y relative block w-fit max-w-full break-words rounded-md text-caption text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
    >
      <span data-testid="slip-leg-match">{matchOf(leg)}</span>
      <span className="whitespace-nowrap">
        {"\u2060"}
        <ChevronRight aria-hidden className="ml-1 inline h-3.5 w-3.5 align-[-0.1875rem]" />
      </span>
    </Link>
  );
}

/** When it starts, with its day over it unless it is today; or that it already has. */
function LegWhen({ leg }: { leg: SlipLeg }) {
  const rel = relativeDay(leg.kickoff_at);
  return (
    <span className="numeric block text-caption text-muted-foreground">
      {hasStarted(leg) ? (
        <span className="font-medium text-negative">{t("records.slip.begun")}</span>
      ) : (
        <>
          {rel === "today" ? null : (
            <span className="block whitespace-nowrap">
              {rel ? t(`common.day.${rel}`) : formatDate(leg.kickoff_at)}{" "}
            </span>
          )}
          <span className="whitespace-nowrap">{formatTime(leg.kickoff_at)}</span>
        </>
      )}
    </span>
  );
}

function LegRow({
  shown: { leg, price, probability },
  n,
  inMatch = false,
  onRemove,
  onLeave,
}: {
  shown: Shown;
  n: number;
  /** Under its match with others of it: the match and its hour are already said. */
  inMatch?: boolean;
  onRemove: () => void;
  onLeave: () => void;
}) {
  const selection =
    leg.label ??
    selectionLabel({
      market_key: leg.market_key,
      selection: leg.selection,
      line: leg.line,
      home: leg.home,
      away: leg.away,
    });
  return (
    <li
      className={cn("flex items-start gap-3", inMatch ? "py-2" : "py-3")}
      data-testid="slip-leg"
      data-fixture-id={leg.fixture_id}
    >
      <span
        aria-hidden
        className="numeric mt-px flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-border-strong text-micro font-semibold text-muted-foreground"
      >
        {n}
      </span>
      <div className="min-w-0 flex-1">
        <p
          className="break-words text-sm font-semibold leading-snug"
          data-testid="slip-leg-selection"
        >
          {/* a market of the catalogue says its name too: «Córners · Más de 9,5» */}
          {leg.market_label ? `${leg.market_label} · ${selection}` : selection}
        </p>
        {inMatch ? null : <MatchLink leg={leg} onLeave={onLeave} />}
        <p
          className="mt-0.5 text-caption text-subtle-foreground"
          data-testid="slip-leg-probability"
        >
          {probability === null
            ? t("records.slip.legNone")
            : t("records.slip.legGives", { p: fmtPct(probability, 0) })}
        </p>
      </div>
      <div className="max-w-24 shrink-0 text-right">
        <span
          className={cn(
            "numeric block text-sm font-semibold leading-snug",
            price ? "text-gold-strong" : "text-subtle-foreground",
          )}
          data-testid="slip-leg-price"
        >
          {price ? formatOdds(price) : t("records.slip.noPrice")}
        </span>
        {inMatch ? null : <LegWhen leg={leg} />}
      </div>
      <button
        type="button"
        onClick={onRemove}
        title={t("records.slip.remove")}
        aria-label={t("records.slip.removeLeg", { selection, match: matchOf(leg) })}
        data-testid="slip-remove"
        className="tap relative -mr-2 -mt-1.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:h-10 pointer-coarse:w-10"
      >
        <X aria-hidden className="h-4 w-4" />
      </button>
    </li>
  );
}

/** Two or more of one match (UX-650): its name and its hour said once, what was chosen in it, and what they pay as the one bet they are. */
function MatchGroup({
  legs,
  joint,
  waiting,
  clash,
  onRemove,
  onLeave,
}: {
  legs: ReadonlyArray<{ leg: Shown; n: number }>;
  joint: ParlayTogether | undefined;
  waiting: boolean;
  /** Two that cannot go together: said here, where they are, and there is no price for the whole. */
  clash: readonly ValidationIssue[];
  onRemove: (key: string) => void;
  onLeave: () => void;
}) {
  const first = legs[0]!.leg.leg;
  return (
    <li className="py-3" data-testid="slip-same-match" data-fixture-id={first.fixture_id}>
      <div className="flex items-start justify-between gap-3">
        <MatchLink leg={first} onLeave={onLeave} />
        <span className="shrink-0 text-right">
          <LegWhen leg={first} />
        </span>
      </div>
      <div className="mt-1 border-l-2 border-gold/50 pl-3">
        <ol>
          {legs.map(({ leg, n }) => (
            <LegRow
              key={leg.leg.key}
              shown={leg}
              n={n}
              inMatch
              onRemove={() => onRemove(leg.leg.key)}
              onLeave={onLeave}
            />
          ))}
        </ol>
        {clash.length > 0 ? (
          <IssueList>
            {clash.map((e, i) => (
              <IssueLine key={i} kind="error" issue={e} />
            ))}
          </IssueList>
        ) : (
          <JointOdds of={joint} waiting={waiting} className="pb-0.5 pt-1" />
        )}
      </div>
    </li>
  );
}

/** A figure of the summary: its value, or "calculando…" while the server works it out. */
function Value({
  pending,
  className,
  testId,
  source,
  children,
}: {
  pending: boolean;
  className?: string | undefined;
  testId?: string | undefined;
  source?: string | undefined;
  children: ReactNode;
}) {
  return (
    <span
      data-testid={testId}
      data-source={source}
      className={
        pending ? "text-sm italic text-muted-foreground" : cn("numeric font-semibold", className)
      }
    >
      {pending ? t("records.slip.sum.calculating") : children}
    </span>
  );
}

/** «A la larga, por cada 100 apostados perderían 12.» */
function longRunText(ev: number): string {
  const n = Math.round(Math.abs(ev) * 100);
  if (n === 0) return t("records.slip.sum.even");
  return t(`records.slip.sum.${ev > 0 ? "gain" : "loss"}`, { n: fmtInt(n) });
}

/**
 * What the parlay adds up to, by numbers already known: the total odds; how likely it is that all of them are right, by PrediGol -
 * adjusted by the server for the legs that depend on each other, never a blind product of them - and by the bookmakers; and, in words,
 * what that means.
 */
function Summary({
  legs,
  total,
  estimate,
  validation,
  waiting,
}: {
  legs: number;
  total: number | null;
  estimate: SlipEstimate;
  validation: ParlayValidation | null;
  waiting: boolean;
}) {
  const p = estimate.probability;
  const dep = estimate.dependency;
  const fair = toProbability(validation?.fair_probability);
  const ev = toNumber(validation?.expected_value);
  const risk = validation?.risk ?? null;
  // the server uses the market's probability for a selection PrediGol has no figure of its own for: it is said
  const mixed = (validation?.legs ?? []).some((l) => toProbability(l.p_model) === null);
  const known = p?.value ?? fair;
  const together = legs >= MIN_SLIP_LEGS ? togetherText(dep, validation, waiting) : null;
  return (
    <section
      aria-labelledby="slip-summary-title"
      aria-busy={waiting}
      data-testid="slip-summary"
      className="gold-ring space-y-3 rounded-xl border bg-card p-4"
    >
      <h3 id="slip-summary-title" className="sr-only">
        {t("records.slip.sum.title")}
      </h3>
      <dl className="space-y-3" data-testid="slip-measures">
        <div
          className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1"
          data-testid="slip-combined"
        >
          <dt className="text-sm font-semibold">{t("records.slip.total")}</dt>
          <dd className="ml-auto text-right">
            {total !== null ? (
              <span
                className="numeric font-display text-2xl font-bold leading-none text-gold-strong"
                data-testid="slip-combined-odds"
              >
                {formatOdds(total)}
              </span>
            ) : (
              <span className="text-xs text-muted-foreground" data-testid="slip-combined-odds">
                {t(waiting ? "records.slip.sum.calculating" : "records.slip.noTotal")}
              </span>
            )}
          </dd>
        </div>
        <div className="border-t border-border/60 pt-3">
          <dt className="text-sm font-semibold">{t("records.slip.sum.all")}</dt>
          <dd className="mt-1.5 flex flex-wrap items-baseline gap-x-5 gap-y-1">
            <span className="inline-flex items-baseline gap-1.5">
              <Value
                pending={p === null && waiting}
                testId="slip-estimated-probability"
                source={p ? p.source : waiting ? "pending" : "none"}
                className="text-lg"
              >
                {fmtProbability(p ? p.value : null)}
              </Value>
              <span className="text-caption text-muted-foreground">
                {t("records.slip.sum.ours")}
              </span>
            </span>
            <span className="inline-flex items-baseline gap-1.5">
              <Value pending={waiting} testId="slip-fair-probability" className="text-lg">
                {fmtProbability(fair)}
              </Value>
              <span className="text-caption text-muted-foreground">
                {t("records.slip.sum.market")}
              </span>
            </span>
          </dd>
        </div>
      </dl>
      {waiting ? (
        <p className="text-caption text-subtle-foreground" data-testid="slip-first">
          {t("records.slip.sum.first")}
        </p>
      ) : known !== null ? (
        <div className="space-y-2">
          {risk ? <RiskPill risk={risk} testId="slip-risk" /> : null}
          <p className="text-sm text-muted-foreground" data-testid="slip-means">
            {hundredsText(known)}
            {ev === null ? null : <span data-testid="slip-ev"> {longRunText(ev)}</span>}
          </p>
          {mixed && p ? (
            <p className="text-caption text-subtle-foreground">{t("records.slip.sum.mixed")}</p>
          ) : null}
        </div>
      ) : validation ? (
        <p className="text-caption text-muted-foreground">{t("records.slip.sum.none")}</p>
      ) : null}
      {together ? (
        <p
          className={cn(
            "flex items-start gap-2 border-t border-border/60 pt-3 text-caption",
            dep && dep.level !== "low" ? "text-warning" : "text-muted-foreground",
          )}
          data-testid="slip-dependency"
          data-level={dep ? dep.level : waiting ? "pending" : "unknown"}
          data-source={dep?.source}
        >
          {dep && dep.level !== "low" ? (
            <AlertTriangle aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          ) : null}
          <span className="min-w-0">{together}</span>
        </p>
      ) : null}
    </section>
  );
}

/** What is wrong with a selection, and what is missing; what the figures already say is not said again. */
function IssueList({ children }: { children: ReactNode }) {
  return (
    <ul className="space-y-1.5" data-testid="slip-issues">
      {children}
    </ul>
  );
}

function IssueLine({ kind, issue }: { kind: "error" | "warning"; issue: ValidationIssue }) {
  const Icon = kind === "error" ? XCircle : AlertTriangle;
  return (
    <li
      data-testid={`slip-${kind}`}
      className={cn(
        "flex items-start gap-2 rounded-md px-2.5 py-1.5 text-xs",
        kind === "error" ? "bg-negative-soft text-negative" : "bg-warning-soft text-warning",
      )}
    >
      <Icon aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <span className="min-w-0 break-words">{issueText(kind, issue)}</span>
    </li>
  );
}

/** What is wrong with the parlay as a whole, or with one selection; two of one match that clash are said beside them. */
function Issues({ validation }: { validation: ParlayValidation }) {
  const clash = clashes(validation);
  const errors = validation.errors.filter((e) => !clash.includes(e));
  const warnings = validation.warnings.filter((w) => !SAID.has(w.code));
  if (errors.length === 0 && warnings.length === 0) return null;
  return (
    <IssueList>
      {errors.map((e, i) => (
        <IssueLine key={`e${i}`} kind="error" issue={e} />
      ))}
      {warnings.map((w, i) => (
        <IssueLine key={`w${i}`} kind="warning" issue={w} />
      ))}
    </IssueList>
  );
}

const SOURCES: ReadonlyArray<{
  to: "/picks" | "/odds" | "/matches";
  nav: string;
  what: string;
  icon: LucideIcon;
}> = [
  { to: "/odds", nav: "nav.odds", what: "records.slip.guide.odds", icon: TrendingUp },
  { to: "/matches", nav: "nav.matches", what: "records.slip.guide.match", icon: CalendarDays },
  { to: "/picks", nav: "nav.picks", what: "records.slip.guide.picks", icon: Target },
];

/** Nothing in the slip yet: how it is filled, from where, and its three rules. */
function EmptySlip({ onLeave }: { onLeave: () => void }) {
  return (
    <div className="space-y-5 py-6" data-empty-state data-testid="slip-empty">
      <div className="text-center">
        <span
          aria-hidden
          className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-gold/40 bg-gold-soft text-gold-strong"
        >
          <Layers className="h-5 w-5" />
        </span>
        <p className="mt-3 font-display text-base font-semibold">{t("records.slip.empty")}</p>
        <p className="mt-1 text-sm text-muted-foreground">{t("records.slip.guide.how")}</p>
      </div>
      <ul className="space-y-2">
        {SOURCES.map(({ to, nav, what, icon: Icon }) => (
          <li key={to}>
            <Link
              to={to}
              onClick={onLeave}
              data-testid="slip-source"
              className="flex items-center gap-3 rounded-lg border border-border bg-card px-3 py-2.5 transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <Icon aria-hidden className="h-4 w-4 shrink-0 text-gold" />
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold">{t(nav)}</span>
                <span className="block break-words text-caption text-muted-foreground">
                  {t(what)}
                </span>
              </span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </Link>
          </li>
        ))}
      </ul>
      <p className="text-caption text-subtle-foreground">
        {t("records.slip.guide.rules", { min: MIN_SLIP_LEGS, max: MAX_SLIP_LEGS })}
      </p>
    </div>
  );
}

/**
 * The legs just taken out, offered back while the slip is open (plan UX, A1, defect F53): five seconds, then the
 * offer goes. The region is always there so a screen reader hears the offer when it appears.
 */
function UndoBar() {
  const slip = useSlip();
  return (
    <div role="status" aria-live="polite" data-testid="slip-undo-region">
      {slip.undo ? (
        <div
          className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-border-strong bg-elevated px-3 py-1.5 text-sm"
          data-testid="slip-undo"
        >
          <span className="min-w-0">
            {t(
              slip.undo.effect === "cleared"
                ? "records.slip.undoCleared"
                : "records.slip.undoRemoved",
            )}
          </span>
          <button
            type="button"
            onClick={slip.restore}
            data-testid="slip-undo-button"
            className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full px-3 font-semibold text-primary transition-colors hover:bg-card focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:h-11"
          >
            <Undo2 aria-hidden className="h-4 w-4" />
            {t("records.slip.undo")}
          </button>
        </div>
      ) : null}
    </div>
  );
}

// under 310 px (a phone with large letters) the icon gives its room to the words: «Ver historial» was cut
const SECONDARY =
  "inline-flex h-10 min-w-0 items-center pointer-coarse:h-11 justify-center gap-1.5 rounded-full border border-border-strong px-3 max-[309px]:px-2 max-[309px]:[&_svg]:hidden text-sm font-medium text-muted-foreground transition-colors hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/** What the sheet holds, under its title. The name being written is the frame's, which stays when the sheet is closed. */
export function SlipContents({ name, onName }: { name: string; onName: (name: string) => void }) {
  const slip = useSlip();
  const refresh = useRefreshMine();
  const navigate = useNavigate();
  const legs = slip.legs;
  const leave = () => slip.setOpen(false);

  // The server checks the legs once they stop changing; until it answers, the client's figures stand.
  const { body, check, latest, validation, failed } = useSlipCheck(legs, slip.open);
  const waiting = legs.length > 0 && validation === null && !failed;

  const serverLegs = useMemo(() => {
    const byKey = new Map<string, ServerLeg>();
    for (const l of latest?.legs ?? []) byKey.set(selectionKey(l), l);
    return byKey;
  }, [latest]);
  const shown = legs.map((leg) => {
    const server = serverLegs.get(leg.key);
    return {
      leg,
      price: server?.odds ?? leg.odds,
      // PrediGol's probability: the one it carried when added, else the server's.
      probability: toProbability(leg.p_model) ?? toProbability(server?.p_model),
    };
  });
  const estimate = slipEstimate(
    shown.map(({ leg, probability }) => ({
      fixture_id: leg.fixture_id,
      home: leg.home,
      away: leg.away,
      p_model: probability,
    })),
    validation,
    failed,
  );
  // When the prices were captured, said once for all of them: the oldest the server gave.
  const readAt =
    [...serverLegs.values()]
      .map((l) => (l.odds ? l.odds_captured_at : null))
      .filter((x): x is string => Boolean(x))
      .sort()[0] ?? null;
  const total = validation
    ? toNumber(validation.combined_odds)
    : slipOdds(shown.map(({ leg, price }) => ({ ...leg, odds: price })));

  const create = useMutation({
    mutationKey: SAVING,
    mutationFn: () =>
      v1.createParlay({ name: name.trim() || null, legs: savedBody(legs, serverLegs) }),
    onSuccess: () => {
      track("parlay_created", { legs: Math.min(Math.max(legs.length, 1), 30) });
      toast.success(t("records.toast.parlaySaved"), {
        action: {
          label: t("records.slip.history"),
          onClick: () => void navigate({ to: "/my-picks", hash: HISTORY_HASH }),
        },
      });
      slip.clear(true);
      onName("");
      slip.setOpen(false);
      void refresh();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  // also a parlay being saved since before the sheet was closed and opened again: never saved twice
  const saving = useIsMutating({ mutationKey: SAVING }) > 0;
  const missing = Math.max(0, MIN_SLIP_LEGS - legs.length);
  const canSave =
    legs.length >= MIN_SLIP_LEGS && validation?.ok === true && !check.isFetching && !saving;
  const empty = legs.length === 0;
  const alone = keepable(legs);
  // «a parlay needs two» is no mistake there: the line under the button says it, and only what is wrong with the selection stays
  const issues =
    validation && alone
      ? { ...validation, errors: validation.errors.filter((e) => e.code !== "leg_count") }
      : validation;

  return (
    <>
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-5">
        <UndoBar />
        {empty ? (
          <EmptySlip onLeave={leave} />
        ) : (
          <>
            <ol className="divide-y divide-border/60">
              {byMatch(shown, (s) => s.leg.fixture_id).map(({ match, legs: of }) =>
                of.length === 1 ? (
                  <LegRow
                    key={match}
                    shown={of[0]!.leg}
                    n={of[0]!.n}
                    onRemove={() => slip.remove(of[0]!.leg.leg.key)}
                    onLeave={leave}
                  />
                ) : (
                  <MatchGroup
                    key={match}
                    legs={of}
                    joint={validation?.together?.find((g) => g.legs.includes(of[0]!.n))}
                    waiting={waiting}
                    clash={clashes(validation).filter((e) => of.some((x) => x.n === e.leg))}
                    onRemove={(key) => slip.remove(key)}
                    onLeave={leave}
                  />
                ),
              )}
            </ol>
            <div className="space-y-3 pb-5 pt-1">
              {missing > 0 && !alone ? (
                <p className="text-xs text-muted-foreground" data-testid="slip-need-more">
                  {t("records.slip.needMore", { count: missing })}
                </p>
              ) : null}
              {/* one selection is not a parlay yet: its row already says its odds and how likely it is; and two of one match that cannot
                  go together add up to nothing: what to change is said below, and not a total (UX-649) */}
              {missing === 0 && clashes(validation).length === 0 ? (
                <>
                  <Summary
                    legs={legs.length}
                    total={total}
                    estimate={estimate}
                    validation={validation}
                    waiting={waiting}
                  />
                  {failed ? null : (
                    <ParlayAtMine
                      legs={legs.map((l) => l.market_label ?? marketName(l.market_key))}
                      validation={validation}
                    />
                  )}
                  <div className="flex">
                    <ExplainButton
                      entity="parlay"
                      itemId={null}
                      legs={body}
                      testId="explain-parlay"
                    />
                  </div>
                </>
              ) : null}
              {issues ? <Issues validation={issues} /> : null}
              {failed ? (
                <p className="text-xs text-negative" role="alert" data-testid="slip-check-error">
                  {errorMessage(check.error)}
                </p>
              ) : null}
              {missing > 0 ? null : (
                <p className="text-caption text-subtle-foreground" data-testid="slip-prices">
                  {readAt ? `${t("records.slip.readAt", { when: formatRelative(readAt) })} ` : ""}
                  {t("records.slip.note")}
                </p>
              )}
            </div>
          </>
        )}
      </div>

      <div className="space-y-2.5 border-t border-border bg-card px-5 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
        {empty ? null : alone ? (
          <KeepOne leg={alone} refused={(issues?.errors.length ?? 0) > 0} />
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (canSave) create.mutate();
            }}
          >
            <label htmlFor="slip-name" className="text-caption text-muted-foreground">
              {t("records.slip.name")}
            </label>
            <div className="mt-1.5 flex gap-2">
              <input
                id="slip-name"
                type="text"
                value={name}
                maxLength={80}
                onChange={(e) => onName(e.target.value)}
                placeholder={t("records.slip.namePlaceholder")}
                data-testid="slip-name"
                className="h-10 min-w-0 flex-1 rounded-lg border border-border bg-background px-3 text-sm focus:border-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:h-11"
              />
              <button
                type="submit"
                disabled={!canSave}
                data-testid="slip-save"
                className="inline-flex h-10 shrink-0 items-center justify-center rounded-full bg-primary px-4 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50 pointer-coarse:h-11"
              >
                {saving
                  ? t("records.slip.saving")
                  : waiting && missing === 0
                    ? t("records.slip.checking")
                    : t("records.slip.save")}
              </button>
            </div>
          </form>
        )}
        <div className="grid grid-cols-2 gap-2">
          <Link
            to="/my-picks"
            hash={HISTORY_HASH}
            onClick={leave}
            data-testid="slip-history"
            className={cn(SECONDARY, empty && "col-span-2")}
          >
            <Bookmark aria-hidden className="h-4 w-4 shrink-0" />
            <span className="truncate">{t("records.slip.history")}</span>
          </Link>
          {empty ? null : (
            <button
              type="button"
              onClick={() => slip.clear()}
              data-testid="slip-clear"
              className={SECONDARY}
            >
              <Trash2 aria-hidden className="h-4 w-4 shrink-0" />
              <span className="truncate">{t("records.slip.clear")}</span>
            </button>
          )}
        </div>
      </div>
    </>
  );
}
