/**
 * An answer the server gave at once while it makes another (UX-609; backend `fbi.api.cache`, the header `x-predigol-refreshing`). The page
 * shows it, and asks for it once more a moment later: nobody waits for a board that was there a minute ago, and nobody keeps the old one.
 */
import type { QueryClient } from "@tanstack/react-query";

export const REFRESHING = "x-predigol-refreshing";
/** What the server takes to make another: the slowest board took 3.3 s in the busiest hour of the day, and most take less than one. */
export const AGAIN_MS = 2500;

const old = new WeakSet<object>();
let tell: (() => void) | null = null;

const mark = (data: unknown): data is object => typeof data === "object" && data !== null;

/** Whether this answer, or a page of this list, is the one there was. */
export function isOld(data: unknown): boolean {
  if (!mark(data)) return false;
  const pages = (data as { pages?: unknown }).pages;
  return old.has(data) || (Array.isArray(pages) && pages.some((page) => isOld(page)));
}

/** Written on an answer as it came, or on what a page makes of it: whoever shows it asks again a moment later. */
export function noteRefreshing(answer: unknown): void {
  if (!mark(answer)) return;
  old.add(answer);
  tell?.();
}

/** From here on, what is on the screen and came with that mark is asked for once more, all that came together at the same time. */
export function askAgainForTheOld(
  client: QueryClient,
  later: (run: () => void, ms: number) => unknown = (run, ms) => setTimeout(run, ms),
): void {
  let waiting = false;
  tell = () => {
    if (waiting) return;
    waiting = true;
    later(() => {
      waiting = false;
      const shown = client.getQueryCache().findAll({ predicate: (q) => isOld(q.state.data) });
      for (const { state, queryKey } of shown) {
        // once: if the other one is not ready even then, the page's own rhythm brings it
        const data = state.data as { pages?: object[] };
        for (const answer of [data, ...(data.pages ?? [])]) old.delete(answer);
        void client.invalidateQueries({ queryKey, exact: true });
      }
    }, AGAIN_MS);
  };
}
