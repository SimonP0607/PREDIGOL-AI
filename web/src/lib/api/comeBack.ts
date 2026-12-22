/**
 * The page comes back by itself (UX-362). A deploy restarts the API for some seconds and a phone loses its network in a tunnel:
 * whoever opened PrediGol just then stayed before «No hay conexión con el servidor» until they pressed the button, with the server
 * already back. What failed because the API was not there is asked for again, while the page is on the screen, until it answers.
 */
import type { QueryClient } from "@tanstack/react-query";
import { LiveApiError } from "./v1/client";

export const EVERY_MS = 5_000;
/** After this many times it is no restart: once every `SLOW_TICKS`. */
export const SOON_TIMES = 12;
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

/** Watches a query client's failures; returns how to stop. */
export function askAgainWhenAway(
  client: QueryClient,
  visible: () => boolean = onScreen,
): () => void {
  const cache = client.getQueryCache();
  const times = new Map<string, number>();
  let timer: ReturnType<typeof setTimeout> | null = null;
  let ticks = 0;
  const tick = () => {
    timer = null;
    const failed = cache.findAll({ type: "active", predicate: (q) => apiAway(q.state.error) });
    if (failed.length === 0) return;
    ticks += 1;
    if (visible())
      for (const q of failed) {
        const asked = times.get(q.queryHash) ?? 0;
        if (q.state.fetchStatus !== "idle") continue;
        if (asked >= SOON_TIMES && ticks % SLOW_TICKS !== 0) continue;
        times.set(q.queryHash, asked + 1);
        void client.refetchQueries({ queryKey: q.queryKey, exact: true, type: "active" });
      }
    wait();
  };
  const wait = () => {
    timer ??= setTimeout(tick, EVERY_MS);
  };
  const stop = cache.subscribe((event) => {
    if (event.type === "removed") times.delete(event.query.queryHash);
    if (event.type !== "updated") return;
    if (event.action.type === "success") times.delete(event.query.queryHash);
    else if (event.action.type === "error" && apiAway(event.action.error)) wait();
  });
  return () => {
    stop();
    if (timer) clearTimeout(timer);
  };
}
