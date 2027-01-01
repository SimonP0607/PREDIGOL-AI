/**
 * The reads of the competition pages (plan PM, PM-09-04 and PM-09-05; UX-178, UX-179, BE-082), kept in the screens' own lazy chunk
 * rather than in `lib/api/v1/client.ts`: the first visit's JS sits at its ceiling and cannot grow (UX-139).
 */
import { getJson } from "@/lib/api/v1/client";
import type { Envelope } from "@/lib/api/v1/types";
import type { Availability } from "@/lib/api/v1/types_availability";
import type { Champion } from "@/lib/api/v1/types_champion";
import type { CompetitionFormat } from "@/lib/api/v1/types_competition_format";
import type { SeasonOutlook } from "@/lib/api/v1/types_outlook";
import type { RoundRecap } from "@/lib/api/v1/types_round_recap";
import type { SeasonTables } from "@/lib/api/v1/types_season_tables";

const MINUTE = 60_000;

export const competitionApi = {
  /** C-16: every tracked competition with its summary and families (the directory). 404 while FBI_AVAILABILITY is off. */
  directory: {
    queryKey: ["v1", "availability", "directory"],
    queryFn: () => getJson<Envelope<Availability>>("/availability/competitions"),
    staleTime: 10 * MINUTE,
  },
  /** C-16: one competition, its seasons and every cell. 404 while FBI_AVAILABILITY is off. */
  availability: (id: string) => ({
    queryKey: ["v1", "availability", "competition", id],
    queryFn: () => getJson<Envelope<Availability>>(`/availability/competitions/${id}`),
    staleTime: 10 * MINUTE,
  }),
  /** BE-082: the season tables computed from the regulation. 404 while FBI_COMPETITION_TABLES is off; kept 5 min by the API. */
  seasonTables: (id: string, season?: number) => ({
    queryKey: ["v1", "season-tables", id, season ?? "newest"],
    queryFn: () =>
      getJson<Envelope<SeasonTables | null>>(`/competitions/${id}/season-tables`, { season }),
    staleTime: 5 * MINUTE,
  }),
  /** UX-392: how it is played; null for a competition nobody has read about. Kept 10 min by the API, and it changes with a deploy only. */
  format: (id: string) => ({
    queryKey: ["v1", "competition-format", id],
    queryFn: () => getJson<Envelope<CompetitionFormat | null>>(`/competitions/${id}/format`),
    staleTime: 60 * MINUTE,
  }),
  /** UX-625: what its last match day came to; null without one that is over. Kept 5 min by the API. */
  recap: (id: string) => ({
    queryKey: ["v1", "round-recap", id],
    queryFn: () => getJson<Envelope<RoundRecap | null>>(`/competitions/${id}/round-recap`),
    staleTime: 5 * MINUTE,
  }),
  /** UX-629: who won its last final; null without one, and once it is played again. Kept 5 min by the API. */
  champion: (id: string) => ({
    queryKey: ["v1", "champion", id],
    queryFn: () => getJson<Envelope<Champion | null>>(`/competitions/${id}/champion`),
    staleTime: 5 * MINUTE,
  }),
  /** UX-635: how the season being played ends; null without figures, and once it is over. Kept 5 min by the API. */
  outlook: (id: string) => ({
    queryKey: ["v1", "season-outlook", id],
    queryFn: () => getJson<Envelope<SeasonOutlook | null>>(`/competitions/${id}/season-outlook`),
    staleTime: 5 * MINUTE,
  }),
};
