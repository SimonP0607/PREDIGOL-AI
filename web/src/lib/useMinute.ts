/**
 * The minute it is, for what counts down in minutes («en 25 min»): one clock for the whole page however many rows read it, and each
 * redrawn only when the minute changes.
 */
import { useSyncExternalStore } from "react";

const MINUTE_MS = 60_000;
/** The clock looks this often, so a row is never more than a moment behind the minute. */
const LOOK_MS = 10_000;

const readers = new Set<() => void>();
let clock: ReturnType<typeof setInterval> | undefined;

function subscribe(read: () => void): () => void {
  readers.add(read);
  clock ??= setInterval(() => readers.forEach((fn) => fn()), LOOK_MS);
  return () => {
    readers.delete(read);
    if (readers.size === 0) {
      clearInterval(clock);
      clock = undefined;
    }
  };
}

const minute = () => Math.floor(Date.now() / MINUTE_MS);

/** Minutes since the epoch, whole. */
export function useMinute(): number {
  return useSyncExternalStore(subscribe, minute, minute);
}
