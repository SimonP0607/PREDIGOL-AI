/**
 * One of the day's picks as PrediGol recorded it, the way a reader sees it (plan de Inicio, 2.3), top to bottom: league and
 * time, the teams, the market and the selection, the reference odds (no bookmaker: they are a reference, not an offer), what
 * PrediGol and the market give it, its
 * state and result, the lines of why (no «Nivel»: plan PICKS, D4), and «Más sobre este pick», which opens the match on that pick. It stays on the page
 * after kick-off. The model, the review, the expected value, the stage and the time it was chosen are the match's and the
 * owner's: in the evaluation set the owner finds them folded under «Auditoría».
 */
import { Hint } from "@/components/system/Hint";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Link } from "@tanstack/react-router";
import { Snowflake } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { CountryFlag, TeamName } from "@/components/football/Logos";
import { EvBadge, ProbCompare } from "@/product/shared/Bits";
import { marketName, selectionLabel } from "@/product/shared/markets";
import { AiNote } from "./AiNote";
import { CorrectionNote } from "./CorrectionNote";
import { DecisionChain } from "./DecisionChain";
import { formatKickoff, formatRelative, formatTime } from "@/lib/time";
import { isLivePhase, matchPhaseOf } from "@/product/matches/status";
import { MatchStateBadge, ResultBadge, Units } from "./Badges";
import { hasStarted } from "./model";
import { PickReasons } from "./PickReasons";
import { serverWhy } from "@/product/shared/serverWhy";
import { WhyPickLink } from "@/product/picks/WhyPick";
import { PickPriceColumn } from "./PickPriceColumn";
import { pickableOfItem } from "./pickable";
import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";
import { SaveToggle } from "@/product/odds/SelectablePrice";
import { RiskChips } from "@/product/shared/PickWhy";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";
import { track } from "@/lib/track";
import { ExplainButton } from "@/product/explain/ExplainSheet";

export function MatchScore({ home, away }: { home: number | null; away: number | null }) {
  if (home === null || away === null) return null;
  return (
    <span className="numeric rounded-md border border-border-strong bg-elevated px-1.5 py-0.5 text-xs font-semibold">
      {home}–{away}
    </span>
  );
}

export function DailyItemCard({
  item,
  compact = false,
  evaluation = false,
  className,
}: {
  item: DailyItem;
  compact?: boolean;
  /** From the evaluation set: the owner finds the model, the review and the publication under «Auditoría». */
  evaluation?: boolean;
  className?: string | undefined;
}) {
  const admin = useAuth().showAdmin;
  const noPrices = useNoPrices();
  const m = item.match;
  const label = selectionLabel({
    market_key: item.market_key,
    selection: item.selection,
    line: item.line,
    home: m.home.name,
    away: m.away.name,
  });
  const started = hasStarted(m);
  const settled = item.status !== "PENDING";
  const phase = matchPhaseOf(m.status_short, m.kickoff_at, Date.now(), m.phase);
  const liveScore =
    isLivePhase(phase) && m.live_home != null && m.live_away != null
      ? { home: m.live_home, away: m.live_away }
      : null;
  const model = Number(item.p_model);
  const market = Number(item.p_market);
  // percentage points between PrediGol's probability and the market's, to a whole point: derived from the two figures shown
  const edge =
    Number.isFinite(model) && Number.isFinite(market) ? Math.round((model - market) * 100) : null;
  const search = { s: "resumen", pick: item.pick_id } as const;
  const open = () => track("pick_opened", { pick_id: item.pick_id });
  // Lámina K08 (auditoría correctiva, 5-dic): every pick PrediGol recommends sits on the gold card while it is open, live
  // included; an evaluation record never does - it carries «En evaluación», never «Recomendado».
  const gold = !evaluation && item.user_status === "RECOMMENDED" && !settled;
  const score =
    m.score_home !== null && m.score_away !== null
      ? { home: m.score_home, away: m.score_away }
      : liveScore;
  const priceAt = item.price_now?.as_of ?? item.price_at;
  return (
    <article
      data-testid="daily-item"
      data-status={item.status}
      data-gold={gold || undefined}
      className={cn(
        "flex h-full flex-col rounded-[1.25rem] transition-colors",
        gold
          ? "surface-gold hairline-gold"
          : cn("card-surface", !settled && "hover:border-border-strong"),
        className,
      )}
    >
      {/* The whole card opens the match, but the price in it is a button (design K01): the link lies under the content and the
          price sits above it, so no button lives inside a link. */}
      <div className="relative flex flex-1 flex-col gap-3 p-4 sm:p-5">
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(m.fixture_id) }}
          search={search}
          onClick={open}
          aria-hidden
          tabIndex={-1}
          data-testid="pick-card-link"
          className="absolute inset-0 z-0 rounded-[1.25rem]"
        />
        <div className="pointer-events-none relative flex flex-wrap items-center gap-2">
          <span
            className={cn(
              "numeric flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-extrabold",
              gold || item.rank === 1
                ? "bg-gold text-gold-foreground"
                : "bg-elevated text-muted-foreground",
            )}
          >
            <span className="sr-only">#</span>
            {item.rank}
          </span>
          <UserStatusBadge state={item} pendingNote={false} />
          <span className="ml-auto min-w-0 text-right">
            {liveScore ? (
              <MatchStateBadge match={m} />
            ) : (
              <span
                className="inline-flex max-w-full items-center gap-1 text-caption text-muted-foreground"
                data-testid="pick-competition"
              >
                <span className="truncate">{m.competition.name}</span>
                <CountryFlag src={m.competition.flag_url} name={m.competition.country} height={9} />
                <span aria-hidden>·</span>
                <span className="shrink-0 whitespace-nowrap">{formatKickoff(m.kickoff_at)}</span>
              </span>
            )}
          </span>
        </div>
        <div className="pointer-events-none relative space-y-1.5">
          {[
            { side: "home" as const, team: m.home, goals: score?.home },
            { side: "away" as const, team: m.away, goals: score?.away },
          ].map((r) => (
            <div key={r.side} className="flex items-center justify-between gap-3">
              <TeamName
                name={r.team.name}
                logo={r.team.logo_url}
                size={26}
                wrap
                className="font-display text-[1.0625rem] font-bold"
              />
              {r.goals !== undefined && r.goals !== null ? (
                <span className={cn("numeric text-xl font-extrabold", liveScore && "text-primary")}>
                  {r.goals}
                </span>
              ) : null}
            </div>
          ))}
        </div>
        {/* UX-432: the price goes under the pick before one of its words breaks (a card of 250 px, on a phone of 320 to 360) */}
        <div className="pointer-events-none relative flex flex-wrap items-end justify-between gap-3">
          <div className="min-w-min flex-1">
            <div className="text-overline text-muted-foreground">{marketName(item.market_key)}</div>
            <div
              className="mt-1 break-words font-display text-[1.375rem] font-bold leading-tight"
              data-testid="pick-selection"
            >
              {label}
            </div>
          </div>
          <div
            className="pointer-events-auto relative z-10 ml-auto flex max-w-full shrink-0 flex-col items-center gap-1"
            data-testid="pick-price"
          >
            <PickPriceColumn
              item={item}
              settled={settled}
              compact={compact}
              selectable={!started ? pickableOfItem(item) : null}
            />
          </div>
        </div>
        {Number.isFinite(model) && Number.isFinite(market) ? (
          <div className="pointer-events-none relative" data-testid="pick-probs">
            <ProbCompare
              model={model}
              market={market}
              modelLabel={t("records.card.modelLabel")}
              marketLabel={t("records.card.marketLabel")}
            />
          </div>
        ) : null}
        {!started ? (
          <div
            className="pointer-events-none relative flex flex-wrap items-center gap-2"
            data-testid="pick-chips"
          >
            <EvBadge ev={item.ev} hint={false} />
            {edge !== null && edge > 0 ? (
              <span className="numeric inline-flex h-6 items-center rounded-full bg-elevated px-2.5 text-caption font-semibold text-foreground">
                {t("records.card.edge", { pp: edge })}
              </span>
            ) : null}
            <span className="ml-auto text-caption text-subtle-foreground">
              {formatRelative(priceAt)}
            </span>
          </div>
        ) : (
          <div
            className="pointer-events-none relative flex flex-wrap items-center gap-2"
            data-testid="pick-result"
          >
            {/* lámina K08: the live state is in the card's head; here only the pick's own state */}
            <ResultBadge status={item.status} />
            {settled ? <Units value={item.profit_units} className="text-xs" /> : null}
          </div>
        )}
        {serverWhy(item.why) ? (
          // IA-295: with Intelligence's short why present, the card says it as it comes - not the reasons composed here
          <p className="text-sm leading-snug text-muted-foreground" data-testid="daily-server-why">
            {serverWhy(item.why)}
          </p>
        ) : (
          <PickReasons item={item} variant="paragraph" />
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 px-4 pb-4 sm:px-5 sm:pb-5">
        <WhyPickLink
          pickId={item.pick_id}
          fixtureId={m.fixture_id}
          why={item.why}
          testId="pick-why-open"
        />
        {started ? (
          <Link
            to="/matches/$fixtureId"
            params={{ fixtureId: String(m.fixture_id) }}
            search={search}
            onClick={open}
            data-testid="pick-more"
            className="inline-flex min-h-9 items-center rounded-lg border border-border-strong px-3 pointer-coarse:min-h-11 text-xs font-semibold hover:bg-elevated focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            {t("records.slip.openMatch")}
          </Link>
        ) : (
          <ExplainButton entity="pick" itemId={item.pick_id} testId="explain-pick" />
        )}
        {!started && !noPrices ? (
          <span className="ml-auto">
            <SaveToggle sel={pickableOfItem(item)} label={label} />
          </span>
        ) : null}
      </div>
      {/* The owner's, in the evaluation set only: what a reader never sees on a pick (plan de Inicio, 2.3). */}
      {admin && evaluation ? (
        <details
          className="border-t border-border/70 px-4 py-2.5 text-caption"
          data-testid="pick-audit"
        >
          <summary className="cursor-pointer text-xs font-semibold text-info">
            {t("records.card.audit")}
          </summary>
          <div className="mt-2.5 space-y-3">
            {item.ai ? <AiNote ai={item.ai} compact={compact} /> : null}
            {item.ai?.decision ? <RiskChips risks={item.ai.risks} /> : null}
            <DecisionChain
              model={item.model}
              ai={item.ai}
              aiLatest={item.ai_latest}
              evaluation={evaluation}
              admin={admin}
            />
            <div
              className="flex flex-wrap items-center gap-x-3 gap-y-1.5"
              data-testid="daily-item-figures"
            >
              <GlossaryTerm term="expectedValue" className="no-underline">
                <EvBadge ev={item.ev} hint={false} />
              </GlossaryTerm>
              <Hint text={t("records.frozenHelp")} className="no-underline">
                <span
                  className="inline-flex items-center gap-1 text-caption text-muted-foreground"
                  data-testid="daily-item-stage"
                >
                  <Snowflake aria-hidden className="h-3 w-3" />
                  {t(`records.stage.${item.stage}`)}
                </span>
              </Hint>
              <span
                className="text-caption text-muted-foreground"
                data-testid="daily-item-selected-at"
              >
                {t("records.selectedAt", { time: formatTime(item.selected_at) })}
              </span>
              {item.bookmaker ? (
                <span className="text-caption text-muted-foreground">{item.bookmaker}</span>
              ) : null}
            </div>
          </div>
        </details>
      ) : null}
      <CorrectionNote
        corrections={item.corrections}
        record="result"
        className="border-t border-border/70 px-4 py-2.5"
      />
    </article>
  );
}
