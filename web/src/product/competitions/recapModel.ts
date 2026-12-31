/**
 * «Así quedó la fecha» (UX-625): what a match day came to, in the facts of its matches. Pure. Whether a forecast came true is the rule of Picks (the
 * likeliest of the three outcomes was the one, in regular time: UX-617), and nothing here is a figure of its own.
 */
import type {
  RecapLead,
  RecapMatch,
  RecapMove,
  RecapPlayer,
  RoundRecap,
} from "@/lib/api/v1/types_round_recap";
import { sharesOf, type RowForecast } from "@/product/matches/rowForecast";

const OUTCOME = { Home: "home", Draw: "draw", Away: "away" } as const;

export interface Told {
  match: RecapMatch;
  /** What was said before it; null: there was no forecast. */
  said: RowForecast | null;
  hit: boolean | null;
}

export function toldOf(match: RecapMatch): Told {
  const f = sharesOf(match);
  const said = f && !f.preliminary ? f : null;
  return {
    match,
    said,
    hit: said ? OUTCOME[match.score.outcome_1x2] === said.top : null,
  };
}

/** The ones that came true, the ones that did not and the ones nobody told, each in the order they were played. */
export function inOrder(all: readonly Told[]): Told[] {
  const place = (x: Told) => (x.hit === null ? 2 : x.hit ? 0 : 1);
  return [...all].sort((a, b) => place(a) - place(b));
}

export interface Hits {
  hits: number;
  count: number;
  /** How many of them it had to be: what is said at 52 % fails almost as often as it comes true. */
  expected: number;
  /** Every one that failed ended level, which is what a forecast of a winner fails with most of the times. */
  missedByDraw: number | null;
}

/** What the forecasts came to; null with fewer than three, which say nothing. */
export function hitsOf(all: readonly Told[]): Hits | null {
  const told = all.filter((x) => x.hit !== null);
  if (told.length < 3) return null;
  const missed = told.filter((x) => !x.hit);
  const level = missed.every((x) => x.match.score.outcome_1x2 === "Draw");
  return {
    hits: told.length - missed.length,
    count: told.length,
    expected: Math.round(told.reduce((sum, { said }) => sum + (said ? said[said.top] : 0), 0)),
    missedByDraw: missed.length > 1 && level ? missed.length : null,
  };
}

export interface Day {
  played: number;
  goals: number;
  home: number;
  away: number;
  draws: number;
  /** The one won by most, and by most goals at the same margin; null: nobody won. */
  biggest: RecapMatch | null;
}

export function dayOf(matches: readonly RecapMatch[]): Day {
  const over = matches.map((m) => ({ m, s: m.score }));
  const margin = (s: { home: number; away: number }) => Math.abs(s.home - s.away);
  const won = over.filter(({ s }) => margin(s) > 0);
  const [first] = [...won].sort(
    (a, b) => margin(b.s) - margin(a.s) || b.s.home + b.s.away - (a.s.home + a.s.away),
  );
  return {
    played: over.length,
    goals: over.reduce((sum, { s }) => sum + s.home + s.away, 0),
    home: over.filter(({ s }) => s.home > s.away).length,
    away: over.filter(({ s }) => s.home < s.away).length,
    draws: over.length - won.length,
    biggest: first?.m ?? null,
  };
}

/** What kind of match day it was, and the figure that says so. */
export type Kind = { key: "away" | "home" | "draws" | "goals" | "few" | "plain"; n: number };

export function kindOf(d: Day): Kind {
  const share = (n: number) => n / d.played;
  if (d.played >= 4) {
    if (share(d.away) >= 0.5) return { key: "away", n: d.away };
    if (share(d.home) >= 0.7) return { key: "home", n: d.home };
    if (share(d.draws) >= 0.4) return { key: "draws", n: d.draws };
    if (share(d.goals) >= 3.5) return { key: "goals", n: d.goals };
    if (share(d.goals) <= 1.8) return { key: "few", n: d.goals };
  }
  return { key: "plain", n: d.goals };
}

/** From this match day on, who leads says something: before it the table is still the calendar. */
const FROM = 4;

export type LeadKey = "champion" | "ends" | "new" | "away" | "caught" | "near" | "still";

/** What the match day did at the top of the table: the one thing worth its sentence. */
export function leadOf(
  lead: RecapLead | null,
  matchday: number,
): { key: LeadKey; count: number } | null {
  if (!lead) return null;
  const { gap, gap_before: was } = lead;
  if (lead.champion) return { key: "champion", count: gap };
  if (lead.stage_over) return { key: "ends", count: gap };
  if (matchday < FROM) return null;
  if (lead.leader.id !== lead.before.id) return { key: "new", count: gap };
  if (gap > was) return { key: "away", count: gap };
  if (gap < was) return { key: gap === 0 ? "caught" : "near", count: gap };
  return { key: "still", count: gap };
}

/** The ones that moved the most, up to `each` a side, and in the order of the table. */
export function movesOf(
  moves: readonly RecapMove[],
  each: number,
): { up: RecapMove[]; down: RecapMove[] } {
  const pick = (own: RecapMove[]) => own.slice(0, each).sort((a, b) => a.after - b.after);
  return {
    up: pick(moves.filter((m) => m.after < m.before)),
    down: pick(moves.filter((m) => m.after > m.before)),
  };
}

const LINE = { Goalkeeper: 0, Defender: 1, Midfielder: 2, Attacker: 3 } as const;

/** The eleven by lines, from the forwards to the goalkeeper, as a pitch is looked at: the best of each line in its middle. */
export function linesOf(players: readonly RecapPlayer[]): RecapPlayer[][] {
  const lines: RecapPlayer[][] = [[], [], [], []];
  for (const p of players) lines[LINE[p.position]]?.push(p);
  return lines.reverse().map(centred);
}

/** The highest rated in the middle and the others to its sides, one and one. */
function centred(line: readonly RecapPlayer[]): RecapPlayer[] {
  const out: RecapPlayer[] = [];
  line.forEach((p, i) => (i % 2 ? out.unshift(p) : out.push(p)));
  return out;
}

/** The best of the eleven: the gold of its figure. */
export function bestRating(r: Pick<RoundRecap, "eleven">): number {
  return Math.max(0, ...(r.eleven?.players ?? []).map((p) => p.rating));
}
