/**
 * A page that opens, opens at its top (UX-493). When an address names a place, the router leaves the scroll to that place; but a match
 * writes its tab there («#postmatch», «#markets»), which is no element of the page, and so the match opened as far down as the page
 * the reader came from: 1,468 px below its score from a parlay of Mis picks. A page the reader comes back to keeps the scroll the
 * router gives it back, and one whose place does exist goes to it, as always.
 */
import type { AnyRouter, RouterHistory } from "@tanstack/react-router";

export function openAtTop(router: {
  history: Pick<RouterHistory, "subscribe">;
  subscribe: AnyRouter["subscribe"];
}): void {
  if (typeof window === "undefined") return;
  let returning = false;
  router.history.subscribe(({ action }) => {
    returning = action.type !== "PUSH" && action.type !== "REPLACE";
  });
  // before any effect of the page: what brings a market or a pick into view still has the last word
  router.subscribe("onRendered", ({ pathChanged, toLocation }) => {
    if (returning || !pathChanged || !toLocation.hash) return;
    if (document.getElementById(toLocation.hash)) return;
    window.scrollTo(0, 0);
  });
}
