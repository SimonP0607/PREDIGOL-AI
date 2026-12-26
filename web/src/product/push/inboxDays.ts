/**
 * «Avisos» grouped by day (UX-250, decision C-02), pure. It lives apart from `inbox.ts` (which the bell in the top bar
 * loads on every visit) so the first visit's JS does not carry it (UX-139): only the page of Avisos imports it.
 */
import type { InboxItem } from "@/lib/api/v1/types_inbox";
import { dayKey, formatDate, formatRelative, formatTime, shiftDay, todayKey } from "@/lib/time";

/** From how many notices on the page offers its filters: a handful is read whole. */
export const FILTERS_FROM = 8;

export type NoticeDay = "today" | "yesterday" | "week" | "earlier";

/**
 * Which group of the list a notice belongs to, by the days of the reader's own time zone (the one of their profile, not the device's):
 * Hoy · Ayer · Esta semana (the six days before yesterday) · Antes. A date that cannot be read goes to «Antes».
 */
export function noticeDay(at: string, now: number = Date.now()): NoticeDay {
  const moment = Date.parse(at);
  if (Number.isNaN(moment)) return "earlier";
  const day = dayKey(moment);
  const today = todayKey(undefined, now);
  if (day >= today) return "today"; // a notice stamped a few seconds ahead is still today
  if (day === shiftDay(today, -1)) return "yesterday";
  return day >= shiftDay(today, -7) ? "week" : "earlier";
}

/** When it came, in what its group leaves to say: «hace 2 h» today, its hour yesterday, its day before that. */
export function noticeWhen(at: string, now: number = Date.now()): string {
  const day = noticeDay(at, now);
  if (day === "today") return formatRelative(at, now);
  return day === "yesterday" ? formatTime(at) : formatDate(at);
}

const ORDER: readonly NoticeDay[] = ["today", "yesterday", "week", "earlier"];

/** The list grouped by day, groups in that order, each one in the order the server sent (newest first); an empty group is left out. */
export function groupByDay(
  items: readonly InboxItem[],
  now: number = Date.now(),
): { day: NoticeDay; items: InboxItem[] }[] {
  const by = new Map<NoticeDay, InboxItem[]>();
  for (const item of items) {
    const d = noticeDay(item.at, now);
    by.set(d, [...(by.get(d) ?? []), item]);
  }
  return ORDER.filter((d) => by.has(d)).map((day) => ({ day, items: by.get(day)! }));
}
