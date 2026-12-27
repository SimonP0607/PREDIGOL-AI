/**
 * «Hoy · Mañana · Pasado mañana» (plan de correcciones UX, AP-C01; audit C1): the day of Cuotas, with the matches each has.
 * The server cuts the day on the Bogota calendar, so each tab shows a different list; before, the buttons only changed how many
 * hours were asked and the first twenty rows were the same in the three.
 */
import { Segmented } from "@/components/ui/segmented";
import { t } from "../oddsText";
import type { DayKey, OddsDay } from "../data/model";
import { DAY_KEYS } from "./state";

export function dayLabel(day: DayKey): string {
  return day === "today"
    ? t("oddspage.day.today")
    : day === "tomorrow"
      ? t("oddspage.day.tomorrow")
      : t("oddspage.day.day_after");
}

/** The first day after `from` that has prices, for «Ver mañana (12)» where today has none; null when none has. */
export function nextDayWithPrices(
  from: DayKey,
  days: readonly OddsDay[] | undefined,
): OddsDay | null {
  if (!days) return null;
  const at = DAY_KEYS.indexOf(from);
  return days.find((d) => DAY_KEYS.indexOf(d.key) > at && d.fixtures > 0) ?? null;
}

export function DayTabs({
  value,
  days,
  onChange,
}: {
  value: DayKey;
  /** The matches of each day; none while they load: the names alone. */
  days: readonly OddsDay[] | undefined;
  onChange: (day: DayKey) => void;
}) {
  const count = (day: DayKey) => days?.find((d) => d.key === day)?.fixtures;
  return (
    <Segmented<DayKey>
      label={t("oddspage.day.label")}
      value={value}
      testId="odds-day"
      onChange={onChange}
      options={DAY_KEYS.map((day) => {
        const n = count(day);
        return {
          value: day,
          label: (
            <>
              {dayLabel(day)}
              {n === undefined ? null : (
                // on the narrowest phones (or with the phone's large letters) the three days alone: with their counts they
                // went past the page (UX-484); a screen reader still hears them
                <span
                  aria-hidden
                  className="numeric text-caption font-medium opacity-80 max-[355px]:hidden"
                >
                  {n}
                </span>
              )}
            </>
          ),
          // read as «Hoy, 12 partidos»: the number alone would be a number without a noun
          ...(n === undefined ? {} : { name: t("oddspage.day.count", { count: n }) }),
        };
      })}
    />
  );
}
