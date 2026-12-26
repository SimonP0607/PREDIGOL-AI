/**
 * PrediGol's forecast as a reader gets it (UX-505): who wins and what of the goals, five lines of one shape - the name, its bar and its
 * whole percent - instead of a board for each market with its own seal, its own explanation and its own hour. The figures are the ones
 * the API sends for each market, none computed; of a market of two answers, the likelier one, and the other is what is left up to 100.
 *
 * What a figure rests on is said once, under them. One that is not calibrated says so on its line, never hidden among the rest.
 */
import { useState, type ReactNode } from "react";
import { TeamLogo } from "@/components/football/Logos";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import type { ForecastMarket, ForecastOutcome } from "@/lib/api/v1/types_forecast";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t, translateOr } from "@/lib/i18n";
import { fmtLine, fmtPct, toNumber } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { iconCounts, iconsAllowed, sideOf } from "@/product/explain/iconArray";
import { ProbabilityIcons } from "@/product/explain/ProbabilityIcons";
import { barPercent, outcomeLabel } from "./forecast";
import type { Sides } from "./intelligence";
import { MoreButton } from "./ui";

export interface Crests {
  home: string | null | undefined;
  away: string | null | undefined;
}

/** One line: whose it is, how likely and its bar. The likeliest of its market in the brand's green and in bold. */
function Line({
  mark,
  label,
  outcome,
  likely,
  preliminary,
}: {
  mark?: ReactNode;
  label: string;
  outcome: ForecastOutcome;
  likely: boolean;
  preliminary: boolean;
}) {
  return (
    <li
      data-testid="forecast-outcome"
      data-selection={outcome.selection}
      data-likely={likely ? "true" : "false"}
      className="grid grid-cols-[minmax(0,9.5rem)_minmax(0,1fr)_2.75rem] items-center gap-3 @max-[18rem]:grid-cols-[minmax(0,1fr)_2.75rem]"
    >
      <span className="flex min-w-0 items-center gap-2 text-sm">
        {mark}
        <span className={cn("min-w-0 break-words leading-snug", likely && "font-semibold")}>
          {label}
          {preliminary ? (
            <span className="block text-caption font-normal text-warning">
              {t("match.forecast.short.preliminary")}
            </span>
          ) : null}
        </span>
      </span>
      <span
        aria-hidden
        className="h-2 overflow-hidden rounded-full bg-muted/70 @max-[18rem]:hidden"
      >
        <span
          className={cn(
            "block h-full rounded-full",
            likely ? "bg-primary" : "bg-muted-foreground/45",
          )}
          style={{ width: `${barPercent(outcome.probability)}%` }}
        />
      </span>
      <span
        className={cn(
          "numeric text-right text-sm tabular-nums",
          likely ? "font-bold text-foreground" : "text-muted-foreground",
        )}
      >
        {fmtPct(outcome.probability, 0)}
      </span>
    </li>
  );
}

function likeliest(market: ForecastMarket): ForecastOutcome | null {
  return (
    market.outcomes.find((o) => o.likely) ??
    [...market.outcomes].sort(
      (a, b) => (toNumber(b.probability) ?? 0) - (toNumber(a.probability) ?? 0),
    )[0] ??
    null
  );
}

/** «Más de 2,5 goles», «Marcan los dos»: the answer says its market too, so that the line reads alone. */
function answerText(market: ForecastMarket, outcome: ForecastOutcome, sides: Sides): string {
  return translateOr(
    `match.forecast.short.${market.market}.${outcome.selection}`,
    outcomeLabel(market, outcome, sides),
    { line: fmtLine(market.line) },
  );
}

function Heading({ children, right }: { children: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-2 flex min-h-6 items-center justify-between gap-3">
      <h3 className="text-caption font-semibold text-muted-foreground">{children}</h3>
      {right}
    </div>
  );
}

export function ForecastShort({
  markets,
  sides,
  crests,
  icons,
}: {
  markets: readonly ForecastMarket[];
  sides: Sides;
  crests?: Crests | undefined;
  icons: boolean;
}) {
  const noPrices = useNoPrices();
  const result = markets.find((m) => m.market === "1X2") ?? null;
  const others = markets.filter((m) => m !== result);
  const counts = result && icons && iconsAllowed(result) ? iconCounts(result.outcomes) : null;
  const [asIcons, setAsIcons] = useState(false);
  const home = result?.outcomes.find((o) => sideOf(o.selection) === "home");
  const preliminary = (m: ForecastMarket) => m.calibration !== "CALIBRATED";
  const notes = [
    markets.some((m) => !preliminary(m)) ? t("match.forecast.short.basis") : null,
    markets.some(preliminary) ? t("match.forecast.short.preliminaryNote") : null,
  ].filter(Boolean);
  const best = result ? likeliest(result) : null;
  return (
    <div className="@container space-y-4" data-testid="forecast-markets">
      {result ? (
        <section
          data-testid="forecast-market"
          data-market={result.market}
          data-calibration={result.calibration}
          data-guide="match-forecast"
        >
          <Heading
            right={
              counts ? (
                <MoreButton
                  onClick={() => setAsIcons((v) => !v)}
                  testId={asIcons ? "forecast-view-bars" : "forecast-view-icons"}
                >
                  {t(asIcons ? "match.forecast.short.bars" : "match.forecast.short.icons")}
                </MoreButton>
              ) : null
            }
          >
            {t("match.forecast.short.who")}
          </Heading>
          {asIcons && counts ? (
            <ProbabilityIcons
              counts={counts}
              home={sides.home}
              away={sides.away}
              figure={home ? fmtPct(home.probability, 0) : ""}
            />
          ) : (
            <ul className="space-y-2.5">
              {result.outcomes.map((o) => {
                const side = sideOf(o.selection);
                return (
                  <Line
                    key={o.selection}
                    outcome={o}
                    likely={o === best}
                    preliminary={preliminary(result) && o === best}
                    label={side === "draw" ? t("common.draw") : sides[side as "home" | "away"]}
                    mark={
                      side === "draw" ? (
                        <span aria-hidden className="h-5 w-5 shrink-0" />
                      ) : (
                        <TeamLogo
                          src={crests?.[side as "home" | "away"]}
                          name={sides[side as "home" | "away"]}
                          size={20}
                        />
                      )
                    }
                  />
                );
              })}
            </ul>
          )}
        </section>
      ) : null}
      {others.length > 0 ? (
        <section>
          <Heading>{t("match.forecast.short.goals")}</Heading>
          <ul className="space-y-2.5">
            {others.map((m) => {
              const o = likeliest(m);
              return o ? (
                <Line
                  key={`${m.market}-${m.line}`}
                  outcome={o}
                  likely
                  preliminary={preliminary(m)}
                  label={answerText(m, o, sides)}
                />
              ) : null;
            })}
          </ul>
        </section>
      ) : null}
      <p className="text-caption leading-snug text-muted-foreground" data-testid="forecast-basis">
        {t("match.forecast.short.is")}{" "}
        {noPrices ? null : (
          <>
            {t("match.forecast.short.picks")}{" "}
            <GlossaryTerm term="pick">{t("match.forecast.short.picksWord")}</GlossaryTerm>.{" "}
          </>
        )}
        {notes.join(" ")}
      </p>
    </div>
  );
}
