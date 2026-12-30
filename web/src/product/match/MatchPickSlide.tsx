/**
 * A pick in the Match Center's band (lámina P13, auditoría correctiva 5-dic-2026): the market, its state, the selection with
 * the price that puts it in Mi parlay, the bookmaker and the edge, how old the price is and the way to its why. The match is
 * the page's header, so it is not said again; the model's probability bar and the long reasons live in «¿Por qué este pick?»
 * and in Análisis. Gold only when PrediGol recommends it (the same rule as every pick card): a selection in evaluation
 * keeps the plain card.
 */
import type { ReactNode } from "react";
import { CircleHelp } from "lucide-react";
import { cn } from "@/lib/utils";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatRelative, formatTime } from "@/lib/time";
import type { PickCard as PickCardData, StartedPick } from "@/lib/api/v1/types_product";
import { MatchStateBadge, ResultBadge, Units } from "@/product/records/Badges";
import { OddsPill } from "@/product/shared/Bits";
import { isIdeaPick } from "@/product/ideas/ideaId";
import { edgePoints } from "@/product/shared/EdgeWords";
import type { ResultStatus } from "@/lib/api/v1/types_records";
import { matchPhaseOf } from "@/product/matches/status";
import { WhyPickButton } from "@/product/picks/WhyPick";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import { pickHeading } from "@/product/shared/markets";
import { serverWhy } from "@/product/shared/serverWhy";
import { onGoldCard } from "@/product/shared/userStatus";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";
import { track } from "@/lib/track";
import type { ToldBelow } from "./toldPick";

const RESULTS: Record<string, ResultStatus> = {
  win: "WIN",
  loss: "LOSS",
  push: "PUSH",
  void: "VOID",
  half_win: "HALF_WIN",
  half_loss: "HALF_LOSS",
};

/** The card whose whole justification is told under the band (UX-431, láminas P22), where several are in view. */
const CHOSEN =
  "@[40rem]:outline @[40rem]:outline-2 @[40rem]:-outline-offset-2 @[40rem]:outline-primary";

/**
 * «¿Por qué este pick?» on a card of the match. Without a whole justification it opens the sheet, as always. With one, the text is under the
 * band: a phone, where one card is in view, needs no button; where several are, it brings this pick's text, and the whole card is its target.
 */
function CardWhy({
  pickId,
  autoOpen,
  below,
}: {
  pickId: number;
  autoOpen: boolean;
  below: ToldBelow | null;
}) {
  const look =
    "min-h-9 rounded-none border-0 px-0 text-sm text-primary hover:bg-transparent hover:underline";
  if (!below)
    return (
      <div className="mt-auto pt-1">
        <WhyPickButton pickId={pickId} autoOpen={autoOpen} className={look} />
      </div>
    );
  const { chosen, choose } = below;
  if (!choose) return null;
  return (
    <div className="mt-auto hidden pt-1 @[40rem]:block">
      <button
        type="button"
        aria-pressed={chosen}
        onClick={() => {
          if (!chosen) track("pick_explanation_opened", { pick_id: pickId });
          choose();
        }}
        data-testid="why-pick-below"
        className="inline-flex min-h-9 items-center gap-1.5 text-sm font-semibold text-primary after:absolute after:inset-0 after:rounded-feature hover:underline focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-ring"
      >
        <CircleHelp aria-hidden className="h-3.5 w-3.5 shrink-0" />
        {t("picks.why.open")}
      </button>
    </div>
  );
}

/** «en Casa Dos · 9 puntos más que las casas»: who pays it and, but for a pick of a reading, what separates PrediGol from the bookmakers (UX-510). */
function factsOf(
  pickId: number,
  bookmaker: string | null,
  model: string | number,
  market: string | number | null,
): string {
  const points = isIdeaPick(pickId) ? null : edgePoints(model, market);
  return [
    bookmaker ? t("records.card.at", { bookmaker }) : null,
    points !== null ? t("picks.edge", { count: points }) : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

export function MatchPickSlide(props: {
  pick: PickCardData;
  autoOpenWhy?: boolean;
  below?: ToldBelow | null;
}) {
  // a pick is a bet to place: a reader in «solo fútbol» or a pause (PM-14-07) is shown none, as on every pick card
  if (useNoPrices()) return null;
  return <PlannedSlide {...props} />;
}

function PlannedSlide({
  pick,
  autoOpenWhy = false,
  below = null,
}: {
  pick: PickCardData;
  autoOpenWhy?: boolean;
  /** Its whole justification is told under the band: the card does not say its first sentence again. */
  below?: ToldBelow | null;
}) {
  const gold = onGoldCard(pick);
  const heading = pickHeading({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  });
  const why = below ? null : serverWhy(pick.why);
  // a price flagged as a data problem says nothing of its edge (IA-279), as on every pick card
  const market = pick.plausibility === "anomalia_datos" ? null : pick.p_market;
  const facts = factsOf(pick.pick_id, pick.bookmaker, pick.p_model, market);
  return (
    <article
      data-testid="match-pick-slide"
      data-recommended={gold || undefined}
      data-told={below?.chosen || undefined}
      className={cn(
        "relative flex h-full flex-col gap-2 rounded-feature p-4",
        gold ? "surface-gold hairline-gold" : "card-surface",
        below?.chosen && below.choose && CHOSEN,
      )}
    >
      {/* The band says once whether these are picks in evaluation (its title and seal); each card keeps only its state. The
          state drops under the market when a narrow card cannot hold both. */}
      <div className="flex flex-wrap items-start justify-between gap-x-2 gap-y-1">
        <p className={cn("min-w-0 text-overline", gold ? "text-gold" : "text-muted-foreground")}>
          {heading.market}
        </p>
        <UserStatusBadge state={pick} />
      </div>
      <div className="flex items-center justify-between gap-3">
        <p
          className="min-w-0 text-balance break-words text-subheading font-semibold"
          data-testid="pick-selection"
        >
          {heading.choice}
        </p>
        <span className="relative z-10 shrink-0">
          <SelectablePrice sel={pickableOfCard(pick)} best={pick.value_now} size="md" />
        </span>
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
      <CardWhy pickId={pick.pick_id} autoOpen={autoOpenWhy} below={below} />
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
  below?: ToldBelow | null;
  footer?: ReactNode;
}) {
  if (useNoPrices()) return null;
  return <TakenSlide {...props} />;
}

function TakenSlide({
  pick,
  shadow = false,
  autoOpenWhy = false,
  below = null,
  footer,
}: {
  pick: StartedPick;
  shadow?: boolean;
  autoOpenWhy?: boolean;
  below?: ToldBelow | null;
  footer?: ReactNode;
}) {
  const gold = !shadow && pick.user_status === "RECOMMENDED";
  const heading = pickHeading({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  });
  const result = pick.result_status ? RESULTS[pick.result_status] : undefined;
  const phaseNow = matchPhaseOf(pick.status_short, pick.kickoff_at, Date.now(), pick.phase);
  const facts = factsOf(pick.pick_id, pick.bookmaker, pick.p_model, pick.p_market);
  return (
    <article
      data-testid="taken-pick-slide"
      data-recommended={gold || undefined}
      data-result={pick.result_status ?? "open"}
      data-told={below?.chosen || undefined}
      className={cn(
        "relative flex h-full flex-col gap-2 rounded-feature p-4",
        gold ? "surface-gold hairline-gold" : "card-surface",
        below?.chosen && below.choose && CHOSEN,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-2 gap-y-1">
        <p className={cn("min-w-0 text-overline", gold ? "text-gold" : "text-muted-foreground")}>
          {heading.market}
        </p>
        {result ? (
          <ResultBadge status={result} />
        ) : phaseNow !== "scheduled" && phaseNow !== "unknown" ? (
          <MatchStateBadge match={pick} />
        ) : null}
      </div>
      <div className="flex items-center justify-between gap-3">
        <p
          className="min-w-0 text-balance break-words text-subheading font-semibold"
          data-testid="pick-selection"
        >
          {heading.choice}
        </p>
        <OddsPill odds={pick.odds_taken} best={gold} size="md" />
      </div>
      {facts ? <p className="text-caption text-muted-foreground">{facts}</p> : null}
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
      <CardWhy pickId={pick.pick_id} autoOpen={autoOpenWhy} below={below} />
      {footer ? <div className="relative border-t border-border/70 pt-3">{footer}</div> : null}
    </article>
  );
}
