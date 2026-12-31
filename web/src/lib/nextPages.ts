/**
 * The first page of each kind opens as fast as the next ones (UX-614). A page's code comes when it is opened, and only then did it ask for
 * what it shows: on an ordinary phone, the first match opened from Partidos took 2.2 s, 1.6 of them waiting for 165 KB of code before
 * the API was asked anything. The second one takes half a second.
 *
 * Two things, each for one kind of reader:
 *  · who taps at once: while the code of that page comes, its first answers are asked for too (`askMeanwhile`, early.ts);
 *  · who reads a while first: when the page on the screen has nothing better to do, the code of the pages a reader opens next comes, one page
 *    at a time. Not where the reader asked for less data nor on a very slow network; on a slow one, only a match's.
 */
import type { AnyRouter } from "@tanstack/react-router";
import { askMeanwhile, READER_KEY } from "./early";
import { whenIdle } from "./onDemand";
import { quietly } from "./staleModule";

/** The pages opened from almost any other, the most opened first. */
export const NEXT_PAGES = [
  "/matches/$fixtureId",
  "/matches/",
  "/news/",
  "/picks/",
  "/competitions/$competitionId",
  "/teams/$teamId",
] as const;
/** What the page on the screen still brings for itself after it is drawn: its own parts, its pictures. */
export const AFTER_MS = 2_500;

interface Network {
  saveData?: boolean;
  effectiveType?: string;
}

/** How many of those pages this network can bring without the reader noticing. */
export function howMany(network: Network | undefined): number {
  if (network?.saveData || network?.effectiveType === "slow-2g" || network?.effectiveType === "2g")
    return 0;
  return network?.effectiveType === "3g" ? 1 : NEXT_PAGES.length;
}

type Listening = Pick<
  AnyRouter,
  "subscribe" | "getMatchedRoutes" | "loadRouteChunk" | "routesById"
>;

export function openFastTheFirst(
  router: Listening,
  later: (run: () => void) => unknown = (run) => window.setTimeout(() => whenIdle(run), AFTER_MS),
): void {
  if (typeof window === "undefined") return;
  const here = new Set<string>();
  let going: string | null = null;
  const kind = (pathname: string): string | undefined => router.getMatchedRoutes(pathname)[2]?.id;

  router.subscribe("onBeforeNavigate", ({ fromLocation, toLocation, pathChanged }) => {
    if (!fromLocation || !pathChanged) return;
    const page = kind(toLocation.pathname);
    const address = toLocation.pathname + toLocation.searchStr;
    if (!page || here.has(page) || going === address) return;
    going = address; // the same way said twice is asked for once
    askMeanwhile(address);
  });

  const bring = async (pages: readonly string[]): Promise<void> => {
    const [page, ...rest] = pages;
    if (!page) return;
    const route = router.routesById[page];
    if (route && !here.has(page)) {
      // one that does not come - no network, or a deploy took it off the server - says that neither would the rest
      if (!(await quietly(async () => router.loadRouteChunk(route)))) return;
      here.add(page);
    }
    whenIdle(() => void bring(rest));
  };
  let begun = false;
  router.subscribe("onResolved", ({ toLocation }) => {
    going = null;
    const page = kind(toLocation.pathname);
    if (page) here.add(page);
    if (begun || !signedIn() || toLocation.pathname.startsWith("/admin")) return;
    begun = true;
    const network = (navigator as Navigator & { connection?: Network }).connection;
    later(() => void bring(NEXT_PAGES.slice(0, howMany(network))));
  });
}

function signedIn(): boolean {
  try {
    return window.localStorage.getItem(READER_KEY) === "1";
  } catch {
    return false;
  }
}
