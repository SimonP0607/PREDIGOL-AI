/**
 * What contract C-09 adds to a club's profile (`GET /teams/{id}/profile`; lámina 11, UX-350): its coach, the year it was founded, who
 * may miss the next match - the state, who says so and since when - and the leagues it has won in the tables PrediGol keeps. Read in
 * the profile's own chunk: the first visit's JS sits at its ceiling (UX-139).
 */
import { getJson } from "@/lib/api/v1/client";
import type { Envelope } from "@/lib/api/v1/types";
import { present, type Maybe } from "@/lib/api/v1/types_intelligence";

export interface ClubAbsence {
  player_id: Maybe<number>;
  name: string;
  status: "duda" | "baja" | "sancionado" | "disponible";
  /** Which source decides, the firmest first (AD-H05). */
  basis: "oficial" | "proveedor" | "dos_origenes" | "un_medio";
  source: string;
  known_at: string;
}

interface Items<T> {
  items: T[];
}

/** C-09, only what the club's page reads of it. */
export interface ClubProfileAnswer {
  team: {
    header: { founded: Maybe<number>; coach: Maybe<{ name: string }> };
    availability: Maybe<{
      report_checked_at: Maybe<string>;
      unavailable: Items<ClubAbsence>;
    }>;
    squad: Maybe<{ players: Items<{ player_id: Maybe<number>; position: Maybe<string> }> }>;
    honours: {
      computed: Items<{ competition: { id: number; name: string }; season: number }>;
      since_season: Maybe<number>;
    };
  } | null;
}

export const clubProfileApi = {
  profile: (id: string) => ({
    queryKey: ["v1", "team-profile", id],
    queryFn: () => getJson<Envelope<ClubProfileAnswer | null>>(`/teams/${id}/profile`),
    staleTime: 5 * 60_000,
    retry: false,
  }),
};

export interface ClubExtras {
  coach: string | null;
  founded: number | null;
  /** The report of the next match: null when the provider gives none for the competition, or there is no next match. */
  report: {
    checkedAt: string | null;
    absences: (ClubAbsence & { position: string | null })[];
  } | null;
  leagues: { id: number; name: string; seasons: number[] }[];
  /** The first season whose final table PrediGol keeps. */
  since: number | null;
}

/** C-09 as the page draws it; null while there is no answer. */
export function clubExtras(answer: ClubProfileAnswer | null | undefined): ClubExtras | null {
  const team = answer?.team;
  if (!team) return null;
  const report = present(team.availability);
  const positions = new Map(
    present(team.squad)?.players.items.map((p) => [p.player_id, present(p.position)]),
  );
  const leagues = new Map<number, { id: number; name: string; seasons: number[] }>();
  for (const { competition, season } of team.honours.computed.items) {
    const row = leagues.get(competition.id) ?? { ...competition, seasons: [] };
    row.seasons.push(season);
    leagues.set(competition.id, row);
  }
  return {
    coach: present(team.header.coach)?.name ?? null,
    founded: present(team.header.founded),
    report: report
      ? {
          checkedAt: present(report.report_checked_at),
          absences: report.unavailable.items
            .filter((a) => a.status !== "disponible")
            .map((a) => ({ ...a, position: positions.get(a.player_id) ?? null })),
        }
      : null,
    leagues: [...leagues.values()]
      .map((l) => ({ ...l, seasons: [...l.seasons].sort((a, b) => b - a) }))
      .sort((a, b) => b.seasons.length - a.seasons.length || a.name.localeCompare(b.name)),
    since: present(team.honours.since_season),
  };
}
