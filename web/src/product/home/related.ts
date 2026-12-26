/** Which of the day's picks are the reader's, and why (closing plan 3.2; UX-506): it is said on the pick's own card (./MineChips). */
import type { RelatedPick, RelatedPicks } from "@/lib/api/v1/types_me_today";

/** The day's picks that are the reader's, by rank. */
export function mineByRank(
  picks: RelatedPicks | null | undefined,
): ReadonlyMap<number, RelatedPick> {
  return new Map((picks?.items ?? []).map((r) => [r.rank, r]));
}

/** Why a pick is the reader's, in the order a chip says it: their team, their player, their league, their market. */
export type MineKind = "team" | "player" | "league" | "market";

export interface MineReason {
  kind: MineKind;
  /** The team, player, league or market named (the ones that apply to this pick). */
  names: string[];
}

export function mineReasons(r: RelatedPick, marketLabel: string): MineReason[] {
  const out: MineReason[] = [];
  if (r.followed?.kind === "team") out.push({ kind: "team", names: r.followed.names });
  if (r.players && r.players.length > 0) out.push({ kind: "player", names: r.players });
  if (r.followed?.kind === "league") out.push({ kind: "league", names: r.followed.names });
  if (r.market_followed) out.push({ kind: "market", names: [marketLabel] });
  return out;
}
