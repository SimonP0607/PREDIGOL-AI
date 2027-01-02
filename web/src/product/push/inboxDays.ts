/**
 * «Avisos» grouped by day (UX-250, decision C-02) and, in a day, by match (UX-594), pure. It lives apart from `inbox.ts` (which the
 * bell in the top bar loads on every visit) so the first visit's JS does not carry it (UX-139): only the page of Avisos imports it.
 */
import type { InboxItem, InboxMatch } from "@/lib/api/v1/types_inbox";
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
export function groupByDay<T extends { at: string }>(
  items: readonly T[],
  now: number = Date.now(),
): { day: NoticeDay; items: T[] }[] {
  const by = new Map<NoticeDay, T[]>();
  for (const item of items) {
    const d = noticeDay(item.at, now);
    by.set(d, [...(by.get(d) ?? []), item]);
  }
  return ORDER.filter((d) => by.has(d)).map((day) => ({ day, items: by.get(day)! }));
}

/** What is drawn as one thing: a match with everything that was told of it, or the notices between two matches, in one card. */
export type InboxCard =
  | { kind: "match"; key: string; at: string; match: InboxMatch; items: InboxItem[] }
  | { kind: "list"; key: string; at: string; items: InboxItem[] };

/**
 * Everything told of a match together, where its newest notice is (UX-594): one that was told a single thing stays a notice like the rest.
 * Of the others, the ones that follow each other share a card. `items` comes newest first; a match the server did not send is told as before.
 */
export function cardsOf(
  items: readonly InboxItem[],
  matches: readonly InboxMatch[],
  now: number = Date.now(),
): InboxCard[] {
  const known = new Map(matches.map((m) => [m.fixture_id, m]));
  const told = new Map<number, InboxItem[]>();
  for (const item of items) {
    if (item.match_id !== null && item.line && known.has(item.match_id))
      told.set(item.match_id, [...(told.get(item.match_id) ?? []), item]);
  }
  const cards: InboxCard[] = [];
  const done = new Set<number>();
  for (const item of items) {
    const all = item.match_id === null || !item.line ? undefined : told.get(item.match_id);
    if (all && all.length > 1) {
      if (done.has(item.match_id!)) continue;
      done.add(item.match_id!);
      cards.push({
        kind: "match",
        key: `m${item.match_id}`,
        at: item.at,
        match: known.get(item.match_id!)!,
        items: all,
      });
      continue;
    }
    const last = cards.at(-1);
    if (last?.kind === "list" && noticeDay(last.at, now) === noticeDay(item.at, now))
      last.items.push(item);
    else cards.push({ kind: "list", key: `n${item.id}`, at: item.at, items: [item] });
  }
  return cards;
}
