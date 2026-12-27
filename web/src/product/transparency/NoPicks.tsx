/**
 * The days without picks (plan UX, A12; UX-516), said as they are: while nothing has been published, how many options of how many
 * matches PrediGol went through and what was missing; afterwards, how many of the last days had none. Below, what was missing most
 * and, folded, each day with its reason. Counts only: never an option, its odds or how it would have ended.
 */
import type { ReactNode } from "react";
import { CalendarX2 } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { NoPickDays, Transparency } from "@/lib/api/v1/types_transparency";
import { MethodologyLink } from "./MethodologyLink";
import { dayText, intText, matchesOf, missingOf } from "./model";
import { Block } from "./parts";

function Missing({ days }: { days: NoPickDays }) {
  const missing = missingOf(days);
  if (missing.length === 0) return null;
  return (
    <div data-testid="transparency-missing">
      <h3 className="text-sm font-semibold">{t("transparency.days.missing")}</h3>
      <ul className="mt-1 divide-y divide-border">
        {missing.map(([key, n]) => (
          <li
            key={key}
            className="flex items-baseline justify-between gap-3 py-2 text-sm"
            data-missing={key}
          >
            <span className="min-w-0">{t(`transparency.days.${key}`)}</span>
            <span className="numeric shrink-0 whitespace-nowrap font-semibold">
              {t("transparency.days.count", { count: n })}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function DayList({ days }: { days: NoPickDays }) {
  if (days.items.length === 0) return null;
  return (
    <details
      className="group rounded-control border border-border"
      data-testid="transparency-day-list"
    >
      <summary className="flex min-h-11 cursor-pointer items-center px-3 text-sm font-semibold text-primary">
        {t("transparency.days.list", { count: days.items.length })}
      </summary>
      <ul className="divide-y divide-border border-t border-border">
        {days.items.map((d) => (
          <li key={d.day} className="space-y-0.5 px-3 py-2 text-sm" data-testid="transparency-day">
            <p className="flex items-baseline justify-between gap-3">
              <span className="font-semibold">{dayText(d.day)}</span>
              <span className="numeric text-right text-caption text-muted-foreground">
                {[
                  d.matches > 0
                    ? t("transparency.days.matches", { count: d.matches, n: intText(d.matches) })
                    : null,
                  d.measured > 0
                    ? t("transparency.days.options", { count: d.measured, n: intText(d.measured) })
                    : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </p>
            <p className="text-muted-foreground">
              {t(
                d.stop
                  ? `transparency.days.stops.${d.stop}`
                  : `transparency.days.reasons.${d.reason}`,
              )}
            </p>
          </li>
        ))}
      </ul>
    </details>
  );
}

/** While nothing has been published: the plain statement of it, with what PrediGol went through to say so. */
export function NoPicksYet({ data, className }: { data: Transparency; className?: string }) {
  const { days, evaluation: ev } = data;
  const matches = matchesOf(days);
  return (
    <Block
      id="picks"
      title={t("transparency.none.title")}
      subtitle={
        days.measured > 0 && matches > 0
          ? t("transparency.none.body", {
              days: intText(days.without),
              options: intText(days.measured),
              matches: intText(matches),
            })
          : t("transparency.none.bodyShort")
      }
      icon={<CalendarX2 className="h-4 w-4" />}
      className={className}
    >
      <div className="grid gap-4 lg:grid-cols-2 lg:gap-6">
        <Missing days={days} />
        <div className="space-y-3">
          {ev.markets > 0 ? (
            <p className="text-sm" data-testid="transparency-beat">
              {t(ev.passed_markets > 0 ? "transparency.none.beat" : "transparency.none.beatNone", {
                markets: intText(ev.markets),
                passed: intText(ev.passed_markets),
              })}
            </p>
          ) : null}
          <p>
            <MethodologyLink />
          </p>
        </div>
      </div>
      <DayList days={days} />
    </Block>
  );
}

/** Once there are picks: how many of the last days had none, and why. */
export function DaysBlock({ data }: { data: Transparency }): ReactNode {
  const { days } = data;
  if (days.days === 0) return null;
  return (
    <Block id="days" title={t("transparency.days.title")} icon={<CalendarX2 className="h-4 w-4" />}>
      <p
        className={cn("text-sm", days.without > 0 && "font-semibold")}
        data-testid="transparency-days-summary"
      >
        {days.without === 0
          ? t("transparency.days.allPicked", { days: intText(days.days) })
          : t("transparency.days.summary", {
              without: intText(days.without),
              days: intText(days.days),
            })}
      </p>
      {days.without > 0 ? (
        <>
          <Missing days={days} />
          <DayList days={days} />
        </>
      ) : null}
    </Block>
  );
}
