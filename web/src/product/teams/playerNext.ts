/**
 * Lámina J02 «Próximo partido» (UX-348): whether he can play his team's next match, as contract C-09 says it (`GET /players/{id}/profile`)
 * - a state with its source and its date, never a probability of starting. Read in the profile's own chunk: the first visit's JS sits at
 * its ceiling (UX-139).
 */
import { getJson } from "@/lib/api/v1/client";
import type { Envelope, MatchSummary } from "@/lib/api/v1/types";
import { present, type Maybe } from "@/lib/api/v1/types_intelligence";

export interface PlayerState {
  status: "disponible" | "duda" | "baja" | "sancionado";
  /** Which source decides, the firmest first (AD-H05). */
  basis: "oficial" | "proveedor" | "dos_origenes" | "un_medio";
  source: string;
  known_at: string;
  fixture_id: number;
}

/** C-09, only what his page reads of it. */
export interface PlayerProfileAnswer {
  player: { availability: Maybe<PlayerState> } | null;
}

export const playerNextApi = {
  profile: (id: string) => ({
    queryKey: ["v1", "player-profile", id],
    queryFn: () => getJson<Envelope<PlayerProfileAnswer | null>>(`/players/${id}/profile`),
    staleTime: 5 * 60_000,
    retry: false,
  }),
};

/** The first match of the list still to be played. */
export function nextOf(
  upcoming: readonly MatchSummary[] | null | undefined,
  now: number = Date.now(),
): MatchSummary | null {
  return (upcoming ?? []).find((m) => Date.parse(m.kickoff_at) > now) ?? null;
}

/**
 * His state for that very match; null when the contract has none or speaks of another one. «disponible» only says that he is not in the
 * provider's report: it is not said of a player his page already calls out or doubtful (a period with its end still to come).
 */
export function stateFor(
  answer: PlayerProfileAnswer | null | undefined,
  fixtureId: number,
  absent: boolean,
): PlayerState | null {
  const state = present(answer?.player?.availability);
  if (!state || state.fixture_id !== fixtureId) return null;
  return state.status === "disponible" && absent ? null : state;
}
