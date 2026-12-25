/** The stretch of the membership the gold card draws (sheet U07): pure, so it is tested without a page. */
import type { MembershipSummary, MyPeriod } from "@/lib/api/v1/types_membership";

export interface Cover {
  from: string;
  to: string;
  /** How much of it has gone by, 0 to 100. */
  gone: number;
}

/**
 * From the start of the period that runs now to the end of the cover (a renewed membership goes on to its last period), and how
 * much has gone by. Null when none runs: a membership that ended, was suspended or has not begun has no bar to fill.
 */
export function coverNow(
  m: Pick<MembershipSummary, "state" | "ends_at">,
  periods: readonly MyPeriod[],
  now: number = Date.now(),
): Cover | null {
  if (!m.ends_at || !["trial", "active", "expiring", "renewed"].includes(m.state)) return null;
  const running = periods.find(
    (p) => Date.parse(p.starts_at) <= now && now < Date.parse(p.ends_at),
  );
  if (!running) return null;
  const from = Date.parse(running.starts_at);
  const to = Date.parse(m.ends_at);
  if (!(to > from)) return null;
  const gone = Math.round((100 * (now - from)) / (to - from));
  return { from: running.starts_at, to: m.ends_at, gone: Math.min(100, Math.max(0, gone)) };
}

/** The whole days of grace after the end; null when the server gives none. */
export function graceDays(m: Pick<MembershipSummary, "ends_at" | "grace_until">): number | null {
  if (!m.ends_at || !m.grace_until) return null;
  const days = Math.round((Date.parse(m.grace_until) - Date.parse(m.ends_at)) / 86_400_000);
  return days > 0 ? days : null;
}
