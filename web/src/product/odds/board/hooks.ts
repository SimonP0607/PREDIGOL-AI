/** The small pieces of state of Cuotas: the prices that moved since the last update, and what a screen reader was last told. */
import { useCallback, useContext, useEffect, useRef, useState } from "react";
import type { SlipLeg } from "@/product/records/model";
import { SlipContext } from "@/product/records/slipContext";
import { slipAnnouncement } from "../data/legs";
import type { BoardPages, OddsBoardRow } from "../data/model";
import { priceMap, priceMoves, type Move } from "../data/rows";

export interface PriceMoves {
  /** The prices that changed in the last update: their arrow stays until the next one. */
  moves: ReadonlyMap<string, Move>;
  /** Grows with every update that moved something: it replays the one tint. */
  version: number;
}

const NO_MOVES: PriceMoves = { moves: new Map(), version: 0 };

/**
 * Which prices moved between two updates of the SAME markets of the same day (`board`). Another board starts afresh: a draw-no-bet «Home»
 * is not the «Home» of who wins.
 */
export function usePriceMoves(
  rows: readonly OddsBoardRow[],
  board: string,
  updatedAt: number,
): PriceMoves {
  const held = useRef<{ board: string; at: number; prices: Map<string, number> } | null>(null);
  const [state, setState] = useState<PriceMoves>(NO_MOVES);
  useEffect(() => {
    const prices = priceMap(rows);
    const before = held.current;
    if (before && before.board === board && updatedAt <= before.at) return;
    held.current = { board, at: updatedAt, prices };
    if (!before || before.board !== board) {
      setState((s) => (s.moves.size ? { moves: new Map(), version: s.version } : s));
      return;
    }
    const moves = priceMoves(before.prices, prices);
    setState((s) =>
      moves.size ? { moves, version: s.version + 1 } : s.moves.size ? { ...s, moves } : s,
    );
  }, [rows, board, updatedAt]);
  return state;
}

/** What a screen reader is told (aria-live): the same words twice are said twice. */
export function useAnnouncer(): [string, (message: string) => void] {
  const [said, setSaid] = useState({ text: "", n: 0 });
  const announce = useCallback(
    (text: string) => setSaid((s) => ({ text: s.n % 2 ? text : `${text}\u200b`, n: s.n + 1 })),
    [],
  );
  return [said.text, announce];
}

const NO_LEGS: readonly SlipLeg[] = [];

/** Every selection in or out of «Mi parlay» said through `announce`, with its words and how many there are now. */
export function useSlipAnnouncer(announce: (message: string) => void): void {
  const slip = useContext(SlipContext);
  const legs = slip?.legs ?? NO_LEGS;
  const before = useRef(legs);
  useEffect(() => {
    const message = slipAnnouncement(before.current, legs);
    before.current = legs;
    if (message) announce(message);
  }, [legs, announce]);
}

/** A board read to its end: a day with more matches than one answer holds goes on by itself, unless an answer fails. */
export function useWhole(board: BoardPages, on: boolean): void {
  const { hasNextPage, isFetchingNextPage, isError, fetchNextPage } = board;
  const next = useRef(fetchNextPage);
  useEffect(() => {
    next.current = fetchNextPage;
  });
  useEffect(() => {
    if (on && hasNextPage && !isFetchingNextPage && !isError) next.current();
  }, [on, hasNextPage, isFetchingNextPage, isError]);
}
