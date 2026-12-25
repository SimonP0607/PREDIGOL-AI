/**
 * What a row of the list says about PrediGol's own reading of the match (lámina P01, UX-254; contract IA-231): the
 * 1·X·2 bar under the teams, the most probable outcome's percent and the «Pick» mark when the match's Picks tab shows
 * a reader a pick. Nothing is computed here beyond the most probable outcome: the shares are the ones the match's own
 * page shows, and a match with no forecast (or an incomplete one) shows neither bar nor number - never a gap filled in.
 * Colour never says it alone: the bar is decoration, and its words are read (sr-only) with the three shares.
 */
import { Crown, Trophy } from "lucide-react";
import type { RoundDecides } from "@/lib/api/v1/types";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { pct } from "@/lib/format";
import type { MatchItem } from "./model";
import { rowForecast, rowHasPick, type RowForecast } from "./rowForecast";

/** The words of a forecast, for a screen reader and for a hover: the three shares and, if it is one, that it is preliminary. */
export function forecastWords(f: RowForecast, home: string, away: string): string {
  const whole = (x: number) => pct(x, 0);
  const shares = [
    `${t("common.home")} ${whole(f.home)}`,
    `${t("common.draw")} ${whole(f.draw)}`,
    `${t("common.away")} ${whole(f.away)}`,
  ].join(", ");
  const top = t("matches.row.top", {
    what: f.top === "draw" ? t("common.draw") : f.top === "home" ? home : away,
    pct: whole(f.top === "home" ? f.home : f.top === "draw" ? f.draw : f.away),
  });
  return [shares, top, f.preliminary ? t("match.forecast.uncalibrated") : null]
    .filter(Boolean)
    .join(". ");
}

/** The thin bar under the teams: home, draw and away as widths of the same row (the share of each, whole). */
export function ForecastBar({ item }: { item: MatchItem }) {
  const f = rowForecast(item);
  if (!f) return null;
  const sum = f.home + f.draw + f.away;
  const width = (x: number) => `${((x / sum) * 100).toFixed(1)}%`;
  return (
    <span
      className="flex w-full flex-col"
      data-testid="row-forecast"
      data-top={f.top}
      data-preliminary={f.preliminary ? "true" : "false"}
    >
      <span aria-hidden className="mt-1 flex h-[5px] w-full gap-[3px]">
        <i
          className="block rounded-full bg-primary"
          style={{ width: width(f.home) }}
          data-testid="forecast-home"
        />
        <i
          className="block rounded-full bg-muted-foreground/60"
          style={{ width: width(f.draw) }}
          data-testid="forecast-draw"
        />
        <i
          className="block rounded-full bg-foreground/80"
          style={{ width: width(f.away) }}
          data-testid="forecast-away"
        />
      </span>
      <span className="sr-only">
        {forecastWords(f, item.match.home.name, item.match.away.name)}
      </span>
    </span>
  );
}

/** At the right of the row: the «Pick» mark (what PrediGol recommends is gold) and the most probable outcome's percent. */
export function RowMarks({ item }: { item: MatchItem }) {
  const noPrices = useNoPrices();
  const f = rowForecast(item);
  // «solo fútbol» or a pause (PM-14-07): the percent is a forecast and stays, the pick goes
  const pick = !noPrices && rowHasPick(item);
  if (!f && !pick) return null;
  return (
    <>
      {pick ? (
        <span
          data-testid="match-pick"
          className="inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-full bg-gold-soft px-2 text-micro font-semibold text-gold-strong"
        >
          <Crown aria-hidden className="h-3 w-3 shrink-0" />
          {t("matches.row.pick")}
        </span>
      ) : null}
      {f ? (
        <span
          data-testid="match-top-percent"
          title={forecastWords(f, item.match.home.name, item.match.away.name)}
          className={cn(
            "numeric whitespace-nowrap font-display text-[0.9375rem] font-bold leading-none",
            pick ? "text-gold-strong" : "text-foreground-soft",
          )}
        >
          <span aria-hidden>
            {f.preliminary ? "≈ " : ""}
            {pct(f.top === "home" ? f.home : f.top === "draw" ? f.draw : f.away, 0)}
          </span>
        </span>
      ) : null}
    </>
  );
}

/** «Por el título», «Por el ascenso»... under the teams (UX-397, lámina P18). The page of the match says it whole. */
export function StakeTag({ stake }: { stake: RoundDecides }) {
  return (
    <span
      data-testid="match-stake"
      data-stake={stake}
      className="inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-full bg-foreground/[0.07] px-2 text-micro font-semibold text-foreground-soft"
    >
      {stake === "title" ? <Trophy aria-hidden className="h-3 w-3 shrink-0" /> : null}
      {t(`matches.row.stake.${stake}`)}
    </span>
  );
}

/** «Derbi sevillano», «Superclásico» (UX-412): the match's own name, whole; a long one goes on to a second line, never cut. */
export function RivalryTag({ name }: { name: string }) {
  return (
    <span
      data-testid="match-rivalry"
      className="inline-flex min-h-5 max-w-full items-center rounded-[0.625rem] bg-foreground/[0.07] px-2 py-0.5 text-micro font-semibold leading-tight text-foreground-soft"
    >
      {name}
    </span>
  );
}
