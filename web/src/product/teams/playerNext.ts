/**
 * Lámina J02 «Próximo partido» (UX-348): whether he can play his team's next match, as contract C-09 says it (`GET /players/{id}/profile`)
 * - a state with its source and its date, never a probability of starting. Read in the profile's own chunk: the first visit's JS sits at
 * its ceiling (UX-139).
 */
import { getJson } from "@/lib/api/v1/client";
import type { Envelope, MatchSummary, Section } from "@/lib/api/v1/types";
import type { PlayerDetail } from "@/lib/api/v1/types_center";
import { present, type Maybe } from "@/lib/api/v1/types_intelligence";

export interface PlayerState {
  status: "disponible" | "duda" | "baja" | "sancionado";
  /** Which source decides, the firmest first (AD-H05). */
  basis: "oficial" | "proveedor" | "dos_origenes" | "un_medio";
  source: string;
  known_at: string;
  fixture_id: number;
}

/** Who he is, in the light answer. */
export interface PlayerHeader {
  id: number;
  name: string;
  age: Maybe<number>;
  nationality: Maybe<string>;
  position: Maybe<string>;
  club: Maybe<{ id: number; name: string }>;
}

/** C-09, only what his page reads of it. */
export interface PlayerProfileAnswer {
  player: { availability: Maybe<PlayerState>; header?: PlayerHeader } | null;
}

const nothingYet = <T>(): Section<T[]> => ({ status: "empty", data: [], reason: null });

/**
 * Who he is, to draw his page's head while his matches are added up (UX-614): this answer takes a third of a second, and the whole one two
 * to four when he has hundreds of matches and nobody had opened him in a while. His photo and his height come with the whole one.
 */
export function whoHeIs(h: PlayerHeader): { d: PlayerDetail; age: number | null } {
  const club = present(h.club);
  return {
    age: present(h.age),
    d: {
      player: {
        id: h.id,
        provider_player_id: 0,
        name: h.name,
        nationality: present(h.nationality),
        position: present(h.position),
        birth_date: null,
        team_id: club?.id ?? null,
        team: club?.name ?? null,
        apps: null,
        minutes: null,
        goals: null,
        assists: null,
        avg_rating: null,
        last_played: null,
      },
      firstname: null,
      lastname: null,
      height_cm: null,
      weight_kg: null,
      seasons: nothingYet(),
      matches: nothingYet(),
      absences: nothingYet(),
    },
  };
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
