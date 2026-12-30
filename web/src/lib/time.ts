/**
 * Times in the reader's own time zone.
 *
 * The database and the API speak UTC; nothing here changes a stored instant. The
 * reader's IANA zone (their account preference, else what the browser reports) only
 * decides how an instant is SHOWN and which instants make up "today".
 */
import { getDisplay } from "@/lib/display";
import { getLocale, intlTag, translate } from "@/lib/i18n";

let zone = "UTC";

export function setTimeZone(next: string): void {
  zone = isValidTimeZone(next) ? next : "UTC";
}

export function getTimeZone(): string {
  return zone;
}

export function detectTimeZone(): string {
  try {
    const z = Intl.DateTimeFormat().resolvedOptions().timeZone;
    return z && isValidTimeZone(z) ? z : "UTC";
  } catch {
    return "UTC";
  }
}

export function isValidTimeZone(name: string): boolean {
  if (!name) return false;
  try {
    new Intl.DateTimeFormat("en-GB", { timeZone: name });
    return true;
  } catch {
    return false;
  }
}

/** Every IANA zone the browser knows, for the profile picker. */
export function listTimeZones(): string[] {
  const intl = Intl as unknown as { supportedValuesOf?: (key: string) => string[] };
  const zones = intl.supportedValuesOf?.("timeZone") ?? [];
  const base = zones.length
    ? zones
    : ["UTC", "Europe/Madrid", "America/Bogota", "America/New_York"];
  return base.includes("UTC") ? base : ["UTC", ...base];
}

const cache = new Map<string, Intl.DateTimeFormat>();
function dtf(options: Intl.DateTimeFormatOptions, tz: string = zone, tag: string = intlTag()) {
  const key = `${tag}|${tz}|${JSON.stringify(options)}`;
  let f = cache.get(key);
  if (!f) {
    f = new Intl.DateTimeFormat(tag, { timeZone: tz, ...options });
    cache.set(key, f);
  }
  return f;
}

function toDate(value: string | number | Date): Date {
  return value instanceof Date ? value : new Date(value);
}

const DASH = "—";
function guard(value: string | number | Date | null | undefined): Date | null {
  if (value === null || value === undefined || value === "") return null;
  const d = toDate(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

/**
 * How the clock is written: 24 hours («18:00») unless the reader chose 12 («6:00 p. m.») in their profile (plan maestro
 * UX/UI 2026, decision 8) - here, and nowhere else: it changes how an hour is written, never the hour, its zone or what
 * is computed from it (offsetMinutes below keeps its own 24-hour clock: it calculates, it does not write).
 */
export type HourCycle = "h23" | "h12";

/** The clock every hour on a screen is written with. */
export function hourCycle(): HourCycle {
  return getDisplay().time_format === "12h" ? "h12" : "h23";
}

/**
 * 18:00 - the one formatter of an hour (plan maestro UX/UI 2026, PR-10): every hour on a screen, alone or after a date
 * (formatDateTime, formatKickoff), is written by it.
 */
export function formatTime(
  value: string | number | Date | null | undefined,
  tz: string = zone,
): string {
  const d = guard(value);
  if (!d) return DASH;
  if (hourCycle() === "h23")
    return dtf({ hour: "2-digit", minute: "2-digit", hourCycle: "h23" }, tz).format(d);
  // 12 hours, short and in one piece: «2:31 pm» in either language (Spanish would write «2:31 p. m.», which breaks in
  // two lines wherever an hour has a narrow column), the hour and its half never apart
  const parts = dtf(
    { hour: "numeric", minute: "2-digit", hourCycle: "h12" },
    tz,
    "en-US",
  ).formatToParts(d);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  return `${get("hour")}:${get("minute")}\u00a0${get("dayPeriod").toLowerCase()}`;
}

/** sáb 4 oct / Sat 4 Oct */
export function formatDate(
  value: string | number | Date | null | undefined,
  tz: string = zone,
): string {
  const d = guard(value);
  return d ? dtf({ weekday: "short", day: "numeric", month: "short" }, tz).format(d) : DASH;
}

/** 4 oct */
export function formatDay(
  value: string | number | Date | null | undefined,
  tz: string = zone,
): string {
  const d = guard(value);
  return d ? dtf({ day: "numeric", month: "short" }, tz).format(d) : DASH;
}

/** An hour of the wall («22:00», as the API writes the quiet hours) in the reader's own format: «22:00» or «10:00 pm» (UX-515). */
export function wallClock(hhmm: string): string {
  return formatTime(`1970-01-01T${hhmm.slice(0, 5)}:00Z`, "UTC");
}

/** 4 oct 2026 */
export function formatDateYear(
  value: string | number | Date | null | undefined,
  tz: string = zone,
): string {
  const d = guard(value);
  return d ? dtf({ day: "numeric", month: "short", year: "numeric" }, tz).format(d) : DASH;
}

/** A day further from today than this says its year: the rule of the image a match is shared with (`share_card.FAR`). */
const FAR = 180 * 86_400_000;

/** sábado, 4 de octubre; far from today, with its year: viernes, 13 de enero de 2023 (UX-503) */
export function formatDateLong(
  value: string | number | Date | null | undefined,
  tz: string = zone,
  now: number = Date.now(),
): string {
  const d = guard(value);
  if (!d) return DASH;
  const day = { weekday: "long", day: "numeric", month: "long" } as const;
  const far = Math.abs(d.getTime() - now) > FAR;
  return dtf(far ? { ...day, year: "numeric" } : day, tz).format(d);
}

/** 4 oct 18:00 */
export function formatDateTime(
  value: string | number | Date | null | undefined,
  tz: string = zone,
): string {
  const d = guard(value);
  return d ? `${dtf({ day: "numeric", month: "short" }, tz).format(d)} ${formatTime(d, tz)}` : DASH;
}

/** The zone's short name at that instant: CEST, GMT-5, UTC. */
export function zoneAbbrev(value: string | number | Date = Date.now(), tz: string = zone): string {
  const d = toDate(value);
  const part = dtf({ timeZoneName: "short" }, tz, "en-GB")
    .formatToParts(d)
    .find((p) => p.type === "timeZoneName");
  return part?.value ?? tz;
}

/**
 * The zone in words, in the reader's language (plan UX, A1, defect F09: "America/Bogota" on screen): "hora estándar
 * de Colombia (GMT-5)", "Central European Time (GMT+1)"; just the offset where the zone has no name ("GMT+0").
 */
export function zoneName(tz: string = zone, value: string | number | Date = Date.now()): string {
  const d = toDate(value);
  const part = (style: "longGeneric" | "long" | "shortOffset") => {
    try {
      return dtf({ timeZoneName: style }, tz)
        .formatToParts(d)
        .find((p) => p.type === "timeZoneName")?.value;
    } catch {
      return undefined;
    }
  };
  const offset = part("shortOffset");
  const name = part("long") ?? part("longGeneric");
  if (name && offset && !/^(GMT|UTC)[+\-−]?[\d:]*$/.test(name)) return `${name} (${offset})`;
  return offset ?? tz;
}

/** "YYYY-MM-DD" of the instant, in the zone. */
export function dayKey(value: string | number | Date, tz: string = zone): string {
  const parts = dtf(
    { year: "numeric", month: "2-digit", day: "2-digit" },
    tz,
    "en-CA",
  ).formatToParts(toDate(value));
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "00";
  return `${get("year")}-${get("month")}-${get("day")}`;
}

export function todayKey(tz: string = zone, now: number = Date.now()): string {
  return dayKey(now, tz);
}

export function shiftDay(key: string, days: number): string {
  const [y, m, d] = key.split("-").map(Number) as [number, number, number];
  const t = new Date(Date.UTC(y, m - 1, d + days));
  return t.toISOString().slice(0, 10);
}

/** Minutes the zone is ahead of UTC at that instant (Madrid in summer: +120, Bogotá: −300). */
export function offsetMinutes(instant: number, tz: string = zone): number {
  const parts = dtf(
    {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    },
    tz,
    "en-CA",
  ).formatToParts(new Date(instant));
  const get = (t: string) => Number(parts.find((p) => p.type === t)?.value ?? "0");
  const asUtc = Date.UTC(
    get("year"),
    get("month") - 1,
    get("day"),
    get("hour"),
    get("minute"),
    get("second"),
  );
  return Math.round((asUtc - Math.floor(instant / 1000) * 1000) / 60_000);
}

/** The UTC instant of a local wall-clock time in the zone (DST-safe). */
export function zonedInstant(key: string, hour = 0, minute = 0, tz: string = zone): number {
  const [y, m, d] = key.split("-").map(Number) as [number, number, number];
  const guess = Date.UTC(y, m - 1, d, hour, minute);
  let instant = guess - offsetMinutes(guess, tz) * 60_000;
  // Re-check at the candidate: across a DST change the offset differs from the guess's.
  const again = guess - offsetMinutes(instant, tz) * 60_000;
  if (again !== instant) instant = again;
  return instant;
}

/** [start, end) of a local day as UTC ISO strings - what the API is asked for. */
export function dayBounds(key: string, tz: string = zone): { from: string; to: string } {
  return {
    from: new Date(zonedInstant(key, 0, 0, tz)).toISOString(),
    to: new Date(zonedInstant(shiftDay(key, 1), 0, 0, tz)).toISOString(),
  };
}

/** "today" | "tomorrow" | "yesterday" | null, in the zone. */
export function relativeDay(
  value: string | number | Date,
  tz: string = zone,
  now: number = Date.now(),
): "today" | "tomorrow" | "yesterday" | null {
  const k = dayKey(value, tz);
  const today = todayKey(tz, now);
  if (k === today) return "today";
  if (k === shiftDay(today, 1)) return "tomorrow";
  if (k === shiftDay(today, -1)) return "yesterday";
  return null;
}

const WEEK = 7 * 86_400_000;
/** Over a week ahead: a league may not have said the hour yet (UX-582). */
export const isFar = (value: string | Date, now: number = Date.now()): boolean =>
  toDate(value).getTime() - now > WEEK;

/** Hoy 18:00 · Mañana 20:30 · sáb 4 oct 18:00 - and over a week ahead, the day alone (UX-582). */
export function formatKickoff(
  value: string | null | undefined,
  tz: string = zone,
  now: number = Date.now(),
): string {
  const d = guard(value);
  if (!d) return DASH;
  const rel = relativeDay(d, tz, now);
  const day = rel ? translate(`common.day.${rel}`) : formatDate(d, tz);
  return isFar(d, now) ? day : `${day} ${formatTime(d, tz)}`;
}

/** The same inside a sentence: «Cuota de hoy 9:31», where «Hoy» is no name (UX-479). A date is left as its language writes it. */
export function formatKickoffInside(
  value: string | null | undefined,
  tz: string = zone,
  now: number = Date.now(),
): string {
  const text = formatKickoff(value, tz, now);
  const d = guard(value);
  return d && relativeDay(d, tz, now) ? text.charAt(0).toLowerCase() + text.slice(1) : text;
}

const relative = new Map<string, Intl.RelativeTimeFormat>();

/** One per language, like every other formatter: a list says dozens of these at once (UX-489). A day is said whole: "3 días", not "3 d". */
function relativeFormat(style: "short" | "long" = "short"): Intl.RelativeTimeFormat {
  const key = `${intlTag()}|${style}`;
  let f = relative.get(key);
  if (!f)
    relative.set(key, (f = new Intl.RelativeTimeFormat(intlTag(), { numeric: "auto", style })));
  return f;
}

/** Days from one day of the calendar to another, «2026-12-26» to «2026-12-28» is 2. */
function daysFrom(from: string, to: string): number {
  return Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000);
}

/** "hace 5 min" / "en 3 h" / "5 min ago" in the reader's language; from a day on, by the reader's calendar: "ayer", "hace 3 días" (UX-574). */
export function formatRelative(
  value: string | number | Date | null | undefined,
  now: number = Date.now(),
): string {
  const d = guard(value);
  if (!d) return DASH;
  const diff = d.getTime() - now;
  const abs = Math.abs(diff);
  const rtf = relativeFormat();
  if (abs < 45_000) return translate("common.justNow");
  if (abs < 3_600_000) return rtf.format(Math.round(diff / 60_000), "minute");
  // what is to come counts down in hours for two days: «empieza en 30 h»
  if (abs < (diff < 0 ? 24 : 48) * 3_600_000)
    return rtf.format(Math.round(diff / 3_600_000), "hour");
  return relativeFormat("long").format(-daysFrom(dayKey(d), todayKey(zone, now)), "day");
}

export function currentLocaleTag(): string {
  return intlTag(getLocale());
}
