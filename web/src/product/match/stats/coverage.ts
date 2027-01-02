/**
 * What C-16 says of a match's blocks, for the Match Center's new pieces (plan PM, block 10: PM-10-01 «aparece solo con estadísticas
 * de equipo de nivel B o superior»). C-16 answers only while `FBI_AVAILABILITY` is on: off, or while it has not answered, a piece
 * falls back to the match's own data (it is drawn only when every figure it needs is there). Nothing here decides a level - it reads
 * what `fbi.coverage.resolve` already decided.
 */
import { useQuery } from "@tanstack/react-query";
import { useAvailabilityOn } from "@/lib/auth/AuthProvider";
import { live } from "@/lib/api/v1/queries";
import type {
  BlockAvailability,
  CoverageLevel,
  MatchAvailability,
} from "@/lib/api/v1/types_availability";
import type { MatchCenter } from "@/lib/api/v1/types_center";
import { present } from "@/lib/api/v1/types_intelligence";

/** The C-16 keys of a match's blocks (`fbi.coverage.resolve.BLOCKS`). */
export type MatchBlockKey =
  | "events"
  | "lineups"
  | "team_stats"
  | "shots_on_target"
  | "fouls"
  | "xg"
  | "player_stats"
  | "referee";

/**
 * Whether C-16 lets a block be drawn: true at A or B with the datum delivered, false otherwise, null when C-16 said nothing of it
 * (off, not answered, or the block not measured) - the caller then decides from the match's own data.
 */
export function blockAllows(
  blocks: readonly BlockAvailability[] | null | undefined,
  key: MatchBlockKey,
): boolean | null {
  const block = blocks?.find((b) => b.key === key);
  if (!block) return null;
  const level = present(block.level);
  if (level === null || block.reason === "sin_medir") return null;
  return block.exists && (level === "A" || level === "B");
}

/**
 * The blocks the match itself has brought, whatever C-16 says of its competition (UX-646). C-16 learns of a match the night after it is
 * played and grades the whole competition: of a cup that has nothing in its first rounds, a match of the last ones said «Esta competición
 * no ofrece alineaciones, estadísticas de partido…» with its figures on the Resumen and its line-ups nowhere. Both line-ups or none: one
 * side alone is not a tab (PM-14-02).
 */
export function broughtBy(
  center: Pick<MatchCenter, "lineups" | "statistics" | "players"> | null | undefined,
): ReadonlySet<MatchBlockKey> {
  const brought = new Set<MatchBlockKey>();
  if (!center) return brought;
  const { lineups, statistics, players } = center;
  if (lineups?.status === "ok" && lineups.data.length > 1) brought.add("lineups");
  if (statistics?.status === "ok" && statistics.data.length > 0) brought.add("team_stats");
  if (players?.status === "ok" && players.data.length > 0) brought.add("player_stats");
  return brought;
}

/** What C-16 says of a match (its blocks and markets), or null while it is off or has not answered. */
export function useMatchAvailability(fixtureId: string): MatchAvailability | null {
  const on = useAvailabilityOn();
  const q = useQuery({ ...live.matchAvailability(fixtureId), enabled: on, retry: false });
  if (!on) return null;
  return present(q.data?.data?.match) ?? null;
}

/** C-16 is being asked about the match for the first time: what it decides is not known yet. */
export function useAvailabilityPending(fixtureId: string): boolean {
  const on = useAvailabilityOn();
  return useQuery({ ...live.matchAvailability(fixtureId), enabled: on, retry: false }).isLoading;
}

/** The blocks C-16 gives for a match, or null while it is off or has not answered. */
export function useMatchBlocks(fixtureId: string): BlockAvailability[] | null {
  return useMatchAvailability(fixtureId)?.blocks ?? null;
}

/**
 * The level C-16 gives a block, when it measured it (null: not said, not measured). A level D block is one the competition does not
 * deliver at all - the tab or block that rests on it has nothing to show there.
 */
export function blockLevel(
  blocks: readonly BlockAvailability[] | null | undefined,
  key: MatchBlockKey,
): CoverageLevel | null {
  const block = blocks?.find((b) => b.key === key);
  if (!block || block.reason === "sin_medir") return null;
  return present(block.level);
}
