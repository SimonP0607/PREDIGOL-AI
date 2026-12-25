/**
 * True while something is still `pending`, for `ms` at most: what depends on it keeps its place instead of coming late and pushing the
 * rest of the page (UX-488). Past that time the page goes on without it. The wait starts again when `key` changes (another match).
 */
import { useEffect, useState } from "react";

/** Long enough for an answer on a poor signal, short enough not to leave a page waiting for one that does not come. */
export const HOLD_MS = 2_000;

export function useHold(pending: boolean, key = "", ms = HOLD_MS): boolean {
  const [over, setOver] = useState<string | null>(null);
  const holding = pending && over !== key;
  useEffect(() => {
    if (!holding) return;
    const id = window.setTimeout(() => setOver(key), ms);
    return () => window.clearTimeout(id);
  }, [holding, key, ms]);
  return holding;
}
