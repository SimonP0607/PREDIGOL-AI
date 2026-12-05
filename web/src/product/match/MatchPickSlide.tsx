/**
 * A pick in the Match Center's band (lámina P13, auditoría correctiva 5-dic-2026): the market, its state, the selection with
 * the price that puts it in Mi parlay, the bookmaker and the edge, how old the price is and the way to its why. The match is
 * the page's header, so it is not said again; the model's probability bar and the long reasons live in «¿Por qué este pick?»
 * and in Análisis. Gold only when PrediGol recommends it (the same rule as every pick card): a selection in evaluation
 * keeps the plain card.
 */
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { fmtSignedPp } from "@/lib/i18n/format";
import { formatRelative, formatTime } from "@/lib/time";
import type { PickCard as PickCardData, StartedPick } from "@/lib/api/v1/types_product";
import { MatchStateBadge, ResultBadge, Units } from "@/product/records/Badges";
import { OddsPill } from "@/product/shared/Bits";
import type { ResultStatus } from "@/lib/api/v1/types_records";
import { matchPhaseOf } from "@/product/matches/status";
import { WhyPickButton } from "@/product/picks/WhyPick";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import { marketName, selectionLabel } from "@/product/shared/markets";
import { serverWhy } from "@/product/shared/serverWhy";
import { onGoldCard } from "@/product/shared/userStatus";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";

const RESULTS: Record<string, ResultStatus> = {
  win: "WIN",
  loss: "LOSS",
  push: "PUSH",
  void: "VOID",
  half_win: "HALF_WIN",
  half_loss: "HALF_LOSS",
};

export function MatchPickSlide(props: { pick: PickCardData; autoOpenWhy?: boolean }) {
  // a pick is a bet to place: a reader in «solo fútbol» or a pause (PM-14-07) is shown none, as on every pick card
  if (useNoPrices()) return null;
  return <PlannedSlide {...props} />;
}

function PlannedSlide({
  pick,
  autoOpenWhy = false,
}: {
  pick: PickCardData;
  autoOpenWhy?: boolean;
}) {
  const gold = onGoldCard(pick);
  const label = selectionLabel({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  });
  const why = serverWhy(pick.why);
  // a price flagged as a data problem says nothing of its edge (IA-279), as on every pick card
  const edge = pick.plausibility === "anomalia_datos" || pick.edge === null ? null : pick.edge;
  const facts = [
    pick.bookmaker,
    edge !== null ? `${t("common.edge").toLowerCase()} ${fmtSignedPp(edge)}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <article
      data-testid="match-pick-slide"
      data-recommended={gold || undefined}
      className={cn(
        "flex h-full flex-col gap-2 rounded-feature p-4",
        gold ? "surface-gold hairline-gold" : "card-surface",
      )}
    >
      {/* The band says once whether these are picks in evaluation (its title and seal); each card keeps only its state. The
          state drops under the market when a narrow card cannot hold both. */}
      <div className="flex flex-wrap items-start justify-between gap-x-2 gap-y-1">
        <p className={cn("min-w-0 text-overline", gold ? "text-gold" : "text-muted-foreground")}>
          {marketName(pick.market_key)}
        </p>
        <UserStatusBadge state={pick} />
      </div>
      <div className="flex items-center justify-between gap-3">
        <p
          className="min-w-0 break-words text-subheading font-semibold"
          data-testid="pick-selection"
        >
          {label}
        </p>
        <SelectablePrice sel={pickableOfCard(pick)} best={pick.value_now} size="md" />
      </div>
      {facts ? <p className="text-caption text-muted-foreground">{facts}</p> : null}
      {pick.price_at ? (
        <p className="text-caption text-muted-foreground" data-testid="match-pick-price-at">
          {t("match.picksBand.priceAt", { ago: formatRelative(pick.price_at) })}
        </p>
      ) : null}
      {why ? (
        <p className="text-sm leading-snug text-muted-foreground" data-testid="pick-server-why">
          {why}
        </p>
      ) : null}
      <div className="mt-auto pt-1">
        <WhyPickButton
          pickId={pick.pick_id}
          autoOpen={autoOpenWhy}
          className="min-h-9 rounded-none border-0 px-0 text-sm text-primary hover:bg-transparent hover:underline"
        />
      </div>
    </article>
  );
}

/**
 * A pick PrediGol took before kick-off, once the match has started (láminas P14 en vivo y P15 postpartido): the same compact
 * card, its state on the right - in play, won, lost - with the units once settled, the price and the hour it was taken,
 * frozen. Gold only for a recommendation (never in the owner's shadow preview); the postmortem, for the admin, below.
 */
export function TakenPickSlide(props: {
  pick: StartedPick;
  shadow?: boolean;
  autoOpenWhy?: boolean;
  footer?: ReactNode;
}) {
  if (useNoPrices()) return null;
  return <TakenSlide {...props} />;
}

function TakenSlide({
  pick,
  shadow = false,
  autoOpenWhy = false,
  footer,
}: {
  pick: StartedPick;
  shadow?: boolean;
  autoOpenWhy?: boolean;
  footer?: ReactNode;
}) {
  const gold = !shadow && pick.user_status === "RECOMMENDED";
  const label = selectionLabel({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  });
  const result = pick.result_status ? RESULTS[pick.result_status] : undefined;
  const phaseNow = matchPhaseOf(pick.status_short, pick.kickoff_at, Date.now(), pick.phase);
  const facts = [pick.bookmaker, `${t("common.edge").toLowerCase()} ${fmtSignedPp(pick.edge)}`]
    .filter(Boolean)
    .join(" · ");
  return (
    <article
      data-testid="taken-pick-slide"
      data-recommended={gold || undefined}
      data-result={pick.result_status ?? "open"}
      className={cn(
        "flex h-full flex-col gap-2 rounded-feature p-4",
        gold ? "surface-gold hairline-gold" : "card-surface",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-2 gap-y-1">
        <p className={cn("min-w-0 text-overline", gold ? "text-gold" : "text-muted-foreground")}>
          {marketName(pick.market_key)}
        </p>
        {result ? (
          <ResultBadge status={result} />
        ) : phaseNow !== "scheduled" && phaseNow !== "unknown" ? (
          <MatchStateBadge match={pick} />
        ) : null}
      </div>
      <div className="flex items-center justify-between gap-3">
        <p
          className="min-w-0 break-words text-subheading font-semibold"
          data-testid="pick-selection"
        >
          {label}
        </p>
        <OddsPill odds={pick.odds_taken} best={gold} size="md" />
      </div>
      <p className="text-caption text-muted-foreground">{facts}</p>
      <p className="flex flex-wrap items-center gap-x-1.5 text-caption text-muted-foreground">
        <span data-testid="taken-pick-at">
          {t("match.picks.takenAt", { time: formatTime(pick.taken_at) })}
        </span>
        {result ? (
          <>
            <span aria-hidden>·</span>
            <Units value={pick.profit_units} className="whitespace-nowrap text-xs" />
          </>
        ) : null}
      </p>
      <div className="mt-auto pt-1">
        <WhyPickButton
          pickId={pick.pick_id}
          autoOpen={autoOpenWhy}
          className="min-h-9 rounded-none border-0 px-0 text-sm text-primary hover:bg-transparent hover:underline"
        />
      </div>
      {footer ? <div className="border-t border-border/70 pt-3">{footer}</div> : null}
    </article>
  );
}
