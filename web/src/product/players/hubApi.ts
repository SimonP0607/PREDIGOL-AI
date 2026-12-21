/**
 * The read of «Jugadores» (UX-339; BE-127), kept in the page's own lazy chunk rather than in `lib/api/v1/client.ts`: the first
 * visit's JS sits at its ceiling and cannot grow (UX-139).
 */
import { getJson } from "@/lib/api/v1/client";
import type { Envelope } from "@/lib/api/v1/types";
import type { PlayerLeadersOut } from "@/lib/api/v1/types_playerleaders";

const MINUTE = 60_000;

export const playersHubApi = {
  /** BE-127: the computed leaders of one competition season. 404 without a season with player statistics. */
  leaders: (competitionId: number, season?: number) => ({
    queryKey: ["v1", "player-leaders", competitionId, season ?? "newest"],
    queryFn: () =>
      getJson<Envelope<PlayerLeadersOut>>(`/competitions/${competitionId}/player-leaders`, {
        season,
        limit: 10,
      }),
    staleTime: 10 * MINUTE,
    retry: false,
  }),
};
