/**
 * The queries of the player's sheets (BE-126) for the profile's tabs: one competition season at a time, the latest he played
 * until the reader chooses another. While the next choice loads, the last answer stays on screen (no jump).
 */
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { PlayerMatchesOut } from "@/lib/api/v1/types_playermatches";
import { ALL_LIMIT, type ChoiceRef } from "./playerSheet";

export function usePlayerSheet(playerId: string, choice: ChoiceRef | null, enabled = true) {
  return useQuery({
    ...live.playerMatches(playerId, choice?.competitionId, choice?.season),
    placeholderData: keepPreviousData,
    enabled,
  });
}

/** BE-133: his latest matches of every competition, one request for the form and for «Todas las competiciones». */
export function usePlayerSheetAll(playerId: string, enabled = true) {
  return useQuery({ ...live.playerMatchesAll(playerId, ALL_LIMIT), enabled });
}

/**
 * The sheet of one of his seasons as the profile names it (the competition's name and the season), for the shots of the
 * Resumen's «Temporada»: the latest one when it is that one, else the choice with that name and season; null while there
 * is none or it does not have that season. `pending`: whether it is still on its way (UX-383).
 */
export function useSheetNamed(
  playerId: string,
  name: string | null,
  season: number | null,
): { sheet: PlayerMatchesOut | null; pending: boolean } {
  const first = usePlayerSheet(playerId, null);
  const latest = first.data?.data ?? null;
  const same = latest?.competition && latest.competition.name === name && latest.season === season;
  const choice =
    !same && latest && name !== null && season !== null
      ? latest.choices.find((c) => c.competition.name === name && c.season === season)
      : undefined;
  const other = useQuery({
    ...live.playerMatches(playerId, choice?.competition.id, choice?.season),
    enabled: choice !== undefined,
  });
  if (same) return { sheet: latest, pending: false };
  if (!choice) return { sheet: null, pending: first.isPending };
  return { sheet: other.data?.data ?? null, pending: other.isPending };
}
