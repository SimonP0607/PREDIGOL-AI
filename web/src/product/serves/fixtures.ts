/** The Premier League of 26-dic-2026, with three matches of its round left, as the API tells it (`fbi.api.services.team_needs`). */
import type { TableRow } from "@/lib/api/v1/types_center";
import type { NeedsMatch, TeamNeeds } from "@/lib/api/v1/types_team_needs";
import type { TeamBadge } from "@/lib/api/v1/types_product";

const NAMES = [
  "Arsenal",
  "Manchester City",
  "Brighton",
  "Liverpool",
  "Aston Villa",
  "Leeds",
  "Brentford",
  "Hull City",
  "Newcastle",
  "Chelsea",
  "Tottenham",
  "Bournemouth",
  "Nottingham Forest",
  "Everton",
  "Sunderland",
  "Coventry",
  "Fulham",
  "Ipswich",
  "Crystal Palace",
  "Manchester United",
];
const POINTS = [37, 34, 33, 30, 28, 27, 26, 25, 25, 23, 23, 23, 18, 18, 17, 16, 13, 13, 12, 11];

function zone(rank: number): Pick<TableRow, "zone" | "place"> {
  if (rank === 1) return { zone: "title", place: "title" } as Pick<TableRow, "zone" | "place">;
  if (rank <= 4) return { zone: "europe", place: "ucl" } as Pick<TableRow, "zone" | "place">;
  if (rank === 5) return { zone: "europe", place: "uel" } as Pick<TableRow, "zone" | "place">;
  if (rank >= 18)
    return { zone: "relegation", place: "relegation" } as Pick<TableRow, "zone" | "place">;
  return { zone: null, place: null };
}

export const TABLE: TableRow[] = NAMES.map(
  (team, i) =>
    ({
      rank: i + 1,
      team_id: i + 1,
      team,
      team_logo: null,
      played: 17,
      points: POINTS[i]!,
      description: null,
      ...zone(i + 1),
    }) as TableRow,
);

export const club = (name: string): TeamBadge => ({
  id: NAMES.indexOf(name) + 1,
  name,
  logo_url: null,
});

export const game = (fixture_id: number, home: string, away: string): NeedsMatch => ({
  fixture_id,
  kickoff_at: "2026-12-27T19:00:00Z",
  status_group: "scheduled",
  home: club(home),
  away: club(away),
});

const COMMON = {
  competition: {
    id: 1,
    name: "Premier League",
    country: "England",
    logo_url: null,
    flag_url: null,
  },
  round: "Regular Season - 17",
  round_name: null,
  rows: TABLE,
  zones_reviewed: true,
} satisfies Partial<TeamNeeds>;

/** Last, a point from the club above it. */
export const UNITED: TeamNeeds = {
  ...COMMON,
  team: club("Manchester United"),
  match: game(7892, "Manchester United", "Nottingham Forest"),
  rank: 20,
  win: {
    points: 14,
    best: 17,
    worst: 18,
    wishes: [{ fixture_id: 7893, results: ["draw", "away"] }],
    level: [],
  },
  draw: {
    points: 12,
    best: 19,
    worst: 20,
    wishes: [{ fixture_id: 7893, results: ["away"] }],
    level: [19],
  },
  loss: { points: 11, best: 20, worst: 20, wishes: [], level: [] },
  others: [game(7893, "Crystal Palace", "Arsenal")],
};

/** First, whatever happens. */
export const ARSENAL: TeamNeeds = {
  ...COMMON,
  team: club("Arsenal"),
  match: game(7893, "Crystal Palace", "Arsenal"),
  rank: 1,
  win: { points: 40, best: 1, worst: 1, wishes: [], level: [] },
  draw: { points: 38, best: 1, worst: 1, wishes: [], level: [] },
  loss: { points: 37, best: 1, worst: 1, wishes: [], level: [] },
  others: [],
};
