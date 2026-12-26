/** The matches of a competition by the reader's day, in the order they come (UX-511). */
import type { MatchSummary } from "@/lib/api/v1/types";
import { dayKey } from "@/lib/time";

export interface MatchDay {
  key: string;
  /** The kick-off that names the day. */
  at: string;
  matches: MatchSummary[];
}

export function byDay(rows: readonly MatchSummary[]): MatchDay[] {
  const days = new Map<string, MatchDay>();
  for (const m of rows) {
    const key = dayKey(m.kickoff_at);
    const day = days.get(key);
    if (day) day.matches.push(m);
    else days.set(key, { key, at: m.kickoff_at, matches: [m] });
  }
  return [...days.values()];
}

/** The first days, whole, until they hold at least as many matches as asked. */
export function wholeDays(days: readonly MatchDay[], atLeast: number): MatchDay[] {
  let n = 0;
  const out: MatchDay[] = [];
  for (const d of days) {
    if (n >= atLeast) break;
    out.push(d);
    n += d.matches.length;
  }
  return out;
}
