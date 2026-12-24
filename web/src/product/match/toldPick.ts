/**
 * Which pick's whole justification the page tells under the match's picks (UX-431, láminas P22): the card in view where there is room for one;
 * where several are in view, the one the reader touches, and until then the one the link named or the first that has a justification.
 */
import { useState } from "react";
import type { PickWhy } from "@/lib/api/v1/types_product";
import { fullWhy, type FullWhy } from "@/product/picks/fullWhy";

/** How a card stands to the justification told under it. */
export interface ToldBelow {
  chosen: boolean;
  /** Tells this one instead; null when it is the match's only pick. */
  choose: (() => void) | null;
}

interface Explained {
  pick_id: number;
  why?: PickWhy | null;
}

export function toldPickId(
  picks: readonly Explained[],
  full: ReadonlyMap<number, FullWhy>,
  asked: number | null,
  named: number | null,
): number | null {
  const here = (id: number | null) => (picks.some((p) => p.pick_id === id) ? id : null);
  return here(asked) ?? here(named) ?? picks.find((p) => full.has(p.pick_id))?.pick_id ?? null;
}

export function useToldPick<P extends Explained>(picks: readonly P[], named: number | null) {
  const [asked, setAsked] = useState<number | null>(null);
  const full = new Map(
    picks.flatMap((p) => {
      const why = fullWhy(p.why);
      return why ? [[p.pick_id, why] as const] : [];
    }),
  );
  const id = toldPickId(picks, full, asked, named);
  const pick = picks.find((p) => p.pick_id === id);
  const why = pick && full.get(pick.pick_id);
  return {
    told: pick && why ? { pick, why } : null,
    several: picks.length > 1,
    /** Null for a card without a whole justification: it keeps its own look. */
    below: (pickId: number): ToldBelow | null =>
      full.has(pickId)
        ? { chosen: pickId === id, choose: picks.length > 1 ? () => setAsked(pickId) : null }
        : null,
    /** The band's view: with one card in view, its text is the one under it. */
    onView: (first: number, last: number) => {
      const only = first === last ? picks[first] : undefined;
      if (only) setAsked(only.pick_id);
    },
  };
}
