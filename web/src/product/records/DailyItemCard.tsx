/**
 * One of the day's picks as PrediGol recorded it, the way a reader sees it (plan de Inicio, 2.3; UX-510), top to bottom: league and
 * time; the teams, which open the match; what to choose, at what price and where; what PrediGol and the bookmakers give it, and the
 * difference in words; its result once it is played; one reason; and one question, «¿Por qué este pick?» - the expected value,
 * «Explícame» and the pick's own page are inside it. It stays on the page after kick-off. The model, the review, the stage and the
 * time it was chosen are the owner's: in the evaluation set they are folded under «Auditoría».
 *
 * With a row to itself (the only pick of a day, UX-585) it lays out in two columns: the match and the reason, and what to choose with its
 * figures.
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
import { formatDate, formatRelative, formatTime, relativeDay } from "@/lib/time";
import { EdgeWords } from "@/product/shared/EdgeWords";
import { isLivePhase, matchPhaseOf } from "@/product/matches/status";
import { MatchStateBadge, ResultBadge, Units } from "./Badges";
import { hasStarted } from "./model";
import { PickReasons } from "./PickReasons";
import { serverWhy } from "@/product/shared/serverWhy";
import { WhyPickLink } from "@/product/picks/WhyPick";
import { PickPriceColumn, PriceStory } from "./PickPriceColumn";
import { pickPrice } from "./pickPrice";
import { pickableOfItem } from "./pickable";
import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";
import { SaveToggle } from "@/product/odds/SelectablePrice";
import { RiskChips } from "@/product/shared/PickWhy";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";
import { track } from "@/lib/track";

/** «Hoy», «Mañana», «lun 28 dic». */
function dayText(at: string): string {
  const day = relativeDay(at);
  return day ? t(`common.day.${day}`) : formatDate(at);
}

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
  const price = pickPrice(item);
  const search = { s: "resumen", pick: item.pick_id } as const;
  const open = () => track("pick_opened", { pick_id: item.pick_id });
  // Lámina K08 (auditoría correctiva, 5-dic): every pick PrediGol recommends sits on the gold card while it is open, live
  // included; an evaluation record never does - it carries «En evaluación», never «Recomendado». One whose price now is worth no
  // more than it should leaves the gold card, as on its own page (UX-510).
  const gold =
    !evaluation && item.user_status === "RECOMMENDED" && !settled && (started || !price.noValue);
  const score =
    m.score_home !== null && m.score_away !== null
      ? { home: m.score_home, away: m.score_away }
      : liveScore;
  // the hour of the price in big: the current one's, or the one of publication - never the hour of an old reading beside it
  const priceAt = price.current && price.now ? price.now.as_of : item.price_at;
  return (
    <article
      data-testid="daily-item"
      data-status={item.status}
      data-gold={gold || undefined}
      className={cn(
        "@container flex h-full flex-col rounded-[1.25rem] transition-colors",
        gold
          ? "surface-gold hairline-gold"
          : cn("card-surface", !settled && "hover:border-border-strong"),
        className,
      )}
    >
      {/* The whole card opens the match, but the price in it is a button (design K01): the link lies under the content and the
          price sits above it, so no button lives inside a link. */}
      <div className="relative flex flex-1 flex-col gap-3 p-4 sm:p-5 @[40rem]:grid @[40rem]:grid-cols-2 @[40rem]:grid-rows-[auto_auto_1fr] @[40rem]:gap-x-10">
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
        <div className="pointer-events-none relative col-span-full flex flex-wrap items-center gap-2">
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
          {/* «Recomendado» beside «ya no paga más de lo que vale» said two things at once: once its price is worth no more, a pick
              still to be played carries no badge (UX-510); what it is now, «¿Por qué este pick?» says */}
          {!started && price.noValue ? null : <UserStatusBadge state={item} pendingNote={false} />}
          <span className="ml-auto min-w-0 text-right">
            {liveScore ? (
              // the score is beside each team
              <MatchStateBadge match={{ ...m, live_home: null, live_away: null }} />
            ) : (
              <span
                className="inline-flex max-w-full items-center gap-1 text-caption text-muted-foreground"
                data-testid="pick-competition"
              >
                <span className="truncate">{m.competition.name}</span>
                <CountryFlag src={m.competition.flag_url} name={m.competition.country} height={9} />
              </span>
            )}
          </span>
        </div>
        {/* The names are the way to the match for whoever moves with the keyboard or hears the page: the link under the card is hidden
            from them (UX-510). */}
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(m.fixture_id) }}
          search={search}
          onClick={open}
          data-testid="pick-match"
          className="relative z-10 flex items-center justify-between gap-3 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="min-w-0 flex-1 space-y-1.5">
            {[
              { side: "home" as const, team: m.home, goals: score?.home },
              { side: "away" as const, team: m.away, goals: score?.away },
            ].map((r) => (
              <span key={r.side} className="flex items-center justify-between gap-3">
                <TeamName
                  name={r.team.name}
                  logo={r.team.logo_url}
                  size={26}
                  wrap
                  className="font-display text-[1.0625rem] font-bold"
                />
                {r.goals !== undefined && r.goals !== null ? (
                  <span
                    className={cn("numeric text-xl font-extrabold", liveScore && "text-primary")}
                  >
                    {r.goals}
                  </span>
                ) : null}
              </span>
            ))}
          </span>
          {/* when it is played, where the goals will be (UX-510) */}
          {score ? null : (
            <span className="shrink-0 text-right" data-testid="pick-kickoff">
              <span className="block text-caption text-muted-foreground">
                {dayText(m.kickoff_at)}
              </span>
              <span className="numeric block whitespace-nowrap text-sm font-semibold">
                {formatTime(m.kickoff_at)}
              </span>
            </span>
          )}
        </Link>
        <div className="flex flex-col gap-3 @[40rem]:col-start-2 @[40rem]:row-span-2 @[40rem]:row-start-2">
          {/* UX-432: the price goes under the pick before one of its words breaks (a card of 250 px, on a phone of 320 to 360) */}
          <div className="pointer-events-none relative flex flex-wrap items-end justify-between gap-3">
            <div className="min-w-min flex-1">
              <div className="text-overline text-muted-foreground">
                {marketName(item.market_key)}
              </div>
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
              <ProbCompare model={model} market={market} />
            </div>
          ) : null}
          {!started ? (
            <div
              className="pointer-events-none relative -mt-1 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1"
              data-testid="pick-edge"
            >
              <EdgeWords
                pickId={item.pick_id}
                model={model}
                market={market}
                className="pointer-events-auto z-10"
              />
              <span className="ml-auto text-caption text-subtle-foreground">
                {t("records.card.readAt", { when: formatRelative(priceAt) })}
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
          {!started ? <PriceStory item={item} /> : null}
        </div>
        {serverWhy(item.why) ? (
          // IA-295: with Intelligence's short why present, the card says it as it comes - not the reasons composed here
          <p className="text-sm leading-snug text-foreground-soft" data-testid="daily-server-why">
            {serverWhy(item.why)}
          </p>
        ) : (
          <PickReasons item={item} />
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
            className="tap-y relative inline-flex min-h-9 items-center rounded-full border border-border-strong px-3 text-xs font-semibold transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t("records.slip.openMatch")}
          </Link>
        ) : null}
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
