import { EMPTY } from "@/lib/format";
import { formatDateTime, formatDateYear, formatRelative } from "@/lib/time";
import type { Dec } from "@/lib/api/v1/types";
import { localFixed, localPct } from "@/lib/i18n/format";

/** A decimal string from the API, for display. Null stays null. */
export function dec(value: Dec | null | undefined, digits = 2): string | null {
  if (value === null || value === undefined) return null;
  const n = Number(value);
  return Number.isFinite(n) ? localFixed(n, digits) : null;
}

export function decPct(value: Dec | number | null | undefined, digits = 1): string | null {
  if (value === null || value === undefined) return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? localPct(n, digits) : null;
}

export function ratio(value: number | null | undefined, digits = 0): string | null {
  if (value === null || value === undefined || Number.isNaN(value)) return null;
  return localPct(value, digits);
}

/** Date in the reader's time zone (the name is historical: it used to be UTC). */
export function utcDate(iso: string | null | undefined): string {
  if (!iso) return EMPTY;
  return formatDateYear(iso);
}

/** Date and time in the reader's time zone: every hour of the console is, so none says «GMT-5» beside it (UX-518). */
export function utcDateTime(iso: string | null | undefined): string {
  if (!iso) return EMPTY;
  return formatDateTime(iso);
}

/** "12 min ago" / "in 3 h" relative to now, in the reader's language. */
export function relative(iso: string | null | undefined, now: number = Date.now()): string {
  return formatRelative(iso, now);
}

/** The original English-only form, kept for tests that pin its output. */
export function relativeEn(iso: string | null | undefined, now: number = Date.now()): string {
  if (!iso) return EMPTY;
  const diff = new Date(iso).getTime() - now;
  const abs = Math.abs(diff);
  const m = Math.round(abs / 60_000);
  const unit =
    m < 1
      ? "just now"
      : m < 60
        ? `${m} min`
        : m < 48 * 60
          ? `${Math.round(m / 60)} h`
          : `${Math.round(m / 1440)} d`;
  if (unit === "just now") return unit;
  return diff < 0 ? `${unit} ago` : `in ${unit}`;
}

export function durationMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined) return EMPTY;
  if (ms < 1000) return `${ms} ms`;
  if (ms < 60_000) return `${localFixed(ms / 1000, 1)} s`;
  return `${Math.round(ms / 60_000)} min`;
}

export function shortHash(h: string | null | undefined, n = 12): string {
  return h ? h.slice(0, n) : EMPTY;
}

export function isoDay(d: Date): string {
  return d.toISOString().slice(0, 10);
}

/** A wait as a person reads it: 75 s -> "1 min 15 s"; 7,260 s -> "2 h 1 min". */
export function waitText(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "—";
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s} s`;
  const m = Math.floor(s / 60);
  if (m < 60) return s % 60 ? `${m} min ${s % 60} s` : `${m} min`;
  const h = Math.floor(m / 60);
  return m % 60 ? `${h} h ${m % 60} min` : `${h} h`;
}
