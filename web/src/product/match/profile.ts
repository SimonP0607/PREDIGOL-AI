/** How a pre-match profile figure reads (REVIEW PREDIGOL, point 5): null when no match carries its data. */
import { fmtPct, toNumber } from "@/lib/i18n/format";
import type { ProfileMetric, ProfileScope, ProfileValue } from "@/lib/api/v1/types_profile";
import { fmtDecimal } from "./model";

export function profileText(
  m: Pick<ProfileMetric, "key" | "kind">,
  v: ProfileValue,
): string | null {
  if (v.n === 0) return null;
  if (m.kind === "ratio") return `${v.count ?? 0}/${v.total ?? 0}`;
  const value = toNumber(v.value);
  if (value === null) return null;
  if (m.kind === "count") return `${v.count ?? 0} (${fmtPct(value, 0)})`;
  if (m.key === "possession") return fmtPct(value / 100, 0);
  return fmtDecimal(value, 2);
}

/**
 * The figures that are of the matches the block names: at least half of one side's say them. «Sin dato» twice in a row told nothing
 * (UX-557), and «6,00 córners, 2 de 10 con dato» is not how a team arrives (UX-559).
 */
export function toldMetrics(
  scope: Pick<ProfileScope, "metrics" | "home_matches" | "away_matches">,
): ProfileMetric[] {
  const told = (m: ProfileMetric, v: ProfileValue, matches: number) =>
    profileText(m, v) !== null && 2 * v.n >= matches;
  return scope.metrics.filter(
    (m) => told(m, m.home, scope.home_matches) || told(m, m.away, scope.away_matches),
  );
}
