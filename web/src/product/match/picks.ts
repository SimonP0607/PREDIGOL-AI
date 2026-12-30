/** The match's picks as the Picks tab and the Resumen read them. */
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { useNoPrices, usePreviewParam } from "@/lib/auth/AuthProvider";
import { useHold } from "@/lib/useHold";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import type { MatchCtx } from "./context";

/** This match's qualified picks, each once, in the board's own order (value now first). */
export function matchPicks(
  board: { top: PickCardData[]; picks: PickCardData[] } | undefined,
  fixtureId: number,
): PickCardData[] {
  const seen = new Set<number>();
  const order = new Map((board?.picks ?? []).map((p, i) => [p.pick_id, i]));
  return [...(board?.top ?? []), ...(board?.picks ?? [])]
    .filter((p) => {
      if (p.fixture_id !== fixtureId || seen.has(p.pick_id)) return false;
      seen.add(p.pick_id);
      return true;
    })
    .sort((a, b) => (order.get(a.pick_id) ?? -1) - (order.get(b.pick_id) ?? -1));
}

export function useMatchPicks(ctx: MatchCtx) {
  const preview = usePreviewParam();
  return useQuery(live.productPicks({ hours: 168, fixture_id: Number(ctx.fixtureId) }, preview));
}

/**
 * The match's picks are still asked for, two seconds at most: on a phone they open the Resumen in play and after the match, and what goes
 * under them waits to know whether they are three cards or one line (UX-488). Same query as the panel; in «solo fútbol», none.
 */
export function usePicksPending(ctx: MatchCtx): boolean {
  const preview = usePreviewParam();
  const off = useNoPrices();
  const q = useQuery({
    ...live.productPicks({ hours: 168, fixture_id: Number(ctx.fixtureId) }, preview),
    enabled: !off,
  });
  return useHold(!off && q.isPending, ctx.fixtureId);
}

/** Whether it had picks before kick-off, once that is known. Same query as the panel; in «solo fútbol» it is not asked. */
export function useHadPicks(ctx: MatchCtx): boolean {
  const preview = usePreviewParam();
  const fixture = Number(ctx.fixtureId);
  const q = useQuery({
    ...live.productPicks({ hours: 168, fixture_id: fixture }, preview),
    enabled: !useNoPrices(),
  });
  return (q.data?.data?.started ?? []).some((p) => p.fixture_id === fixture);
}
