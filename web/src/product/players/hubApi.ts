/**
 * The reads of «Jugadores» (UX-339, UX-373; BE-127), kept in the page's own lazy chunk rather than in `lib/api/v1/client.ts`: the
 * first visit's JS sits at its ceiling and cannot grow (UX-139). A 404 - no player statistics in that season - is not retried.
 */
import { keepPreviousData } from "@tanstack/react-query";
import { getJson } from "@/lib/api/v1/client";
import type { Envelope } from "@/lib/api/v1/types";
import type { PlayerLeadersOut } from "@/lib/api/v1/types_playerleaders";
import type {
  PlayerHighlightsOut,
  SeasonPlayersOut,
  SeasonSort,
} from "@/lib/api/v1/types_seasonplayers";
import type { PlayerFilters } from "./hubModel";

const MINUTE = 60_000;
export const PAGE = 20;

export interface HubFilters extends PlayerFilters {
  team: number | null;
}

const asked = (f: HubFilters) => ({
  team_id: f.team ?? undefined,
  position: f.position ?? undefined,
  nationality: f.nationality ?? undefined,
});

export const playersHubApi = {
  /** The leaders of the newest season with player statistics, among the players the filters keep. */
  leaders: (competitionId: number, f: HubFilters) => ({
    queryKey: ["v1", "player-leaders", competitionId, f.team, f.position, f.nationality],
    queryFn: () =>
      getJson<Envelope<PlayerLeadersOut>>(`/competitions/${competitionId}/player-leaders`, {
        ...asked(f),
        limit: PAGE,
      }),
    staleTime: 10 * MINUTE,
    retry: false,
    placeholderData: keepPreviousData,
  }),
  /** The table of the season's players, twenty at a time. */
  table: (competitionId: number, f: HubFilters, sort: SeasonSort) => ({
    queryKey: ["v1", "season-players", competitionId, f.team, f.position, f.nationality, sort],
    queryFn: ({ pageParam }: { pageParam: number }) =>
      getJson<Envelope<SeasonPlayersOut>>(`/competitions/${competitionId}/season-players`, {
        ...asked(f),
        sort,
        limit: PAGE,
        offset: pageParam || undefined,
      }),
    initialPageParam: 0,
    getNextPageParam: (last: Envelope<SeasonPlayersOut>, pages: Envelope<SeasonPlayersOut>[]) => {
      const shown = pages.reduce((n, p) => n + p.data.rows.length, 0);
      return last.data.rows.length > 0 && shown < (last.meta.total ?? 0) ? shown : undefined;
    },
    staleTime: 10 * MINUTE,
    retry: false,
    placeholderData: keepPreviousData,
  }),
  /** The best rated of the competition's latest round. */
  highlights: (competitionId: number) => ({
    queryKey: ["v1", "player-highlights", competitionId],
    queryFn: () =>
      getJson<Envelope<PlayerHighlightsOut>>(`/competitions/${competitionId}/player-highlights`),
    staleTime: 5 * MINUTE,
    retry: false,
  }),
};
