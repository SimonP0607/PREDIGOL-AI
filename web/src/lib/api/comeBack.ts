/**
 * The page comes back by itself (UX-362). A deploy restarts the API for some seconds and a phone loses its network in a tunnel:
 * whoever opened PrediGol just then stayed before «No pudimos conectar con PrediGol» until they pressed the button, with the server
 * already back. What failed because the API was not there is asked for again, while the page is on the screen, until it answers.
 *
 * Only one light question knocks at the door (UX-444). When every part of the page asked again by itself, each of them went back to its
 * silhouette for three seconds and then to its error, over and over, and a page with twenty of them sent a server that was starting up
 * eighty questions in fifteen seconds. Now what failed says so, still, until there is somebody to answer.
 */
import type { QueryClient } from "@tanstack/react-query";
import { LiveApiError, v1 } from "./v1/client";

export const EVERY_MS = 5_000;
/** After this many times with nobody at the door it is no restart: once every `SLOW_TICKS`. */
export const SOON_TIMES = 12;
/** A question that fails this many times with the API there is not waiting for it to start: once every `SLOW_TICKS` too. */
export const AGAIN_TIMES = 3;
export const SLOW_TICKS = 6;

/**
 * The API was not there to answer: no network, or its proxy found nobody. An answer of its own (a 404, a 500) is not asked for again,
 * nor is the proxy's 504, which says that the question itself takes too long.
 */
export function apiAway(error: unknown): boolean {
  return error instanceof LiveApiError && [0, 502, 503].includes(error.status);
}

function onScreen(): boolean {
  return typeof document === "undefined" || document.visibilityState !== "hidden";
}

/** Whether there is somebody to answer: the system's health, which the API gives from its last reading. */
async function health(): Promise<boolean> {
  try {
    await v1.health();
    return true;
  } catch (error) {
    return !apiAway(error);
  }
}

/** Watches a query client's failures; returns how to stop. */
export function askAgainWhenAway(
  client: QueryClient,
  visible: () => boolean = onScreen,
  there: () => Promise<boolean> = health,
): () => void {
  const cache = client.getQueryCache();
  const times = new Map<string, number>();
  let timer: ReturnType<typeof setTimeout> | null = null;
  let knocking = false;
  let ticks = 0;
  let away = 0;
  let stopped = false;
  const failed = () => cache.findAll({ type: "active", predicate: (q) => apiAway(q.state.error) });
  const tick = async () => {
    timer = null;
    if (knocking) return;
    if (failed().length === 0) {
      away = 0;
      return;
    }
    ticks += 1;
    const late = ticks % SLOW_TICKS === 0;
    const due = () =>
      failed().filter(
        (q) =>
          q.state.fetchStatus === "idle" && (late || (times.get(q.queryHash) ?? 0) < AGAIN_TIMES),
      );
    if (visible() && due().length > 0 && (away < SOON_TIMES || late)) {
      knocking = true;
      const open = await there();
      knocking = false;
      if (stopped) return;
      away = open ? 0 : away + 1;
      for (const q of open ? due() : []) {
        times.set(q.queryHash, (times.get(q.queryHash) ?? 0) + 1);
        void client.refetchQueries({ queryKey: q.queryKey, exact: true, type: "active" });
      }
    }
    wait();
  };
  const wait = () => {
    timer ??= setTimeout(() => void tick(), EVERY_MS);
  };
  const stop = cache.subscribe((event) => {
    if (event.type === "removed") times.delete(event.query.queryHash);
    if (event.type !== "updated") return;
    if (event.action.type === "success") times.delete(event.query.queryHash);
    else if (event.action.type === "error" && apiAway(event.action.error)) wait();
  });
  return () => {
    stopped = true;
    stop();
    if (timer) clearTimeout(timer);
  };
}
