/**
 * One match in the day list: kick-off (or the live minute, or "Final") and the two teams, each with its goals or, before the match,
 * its chance of winning. Under them, only when there is something to say: its state when unusual, a pick, what it is for, a derby's
 * name and why it is the reader's; and, for who chose their houses, which of them have it (UX-568). The whole row is one link, to the
 * match (UX-508: how many houses price it was a chip of its own in every row; the match's Mercados and Cuotas say it).
 */
import { memo } from "react";
import { Link } from "@tanstack/react-router";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { WhyChip } from "@/product/favorites/WhyChip";
import type { Why } from "@/product/home/why";
import { HouseTags, samePlaces } from "@/product/houses/HouseTags";
import type { Place } from "@/product/houses/places";
import { Hour } from "@/product/shared/Hour";
import { rivalryTag } from "@/product/shared/rivalry";
import { Soon } from "@/product/shared/Soon";
import { FixtureLine } from "./FixtureLine";
import { rowScore, rowWinner, sameItem, type MatchItem } from "./model";
import { rowForecast, rowHasPick } from "./rowForecast";
import { chancesOf, DrawTag, forecastWords, PickTag, RivalryTag, StakeTag } from "./RowMarks";
import { rowStake } from "./rowStake";
import { rowClock } from "./status";

/** The live mark of a list row - the compact sibling of the shared LiveMinute pill -, from `rowClock`. */
export function RowClock({
  label,
  whole,
  beats,
  className,
}: ReturnType<typeof rowClock> & { className?: string | undefined }) {
  return (
    <span
      data-testid="row-clock"
      className={cn(
        "numeric inline-flex items-center gap-1 whitespace-nowrap text-xs font-semibold text-primary",
        className,
      )}
    >
      {beats ? (
        <span aria-hidden className="relative flex h-1.5 w-1.5 shrink-0">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-60" />
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-primary" />
        </span>
      ) : null}
      <span className="sr-only">{t("common.status.live")}</span>
      {label === whole ? (
        label
      ) : (
        <>
          <span aria-hidden>{label}</span>
          <span className="sr-only">{whole}</span>
        </>
      )}
    </span>
  );
}

/** The hour of a match, its minute or that it is over: the first column of a row. */
export function TimeCell({ item }: { item: MatchItem }) {
  const { match, group, live } = item;
  if (group === "live") {
    return (
      <RowClock
        {...(live
          ? rowClock(live.status, live.elapsed, live.extra)
          : rowClock(match.status_short, null, null))}
      />
    );
  }
  if (group === "finished") {
    const s = match.score;
    const pens =
      s && s.pen_home !== null && s.pen_away !== null
        ? { home: s.pen_home, away: s.pen_away }
        : null;
    return (
      <span className="flex flex-col leading-tight">
        <span className="font-display text-[0.8125rem] font-bold text-muted-foreground">
          {t("matches.clock.FT")}
        </span>
        {pens ? (
          <span className="numeric text-micro text-subtle-foreground">
            {t("matches.row.pens", pens)}
          </span>
        ) : match.status_short === "AET" ? (
          <span className="text-micro text-subtle-foreground">{t("matches.row.aet")}</span>
        ) : null}
      </span>
    );
  }
  const off = group === "postponed" || group === "cancelled";
  const tbd = match.hour_unsaid;
  const hour = (
    <span
      className={cn(
        "numeric",
        // «Noche de partido» (the system's sheet 4): the hour of a match to come, 15 px in Archivo; words («Por
        // confirmar», in two lines) and an hour that no longer holds stay small
        group === "scheduled" && !tbd
          ? "text-[0.9375rem] font-bold leading-tight text-foreground"
          : "text-xs",
        group === "scheduled" ? "text-foreground" : "text-subtle-foreground",
        tbd && "block font-medium leading-tight",
        off && "line-through",
      )}
    >
      {tbd ? t("matches.clock.TBD") : <Hour at={match.kickoff_at} />}
    </span>
  );
  return group === "scheduled" && !tbd ? (
    <>
      {hour}
      <Soon at={match.kickoff_at} />
    </>
  ) : (
    hour
  );
}

function statusTagLabel(group: MatchItem["group"]): string | null {
  return group === "postponed"
    ? t("common.status.postponed")
    : group === "cancelled"
      ? t("common.status.cancelled")
      : group === "awaiting"
        ? t("common.status.awaiting")
        : null;
}

/** «Aplazado», «Cancelado», «Pendiente de resultado»: under the teams. */
function StatusTag({ group }: { group: MatchItem["group"] }) {
  const label = statusTagLabel(group);
  if (!label) return null;
  return (
    <span
      data-testid="match-state"
      className={cn(
        "inline-flex min-h-5 max-w-full items-center rounded-full px-2 py-0.5 text-micro font-semibold leading-tight",
        group === "awaiting"
          ? "bg-foreground/[0.07] text-foreground-soft"
          : "bg-warning-soft text-warning",
      )}
    >
      {label}
    </span>
  );
}

function MatchRowView({
  item,
  why = null,
  places,
}: {
  item: MatchItem;
  why?: Why | null;
  /** Which of the reader's houses and markets have it (`rowPlaces`). */
  places?: readonly Place[] | undefined;
}) {
  const { match, group } = item;
  const off = group === "postponed" || group === "cancelled";
  const forecast = rowForecast(item);
  const stake = rowStake(item);
  const rivalry = group === "cancelled" ? null : rivalryTag(match);
  const tags =
    statusTagLabel(group) !== null ||
    rowHasPick(item) ||
    forecast?.top === "draw" ||
    stake !== null ||
    rivalry !== null ||
    why !== null;
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(match.id) }}
      data-testid="match-row"
      data-fixture-id={match.id}
      className={cn(
        "relative flex min-h-[3.25rem] items-center gap-2 px-3 py-2 transition-colors hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
        group === "live" && "shadow-[inset_2px_0_0_var(--color-primary)]",
      )}
    >
      <span className="w-[3.25rem] shrink-0 min-[360px]:w-14">
        <TimeCell item={item} />
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <FixtureLine
          home={{ name: match.home.name, logo: match.home.logo_url }}
          away={{ name: match.away.name, logo: match.away.logo_url }}
          score={rowScore(item)}
          winner={rowWinner(item)}
          live={group === "live"}
          chances={forecast ? chancesOf(forecast) : null}
          stacked
          className={cn(off && "opacity-70")}
        />
        {forecast ? (
          <span
            className="sr-only"
            data-testid="row-forecast"
            data-top={forecast.top}
            data-preliminary={forecast.preliminary ? "true" : "false"}
          >
            {forecastWords(forecast, match.home.name, match.away.name)}
          </span>
        ) : null}
        {tags ? (
          // what the match is for goes before the name of a derby (UX-412) and before why it is shown (UX-397)
          <span className="flex min-w-0 flex-wrap items-center gap-1 empty:hidden">
            <StatusTag group={group} />
            <PickTag item={item} />
            {forecast ? <DrawTag forecast={forecast} /> : null}
            {stake ? <StakeTag stake={stake} /> : null}
            {rivalry ? <RivalryTag name={rivalry} /> : null}
            {why ? <WhyChip why={why} testId="match-why" className="text-micro" /> : null}
          </span>
        ) : null}
        {places ? <HouseTags places={places} /> : null}
      </span>
    </Link>
  );
}

function whyKey(why: Why | null): string {
  if (!why) return "";
  return why.kind === "suggested" ? why.kind : `${why.kind}:${why.names.join("|")}`;
}

/**
 * One row, drawn again only when what it shows changes (plan Partidos, P5): a poll of /live every 15 seconds, or a
 * keystroke that leaves a row in the list, does not repaint the rows whose match, state, score and minute stay put.
 */
export const MatchRow = memo(
  MatchRowView,
  (a, b) =>
    sameItem(a.item, b.item) &&
    whyKey(a.why ?? null) === whyKey(b.why ?? null) &&
    samePlaces(a.places, b.places),
);
