/**
 * Who shows each competition in Colombia (UX-534): television and streaming, by the rights each one has sold. Written by hand, with where
 * each line was read and the day it stops being true: past it nothing is said until somebody writes the next one. Which of its signals a
 * channel puts a match on («ESPN», «ESPN 2»…) it says itself on the day, so it is not told here.
 *
 * Read on 26-dic-2026:
 * - ESPN and Disney+: espn.com.co, 19-nov-2026 (its week in Colombia and Ecuador, all of it on «Disney+ Plan Premium»). Until when:
 *   Premier League and FA Cup, df.cl, 26-feb-2025 (to 2027/28; the 380 matches of the league, 80 of the cup); Champions League, pulzo.com,
 *   3-may-2026 (from 2027/28 it shares it); Europa League, uefa.com, 9-dic-2026; Serie A, Ligue 1, Championship, Carabao Cup, the Belgian
 *   and the Dutch league, livesoccertv.com; Bundesliga, es.digitaltrends.com, 12-aug-2026; Copa del Rey, tavilatam.com, 10-dic-2026.
 * - LaLiga: laliga.com, 11-aug-2026, and larepublica.pe, 12-aug-2026 (ESPN and DSports, DSports on DGO too; to 2031/32).
 * - Libertadores 2027-2030: espndeportes.espn.com, 12-dic-2025, and semana.com, 21-dic-2026 (HBO Max, 77 of its 155 matches).
 *   Sudamericana: elespectador.com, 11-dic-2025 (ESPN and DirecTV). Recopa: ESPN and Disney+ alone, espndeportes.espn.com.
 * - The Colombian league, its second division and its Copa: minuto30.com, 18-dic-2026 (Win Sports, to 2033). Argentina: infobae.com, 1-oct-2026 (Win Sports)
 *   and simplementefutboltv.com, 16-oct-2026 (Disney+). Portugal: futbolenvivocolombia.com, 26-dic-2026 (DGO).
 */
export const CHANNELS = ["ESPN", "Disney+", "DSports", "DGO", "HBO Max", "Win Sports"] as const;
export type Channel = (typeof CHANNELS)[number];

export interface Where {
  on: readonly Channel[];
  /** `all`: every match is on them. `split`: each match is on one or another. `part`: not every match is shown. */
  how: "all" | "split" | "part";
}

interface Rights extends Where {
  /** The first day they hold (included); absent: since before PrediGol tells it. */
  from?: string;
  /** The first day they no longer do. */
  until: string;
}

const ESPN: readonly Channel[] = ["ESPN", "Disney+"];
const DSPORTS: readonly Channel[] = ["DSports", "DGO"];
const WIN: readonly Channel[] = ["Win Sports"];
const all = (on: readonly Channel[], until: string): readonly Rights[] => [
  { on, how: "all", until },
];
const part = (on: readonly Channel[], until: string): readonly Rights[] => [
  { on, how: "part", until },
];
const split = (on: readonly Channel[], until: string, from = ""): readonly Rights[] => [
  { on, how: "split", until, from },
];

/** By the provider's number of the competition (`CompetitionRef.provider_league_id`). The bot in Telegram answers with a copy (`botTv.test.ts`). */
export const RIGHTS: Readonly<Record<number, readonly Rights[]>> = {
  2: all(ESPN, "2027-07-01"), // Champions League
  3: all(ESPN, "2027-07-01"), // Europa League
  848: all(ESPN, "2027-07-01"), // Conference League
  39: all(ESPN, "2028-07-01"), // Premier League
  45: part(ESPN, "2028-07-01"), // FA Cup
  48: part(ESPN, "2027-07-01"), // Carabao Cup
  40: part(ESPN, "2028-07-01"), // Championship
  135: all(ESPN, "2027-07-01"), // Serie A
  61: all(ESPN, "2027-07-01"), // Ligue 1
  78: all(ESPN, "2027-07-01"), // Bundesliga
  88: part(ESPN, "2027-07-01"), // Eredivisie
  144: part(ESPN, "2027-07-01"), // Belgian Pro League
  203: part(ESPN, "2027-07-01"), // Süper Lig
  94: part(["DGO"], "2027-07-01"), // Primeira Liga
  143: part(ESPN, "2027-07-01"), // Copa del Rey
  140: split([...ESPN, ...DSPORTS], "2032-07-01"), // LaLiga
  128: part(["Win Sports", "Disney+"], "2028-01-01"), // Liga Profesional Argentina
  13: split([...ESPN, "HBO Max"], "2031-01-01", "2027-01-01"), // Libertadores
  11: split([...ESPN, ...DSPORTS], "2031-01-01", "2027-01-01"), // Sudamericana
  541: all(ESPN, "2031-01-01"), // Recopa
  239: all(WIN, "2034-01-01"), // Liga BetPlay
  240: all(WIN, "2034-01-01"), // Torneo BetPlay
  241: all(WIN, "2034-01-01"), // Copa BetPlay
};

/** Where a match of this competition is shown in Colombia that day; null when nobody has written it. */
export function whereToWatch(leagueId: number, kickoff: string): Where | null {
  const day = kickoff.slice(0, 10);
  const found = RIGHTS[leagueId]?.find((r) => (r.from ?? "") <= day && day < r.until);
  return found ? { on: found.on, how: found.how } : null;
}
