/** When a wait is long, and who says so: see `Loading` (UX-443). */
import { useEffect, useState, useSyncExternalStore, type RefObject } from "react";

export const SLOW_AFTER = 8_000;

/** Who has waited too long, in order: the first one speaks, and when it leaves, the next. */
export function slowLine() {
  let line: readonly symbol[] = [];
  const listeners = new Set<() => void>();
  const set = (next: readonly symbol[]) => {
    line = next;
    for (const tell of listeners) tell();
  };
  return {
    join: (who: symbol) => set([...line, who]),
    leave: (who: symbol) => {
      if (line.includes(who)) set(line.filter((x) => x !== who));
    },
    speaks: (who: symbol) => line[0] === who,
    subscribe: (tell: () => void) => {
      listeners.add(tell);
      return () => {
        listeners.delete(tell);
      };
    },
  };
}

const page = slowLine();

/** Whether this part has waited more than eight seconds and is the one that says it. What this screen does not draw keeps out of it. */
export function useSlow(part: RefObject<HTMLElement | null>): boolean {
  const [me] = useState(() => Symbol("waiting"));
  useEffect(() => {
    const timer = setTimeout(() => {
      if (part.current?.getClientRects().length) page.join(me);
    }, SLOW_AFTER);
    return () => {
      clearTimeout(timer);
      page.leave(me);
    };
  }, [me, part]);
  return useSyncExternalStore(
    page.subscribe,
    () => page.speaks(me),
    () => false,
  );
}
