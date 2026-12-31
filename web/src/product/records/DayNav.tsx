/**
 * The day of the picks, clear at a glance (REVIEW PREDIGOL, point 12): which day it is - Hoy, Ayer or its
 * date - with the arrows to the day before and after, the last seven days one tap away, and what the day's
 * set came to once its matches are played.
 *
 * Láminas K01 y K08 (auditoría correctiva, 6-dic-2026): the strip of days is the page's, in its header - at the right of
 * «Picks» at a desk, under it on a phone - with the chosen day always in sight; the day's date and what its set came to go
 * with the set, under «Picks de hoy».
 */
import { useEffect, useRef } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { useScrollCue } from "@/lib/scrollCue";
import { t } from "@/lib/i18n";
import { localFixed } from "@/lib/i18n/format";
import {
  currentLocaleTag,
  formatDateLong,
  getTimeZone,
  offsetMinutes,
  shiftDay,
  zoneName,
} from "@/lib/time";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { daySummary, stripDays, summaryText } from "./days";

const ZONE = "America/Bogota";

function at(day: string): string {
  return `${day}T12:00:00Z`;
}

/** «vie», «Sat»: the weekday of a picks' day, in Bogotá. */
function weekday(day: string): string {
  return new Intl.DateTimeFormat(currentLocaleTag(), { weekday: "short", timeZone: ZONE })
    .format(new Date(at(day)))
    .replace(".", "");
}

function word(day: string, today: string): string | null {
  if (day === today) return t("records.dayNav.today");
  if (day === shiftDay(today, -1)) return t("records.dayNav.yesterday");
  if (day === shiftDay(today, 1)) return t("records.dayNav.tomorrow");
  return null;
}

export function DayStrip({
  day,
  today,
  onDay,
  ahead = 0,
  className,
}: {
  day: string;
  today: string;
  onDay: (day: string) => void;
  /** How many days to come there are to look at: Picks has the forecasts of the next ones (UX-617). */
  ahead?: number;
  className?: string | undefined;
}) {
  const strip = useRef<HTMLUListElement>(null);
  useScrollCue(strip);
  // The chosen day in sight (lámina K01): on a phone the seven tiles do not fit and «Hoy», the last, opened out of view. With days to come
  // it goes in the middle, so that tomorrow is in sight too (UX-617).
  useEffect(() => {
    const list = strip.current;
    const chosen = list?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!list || !chosen) return;
    const box = list.getBoundingClientRect();
    const tile = chosen.getBoundingClientRect();
    if (ahead > 0) {
      list.scrollLeft += tile.left + tile.width / 2 - (box.left + box.width / 2);
    } else if (tile.right > box.right) list.scrollLeft += tile.right - box.right + 4;
    else if (tile.left < box.left) list.scrollLeft -= box.left - tile.left + 4;
  }, [day, ahead]);
  const arrow =
    "tap relative inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-border-strong transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-30";
  // Seven days as tiles, oldest first (sheets K01 and K08) - the last ones, or some gone by and some to come -: the word or the weekday over the
  // day's number. The whole date stays on each tile's name and over the set (DayFacts), never cut.
  const days = stripDays(day, today, ahead);
  return (
    <nav aria-label={t("records.dayNav.label")} className={className} data-testid="daily-nav">
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          className={arrow}
          aria-label={t("records.dayNav.previous")}
          onClick={() => onDay(shiftDay(day, -1))}
          data-testid="daily-prev"
        >
          <ChevronLeft aria-hidden className="h-5 w-5" />
        </button>
        <ul
          ref={strip}
          aria-label={t("records.dayNav.jump")}
          className="scroll-strip flex min-w-0 flex-1 gap-1.5 px-0.5 py-1"
        >
          {days.map((d) => {
            const selected = d === day;
            return (
              <li key={d} className="min-w-[3.75rem] flex-1">
                <button
                  type="button"
                  aria-pressed={selected}
                  onClick={() => onDay(d)}
                  data-testid="daily-day"
                  className={cn(
                    "tap-y relative flex w-full flex-col items-center rounded-card border px-2 py-2 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    selected
                      ? "border-primary/60 bg-primary/12 text-primary"
                      : "border-border bg-card text-foreground hover:border-border-strong",
                  )}
                >
                  <span
                    className={cn(
                      "text-micro font-semibold first-letter:uppercase",
                      selected ? "text-primary" : "text-muted-foreground",
                    )}
                  >
                    {word(d, today) ?? weekday(d)}
                  </span>
                  <span className="numeric font-display text-lg font-bold leading-tight">
                    {Number(d.slice(8, 10))}
                  </span>
                  <span className="sr-only">, {formatDateLong(at(d), ZONE)}</span>
                </button>
              </li>
            );
          })}
        </ul>
        <button
          type="button"
          className={arrow}
          aria-label={t("records.dayNav.next")}
          onClick={() => onDay(shiftDay(day, 1))}
          disabled={day >= shiftDay(today, ahead)}
          data-testid="daily-next"
        >
          <ChevronRight aria-hidden className="h-5 w-5" />
        </button>
      </div>
    </nav>
  );
}

/** «jueves»: a day whose date is already in the title of its set. */
function longWeekday(day: string): string {
  return new Intl.DateTimeFormat(currentLocaleTag(), { weekday: "long", timeZone: ZONE }).format(
    new Date(at(day)),
  );
}

/**
 * The chosen day and what its set came to, on one line under its title (UX-510): the date of today and yesterday, whose title says the
 * word; only the weekday of an older one, whose title says the date. Bogotá's zone when the reader's clock is elsewhere.
 */
export function DayFacts({
  day,
  today,
  items,
}: {
  day: string;
  today: string;
  items: readonly DailyItem[];
}) {
  const sum = daySummary(items);
  return (
    <div className="space-y-1" data-testid="daily-facts">
      <p
        className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-caption tabular-nums text-muted-foreground"
        aria-live="polite"
      >
        <span className="first-letter:uppercase">
          {word(day, today) ? formatDateLong(at(day), ZONE) : longWeekday(day)}
        </span>
        {sum.count > 0 ? (
          <>
            <span aria-hidden>·</span>
            <span data-testid="daily-summary">{summaryText(sum)}</span>
          </>
        ) : null}
        {sum.units !== null ? (
          <span
            className={cn(
              "rounded-md px-1.5 py-0.5 font-semibold",
              sum.units > 0
                ? "bg-positive-soft text-positive"
                : sum.units < 0
                  ? "bg-negative-soft text-negative"
                  : "bg-elevated text-foreground",
            )}
          >
            {t("records.dayNav.units", {
              units: `${sum.units > 0 ? "+" : ""}${localFixed(sum.units, 2)}`,
            })}
          </span>
        ) : null}
      </p>
      {/* The picks' day is Bogotá's (plan UX, A1, F09): said so to a reader whose clock is not on its time. */}
      {offsetMinutes(Date.now(), getTimeZone()) !== offsetMinutes(Date.now(), ZONE) ? (
        <p className="text-caption text-muted-foreground" data-testid="daily-zone">
          {t("records.dayNav.zone", { zone: zoneName(ZONE) })}
        </p>
      ) : null}
    </div>
  );
}
