/**
 * The data of Cuotas on the API (plan Cuotas, UX-069): each member of `OddsData` on the react-query options of `lib/api/v1/queries` (BE-011).
 * The envelopes are opened, an open page reads again every five minutes unless the reader paused it (WCAG 2.2.2), and the answer before
 * stays on screen while another day or line loads (the page dims it). Every reader shares the server's cache.
 */
import {
  keepPreviousData,
  useInfiniteQuery,
  useQuery,
  type UseQueryResult,
} from "@tanstack/react-query";
import { useMemo } from "react";
import { live } from "@/lib/api/v1/queries";
import type { Envelope } from "@/lib/api/v1/types";
import type {
  OddsBoardQuery,
  OddsMovementQuery,
  OddsPeriod,
} from "@/lib/api/v1/types_odds_explorer";
import { useAuth } from "@/lib/auth/AuthProvider";
import { followSet, type FollowSet } from "@/product/favorites/follow";
import { useMyPlaces } from "@/product/houses/useMyPlaces";
import type {
  BoardPages,
  BoardQuery,
  OddsData,
  FamiliesQuery,
  LiveOptions,
  Loadable,
  MovementQuery,
} from "./model";

/** How often an open page reads again: a match's prices are read every half hour at most, and the page asks for a whole day at once. */
export const REFRESH_MS = 5 * 60_000;

const PERIODS: ReadonlySet<string> = new Set<OddsPeriod>(["FT", "1H", "2H", "INTERVAL"]);

function periodOf(period: string): OddsPeriod | undefined {
  return PERIODS.has(period) ? (period as OddsPeriod) : undefined;
}

function interval(o: LiveOptions): number | false {
  return o.paused ? false : REFRESH_MS;
}

/** GET /odds/board's parameters (the cursor is the hook's): by league, the order the page groups it in. */
export function boardParams(q: BoardQuery): OddsBoardQuery {
  return {
    day: q.day,
    market: q.market,
    period: periodOf(q.period),
    line: q.line,
    sort: "competition",
    limit: q.limit,
    // left out unless it is asked: the answer every reader shares stays the same one
    ...(q.houses ? { houses: true } : {}),
  };
}

/** GET /odds/fixtures/{id}/movement's parameters: without a line, the market's main one. */
export function movementParams(q: MovementQuery): OddsMovementQuery {
  return { market: q.market, period: periodOf(q.period), line: q.line ?? undefined };
}

/** A react-query answer as the page reads it, the envelope opened. */
export function opened<T>(r: UseQueryResult<Envelope<T>>): Loadable<T> {
  return {
    data: r.data?.data,
    isPending: r.isPending,
    isError: r.isError,
    error: r.error,
    isFetching: r.isFetching,
    isPlaceholderData: r.isPlaceholderData,
    updatedAt: r.dataUpdatedAt,
    refetch: () => void r.refetch(),
  };
}

/** The data layer of the page (a module constant: the page calls its members as hooks, in the same order). */
export const API_ODDS_DATA: OddsData = {
  useFamilies(q, o) {
    const r = useQuery({
      ...live.oddsFamilies({ day: q.day }),
      enabled: o.enabled,
      placeholderData: keepPreviousData,
      refetchInterval: interval(o),
    });
    return opened(r);
  },

  useBoard(q, o): BoardPages {
    const r = useInfiniteQuery({
      ...live.oddsBoardPages(boardParams(q)),
      enabled: o.enabled,
      placeholderData: keepPreviousData,
      refetchInterval: interval(o),
    });
    const pages = useMemo(() => r.data?.pages.map((p) => p.data), [r.data]);
    return {
      data: pages,
      isPending: r.isPending,
      isError: r.isError,
      error: r.error,
      isFetching: r.isFetching,
      isPlaceholderData: r.isPlaceholderData,
      updatedAt: r.dataUpdatedAt,
      refetch: () => void r.refetch(),
      hasNextPage: r.hasNextPage,
      isFetchingNextPage: r.isFetchingNextPage,
      fetchNextPage: () => void r.fetchNextPage(),
    };
  },

  useMovement(fixtureId, q, enabled) {
    return opened(useQuery({ ...live.oddsMovement(fixtureId, movementParams(q)), enabled }));
  },

  useFollow(): FollowSet | null {
    // «Mis equipos y ligas» is a reader's: the owner's account and personalisation off have none
    const reader = useAuth().user?.role === "USER";
    const favorites = useQuery({ ...live.favorites, enabled: reader });
    return useMemo(() => (reader ? followSet(favorites.data) : null), [reader, favorites.data]);
  },

  usePlaces: useMyPlaces,
};
