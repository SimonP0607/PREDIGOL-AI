/**
 * What a row of the list says of a match besides who plays and when: each side's chance of winning in PrediGol's forecast (contract
 * IA-231), and under the teams, only when there is something to say, the «Pick» mark, a likely draw, what the match is for and the name
 * of a derby. Nothing is computed here: the shares are the ones the match's own page shows, and a match with no forecast (or an
 * incomplete one) shows none - never a gap filled in. The words of a forecast are read whole by a screen reader (sr-only).
 */
import { Crown, Trophy } from "lucide-react";
import type { RoundDecides } from "@/lib/api/v1/types";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { pct } from "@/lib/format";
import type { Chances } from "./FixtureLine";
import type { MatchItem } from "./model";
import { rowHasPick, type RowForecast } from "./rowForecast";

const whole = (x: number) => pct(x, 0);

/** The words of a forecast, for a screen reader: the three shares, the likeliest and, if it is one, that it is preliminary. */
export function forecastWords(f: RowForecast, home: string, away: string): string {
  const shares = [
    `${home} ${whole(f.home)}`,
    `${t("common.draw")} ${whole(f.draw)}`,
    `${away} ${whole(f.away)}`,
  ].join(", ");
  const top = t("matches.row.top", {
    what: f.top === "draw" ? t("common.draw") : f.top === "home" ? home : away,
    pct: whole(f.top === "home" ? f.home : f.top === "draw" ? f.draw : f.away),
  });
  return [
    `${t("matches.row.chances")}: ${shares}`,
    top,
    f.preliminary ? t("match.forecast.uncalibrated") : null,
  ]
    .filter(Boolean)
    .join(". ");
}

/** The two numbers at the right of the teams: «≈» before them while the forecast is a preliminary one (the list's own note says so). */
export function chancesOf(f: RowForecast): Chances {
  const mark = f.preliminary ? "≈ " : "";
  return { home: mark + whole(f.home), away: mark + whole(f.away), top: f.top };
}

/** The «Pick» mark: what PrediGol recommends is gold. In «solo fútbol» or a pause (PM-14-07) the pick goes and the forecast stays. */
export function PickTag({ item }: { item: MatchItem }) {
  const noPrices = useNoPrices();
  if (noPrices || !rowHasPick(item)) return null;
  return (
    <span
      data-testid="match-pick"
      className="inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-full bg-gold-soft px-2 text-micro font-semibold text-gold-strong"
    >
      <Crown aria-hidden className="h-3 w-3 shrink-0" />
      {t("matches.row.pick")}
    </span>
  );
}

/** When the draw is the likeliest of the three, neither team's number says it: it is said under them. */
export function DrawTag({ forecast }: { forecast: RowForecast }) {
  if (forecast.top !== "draw") return null;
  return (
    <span
      aria-hidden
      data-testid="match-likely-draw"
      className="inline-flex h-5 items-center whitespace-nowrap rounded-full bg-foreground/[0.07] px-2 text-micro font-semibold text-foreground-soft"
    >
      {t("matches.row.draw", { pct: whole(forecast.draw) })}
    </span>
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
