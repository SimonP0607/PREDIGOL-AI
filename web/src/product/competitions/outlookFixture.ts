/** A league at mid-season, as the API tells how it ends: for the tests of its page and of a club's. */
import type {
  OutlookLine,
  OutlookLineKind,
  OutlookShare,
  OutlookTeam,
  SeasonOutlook,
} from "@/lib/api/v1/types_outlook";

export const line = (
  kind: OutlookLineKind,
  es: string,
  over: Partial<OutlookLine> = {},
): OutlookLine => ({
  kind,
  label: { es, en: es },
  first: 1,
  last: 1,
  conditional: false,
  by: "table",
  ...over,
});
export const LINES = [
  line("champion", "Campeón"),
  line("continental", "Champions League", { last: 4 }),
  line("continental", "Europa League", { first: 5, last: 5, conditional: true }),
  line("relegation", "Descenso", { first: 18, last: 20 }),
];
export const x = (share: number | null, decided: OutlookShare["decided"] = null): OutlookShare => ({
  share,
  decided,
});
export const club = (id: number, name: string, lines: OutlookShare[], over = {}): OutlookTeam => ({
  team: { id, name, provider_team_id: id, logo_url: null },
  place: id,
  points: 50 - id,
  played: 18,
  left: 20,
  second_team: false,
  lines,
  places: null,
  ends_with: { low: 60, mid: 66, high: 72 },
  next: null,
  ...over,
});
export const told = (teams: OutlookTeam[], over = {}): SeasonOutlook => ({
  version: "season-outlook-v1",
  competition: { id: 1, name: "Premier League", country: "England" },
  season: 2026,
  as_of: "2027-01-01T08:00:00Z",
  seasons_played: 10_000,
  tables: [
    {
      key: "season.league",
      name: "Premier League",
      group: null,
      has_split: false,
      played: 180,
      left: 200,
      lines: LINES,
      teams,
      race: null,
      record: { low: 50, high: 60, happened: 55.4, seasons: 292, leagues: 141 },
      ...over,
    },
  ],
});
