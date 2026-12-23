/**
 * `combinations` of real last matches (UX-409), for the tests: Al-Gharafa's is what production served on 23-dec-2026 (QSL Cup, 7084577);
 * Qatar SC - Umm Salal (7084579, the same day) and Benfica - Real Madrid (28-jan-2026, the last night of the league phase of the Champions
 * League) were counted by the server's engine from the points before the match; Millonarios' is the example of the contract.
 */
import type {
  CombinationObjective,
  CombinationResult,
  CombinationSide,
  CombinationStanding,
  MatchCombinations,
} from "@/lib/api/v1/types_reading";

/** Its name, its points, whom it plays («@»: away), the match and its hour, what each result leaves it, and the points that do. */
type Row = [string, number, string, number, string, string, number | null, number | null];
type Result = [CombinationResult["state"], number?, (number | null)?, number?, boolean?, Row[]?];
type Objective = Omit<CombinationObjective, "results"> & { results: Result[] };

const team = (name: string) => {
  const id = [...name].reduce((n, c) => (n * 31 + c.charCodeAt(0)) % 99991, 7);
  return { id, name, provider_team_id: id, logo_url: null };
};
const STANDING: Record<string, CombinationStanding> = { b: "behind", l: "level", a: "above" };

function side(
  name: string,
  place: number | null,
  shared: boolean,
  points: number,
  objectives: Objective[],
): CombinationSide {
  return {
    team: team(name),
    place,
    place_shared: shared,
    points,
    objectives: objectives.map((o) => ({
      ...o,
      results: o.results.map(([state, ends, behind, notAbove, certain, rows], i) => ({
        result: (["win", "draw", "loss"] as const)[i]!,
        state,
        points: ends ?? null,
        behind: behind ?? null,
        not_above: notAbove ?? null,
        certain: certain ?? null,
        rivals: (rows ?? []).map(([rival, has, plays, fixture, at, marks, level, above]) => {
          const [me, them] = [team(rival), team(plays.replace("@", ""))];
          const [home, away] = plays.startsWith("@") ? [them, me] : [me, them];
          const kickoff = `2026-${at}:00Z`;
          return {
            team: me,
            points: has,
            left: 1,
            match: { fixture_id: fixture, home, away, kickoff_at: kickoff },
            if_wins: STANDING[marks[0]!] ?? null,
            if_draws: STANDING[marks[1]!] ?? null,
            if_loses: STANDING[marks[2]!] ?? null,
            level_with: level,
            above_with: above,
          };
        }),
      })),
    })),
  };
}

export const gharafa: MatchCombinations = {
  computed_at: "2026-12-23T15:40:06.892216Z",
  ties: ["official_decision"],
  ties_of_two: [],
  home: side("Al-Gharafa", 12, false, 3, [
    {
      code: "advance",
      phase: "quarter_finals",
      within: 8,
      es: "clasificarse para los cuartos de final",
      en: "go through to the quarter-finals",
      results: [
        [
          "others",
          6,
          5,
          5,
          true,
          [
            ["Muaither SC", 6, "@Al-Sailiya", 7084575, "12-27T15:30", "aal", 0, 1],
            ["Al-Rayyan SC", 5, "@Al-Khor", 7084576, "12-26T13:00", "alb", 1, 3],
            ["Qatar SC", 4, "Umm Salal", 7084579, "12-27T15:30", "abb", null, 3],
            ["Al Shahaniya", 3, "Al Mesaimeer", 7084573, "12-28T15:30", "lbb", 3, null],
            ["Al-Arabi SC", 3, "Lusail City", 7084578, "12-28T13:00", "lbb", 3, null],
            ["Al Bidda SC", 3, "@Al Kharaitiyat", 7084574, "12-28T15:30", "lbb", 3, null],
          ],
        ],
        ["out"],
        ["out"],
      ],
    },
  ]),
  away: null,
};

export const qatar: MatchCombinations = {
  computed_at: "2026-12-23T15:40:06Z",
  ties: ["official_decision"],
  ties_of_two: [],
  home: side("Qatar SC", 9, false, 4, [
    {
      code: "advance",
      phase: "quarter_finals",
      within: 8,
      es: "clasificarse para los cuartos de final",
      en: "go through to the quarter-finals",
      results: [
        [
          "others",
          7,
          1,
          0,
          true,
          [
            ["Al Shamal", 7, "Al Wakrah", 7084580, "12-26T15:30", "aal", 0, 1],
            ["Al Wakrah", 7, "@Al Shamal", 7084580, "12-26T15:30", "aal", 0, 1],
            ["Al-Duhail SC", 7, "@Al Waab", 7084581, "12-26T13:00", "aal", 0, 1],
            ["Lusail City", 7, "@Al-Arabi SC", 7084578, "12-28T13:00", "aal", 0, 1],
            ["Al Waab", 7, "Al-Duhail SC", 7084581, "12-26T13:00", "aal", 0, 1],
            ["Muaither SC", 6, "@Al-Sailiya", 7084575, "12-27T15:30", "alb", 1, 3],
            ["Al-Rayyan SC", 5, "@Al-Khor", 7084576, "12-26T13:00", "abb", null, 3],
          ],
        ],
        [
          "others",
          5,
          null,
          5,
          false,
          [
            ["Al-Rayyan SC", 5, "@Al-Khor", 7084576, "12-26T13:00", "aal", 0, 1],
            ["Al-Gharafa", 3, "Al Ahli Doha", 7084577, "12-27T13:00", "abb", null, 3],
            ["Al Shahaniya", 3, "Al Mesaimeer", 7084573, "12-28T15:30", "abb", null, 3],
            ["Al-Arabi SC", 3, "Lusail City", 7084578, "12-28T13:00", "abb", null, 3],
            ["Al Bidda SC", 3, "@Al Kharaitiyat", 7084574, "12-28T15:30", "abb", null, 3],
          ],
        ],
        ["out"],
      ],
    },
  ]),
  away: side("Umm Salal", 5, false, 7, [
    {
      code: "advance",
      phase: "quarter_finals",
      within: 8,
      es: "clasificarse para los cuartos de final",
      en: "go through to the quarter-finals",
      results: [
        ["in"],
        ["in"],
        [
          "others",
          7,
          1,
          0,
          true,
          [
            ["Al Shamal", 7, "Al Wakrah", 7084580, "12-26T15:30", "aal", 0, 1],
            ["Al Wakrah", 7, "@Al Shamal", 7084580, "12-26T15:30", "aal", 0, 1],
            ["Al-Duhail SC", 7, "@Al Waab", 7084581, "12-26T13:00", "aal", 0, 1],
            ["Lusail City", 7, "@Al-Arabi SC", 7084578, "12-28T13:00", "aal", 0, 1],
            ["Al Waab", 7, "Al-Duhail SC", 7084581, "12-26T13:00", "aal", 0, 1],
            ["Muaither SC", 6, "@Al-Sailiya", 7084575, "12-27T15:30", "alb", 1, 3],
            ["Al-Rayyan SC", 5, "@Al-Khor", 7084576, "12-26T13:00", "abb", null, 3],
          ],
        ],
      ],
    },
  ]),
};

export const benfica: MatchCombinations = {
  computed_at: "2026-01-28T09:00:00Z",
  ties: [
    "goal_difference",
    "goals_for",
    "away_goals_for",
    "wins",
    "away_wins",
    "opponents_points",
    "opponents_goal_difference",
    "opponents_goals_for",
    "disciplinary_points",
    "club_coefficient",
  ],
  ties_of_two: [],
  home: side("Benfica", 28, true, 6, [
    {
      code: "advance_playoff",
      phase: null,
      within: 24,
      es: "tener, como mínimo, un puesto en el playoff",
      en: "have a play-off place at least",
      results: [
        [
          "others",
          9,
          8,
          8,
          true,
          [
            ["Bayer Leverkusen", 9, "Villarreal", 9700, "01-28T20:00", "aal", 0, 1],
            ["Marseille", 9, "@Club Brugge KV", 9709, "01-28T20:00", "aal", 0, 1],
            ["Monaco", 9, "Juventus", 9698, "01-28T20:00", "aal", 0, 1],
            ["Athletic Club", 8, "Sporting CP", 9708, "01-28T20:00", "alb", 1, 3],
            ["Napoli", 8, "Chelsea", 9705, "01-28T20:00", "alb", 1, 3],
            ["PSV Eindhoven", 8, "Bayern München", 9703, "01-28T20:00", "alb", 1, 3],
            ["FC Copenhagen", 8, "@Barcelona", 9706, "01-28T20:00", "alb", 1, 3],
            ["Olympiakos Piraeus", 8, "@Ajax", 9702, "01-28T20:00", "alb", 1, 3],
            ["Club Brugge KV", 7, "Marseille", 9709, "01-28T20:00", "abb", null, 3],
            ["Bodo/Glimt", 6, "@Atletico Madrid", 9707, "01-28T20:00", "lbb", 3, null],
            ["Union St. Gilloise", 6, "Atalanta", 9710, "01-28T20:00", "lbb", 3, null],
            ["Ajax", 6, "Olympiakos Piraeus", 9702, "01-28T20:00", "lbb", 3, null],
            ["Pafos", 6, "Slavia Praha", 9711, "01-28T20:00", "lbb", 3, null],
          ],
        ],
        ["out"],
        ["out"],
      ],
    },
  ]),
  away: side("Real Madrid", 3, true, 15, [
    {
      code: "advance_direct",
      phase: "round_of_16",
      within: 8,
      es: "clasificarse directamente para los octavos de final, sin pasar por el playoff",
      en: "go straight through to the round of 16, without the play-off",
      results: [
        ["in"],
        [
          "others",
          16,
          5,
          5,
          true,
          [
            ["Liverpool", 15, "Qarabag", 9694, "01-28T20:00", "alb", 1, 3],
            ["Tottenham", 14, "@Eintracht Frankfurt", 9701, "01-28T20:00", "abb", null, 3],
            ["Chelsea", 13, "@Napoli", 9705, "01-28T20:00", "lbb", 3, null],
            ["Manchester City", 13, "Galatasaray", 9696, "01-28T20:00", "lbb", 3, null],
            ["Newcastle", 13, "@Paris Saint Germain", 9697, "01-28T20:00", "lbb", 3, null],
            ["Barcelona", 13, "FC Copenhagen", 9706, "01-28T20:00", "lbb", 3, null],
            ["Atletico Madrid", 13, "Bodo/Glimt", 9707, "01-28T20:00", "lbb", 3, null],
            ["Atalanta", 13, "@Union St. Gilloise", 9710, "01-28T20:00", "lbb", 3, null],
            ["Paris Saint Germain", 13, "Newcastle", 9697, "01-28T20:00", "lbb", 3, null],
            ["Sporting CP", 13, "@Athletic Club", 9708, "01-28T20:00", "lbb", 3, null],
          ],
        ],
        [
          "others",
          15,
          7,
          7,
          true,
          [
            ["Liverpool", 15, "Qarabag", 9694, "01-28T20:00", "aal", 0, 1],
            ["Tottenham", 14, "@Eintracht Frankfurt", 9701, "01-28T20:00", "alb", 1, 3],
            ["Chelsea", 13, "@Napoli", 9705, "01-28T20:00", "abb", null, 3],
            ["Manchester City", 13, "Galatasaray", 9696, "01-28T20:00", "abb", null, 3],
            ["Newcastle", 13, "@Paris Saint Germain", 9697, "01-28T20:00", "abb", null, 3],
            ["Barcelona", 13, "FC Copenhagen", 9706, "01-28T20:00", "abb", null, 3],
            ["Atletico Madrid", 13, "Bodo/Glimt", 9707, "01-28T20:00", "abb", null, 3],
            ["Atalanta", 13, "@Union St. Gilloise", 9710, "01-28T20:00", "abb", null, 3],
            ["Paris Saint Germain", 13, "Newcastle", 9697, "01-28T20:00", "abb", null, 3],
            ["Sporting CP", 13, "@Athletic Club", 9708, "01-28T20:00", "abb", null, 3],
            ["Juventus", 12, "@Monaco", 9698, "01-28T20:00", "lbb", 3, null],
            ["Inter", 12, "@Borussia Dortmund", 9699, "01-28T20:00", "lbb", 3, null],
          ],
        ],
      ],
    },
  ]),
};

export const millonarios: MatchCombinations = {
  computed_at: "2026-12-08T19:15:00Z",
  ties: [
    "seed_priority",
    "goal_difference",
    "goals_for",
    "away_goals_for",
    "goals_against_fewer",
    "away_goals_against_fewer",
    "prior_phase_rank",
  ],
  ties_of_two: [],
  home: side("Millonarios", 1, true, 8, [
    {
      code: "advance",
      phase: "final",
      within: 1,
      es: "clasificarse para la final",
      en: "go through to the final",
      results: [
        [
          "others",
          11,
          1,
          1,
          true,
          [["Bucaramanga", 8, "@América de Cali", 7117036, "12-09T01:15", "lbb", 3, null]],
        ],
        [
          "others",
          9,
          null,
          2,
          false,
          [
            ["Bucaramanga", 8, "@América de Cali", 7117036, "12-09T01:15", "alb", 1, 3],
            ["América de Cali", 6, "Bucaramanga", 7117036, "12-09T01:15", "lbb", 3, null],
          ],
        ],
        ["out"],
      ],
    },
  ]),
  away: null,
};
