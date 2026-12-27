/**
 * What each man of the official line-ups will do in the match (IA-600; `GET /matches/{id}/starters`, 404 while FBI_STARTERS_READERS is
 * off): the chance that he scores, gives an assist, has shots on target, commits fouls or sees a card, as said before the kick-off. No
 * price travels with it. Before the line-ups are out: `empty` with `esperando_alineaciones`; a match nobody spoke of: `not_available`
 * with `sin_cifra_de_titulares`. Read with `getJson` from the lazy chunk of the tab that draws it (UX-178).
 */
export type StarterStat = "goals" | "assists" | "shots_on" | "fouls" | "cards";

export interface StarterLine {
  stat: StarterStat;
  /** How many he has to reach: 1 is «one or more». */
  at_least: number;
  /** 0 to 1: what `probText` takes, which says «<1 %» for what is under half a point. */
  probability: number;
  pct: number;
}

export interface StarterChances {
  /** The same number his entry of the line-up carries in `GET /matches/{id}/center`. */
  provider_player_id: number;
  player_id: number | null;
  name: string;
  position: "G" | "D" | "M" | "F" | null;
  lines: StarterLine[];
}

export interface MatchStarters {
  fixture_id: number;
  said_at: string | null;
  home: StarterChances[];
  away: StarterChances[];
}
