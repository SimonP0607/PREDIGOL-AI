/**
 * What the Match Center's header says about the tie a match is a leg of (plan F2): where it sits in the tie ("Vuelta"), the
 * aggregate ("Global 1–2", or "Ida 0–1" before the match) and who went through.
 *
 * Scores are from THIS match's home and away (the API orients them): the left side of the header is the left side of the
 * aggregate. A live match adds its own goals to what came before it; a finished one uses the API's aggregate; and who went
 * through is said only when the match is over and the API says the tie is decided - the page of a match not yet played never
 * carries it.
 *
 * UX-397 (the owner's yes of 23-dec-2026): in a final its winner is the champion («Campeón: Once Caldas · en penaltis»), never one who
 * «pasa»; and under the round goes what the tie decides, when the competition's rules say it (`round_name`, IA-504 and IA-519).
 * UX-403: where nothing comes after the tie (`last`, IA-526) nobody «pasa» either: a play-off names who goes up, a play-out who stays up,
 * and the tie for a place or a position who takes it.
 */
import { t } from "@/lib/i18n";
import type { MatchSummary, RoundName } from "@/lib/api/v1/types";
import type { MatchTie, TieDecidedBy } from "@/lib/api/v1/types_center";
import { roundDecides } from "@/product/shared/rounds";
import { notPlayed, type Goals, type Phase } from "./model";

/** A sentence under the score: narrow on a phone, because the two names beside it get what it leaves («Vancouve» over «r», UX-407). */
export const UNDER_SCORE =
  "max-w-[min(8rem,34vw)] text-caption leading-snug text-muted-foreground sm:max-w-[12rem]";

export interface TieView {
  /** Where the match sits in its tie: "Ida", "Vuelta", "Repetición", "Partido 2 de la serie". */
  place: string | null;
  /** "Ida 0–1" before the match, "Global 1–2" while it is played and once it is over. */
  score: string | null;
  /** What its winner gets - the title, the division above, his own, the next round -, only for a match that is over and a tie decided. */
  outcome: string | null;
}

function pair(score: Goals): string {
  return `${score.home}–${score.away}`;
}

function placeOf(tie: MatchTie): string | null {
  switch (tie.format) {
    case "two_legged":
      if (tie.leg === 1) return t("match.tie.firstLeg");
      if (tie.leg === 2) return t("match.tie.secondLeg");
      return null;
    case "replay":
      return tie.leg !== null && tie.leg >= 2 ? t("match.tie.replay") : null;
    case "series":
      return tie.leg !== null ? t("match.tie.series", { n: tie.leg }) : null;
    default:
      return null;
  }
}

function scoreOf(tie: MatchTie, phase: Phase, live: Goals | null): string | null {
  if (tie.format !== "two_legged") return null;
  if (phase === "finished") {
    // The first leg of a tie that is still open has no aggregate worth a second line: it is its own score.
    if (tie.leg === 1 && tie.state !== "decided") return null;
    return tie.aggregate ? t("match.tie.global", { score: pair(tie.aggregate) }) : null;
  }
  const before = tie.aggregate_before;
  if (!before) return null;
  if (phase === "live" && live) {
    return t("match.tie.global", {
      score: pair({ home: before.home + live.home, away: before.away + live.away }),
    });
  }
  return t("match.tie.first", { score: pair(before) });
}

function howOf(decidedBy: TieDecidedBy): string | null {
  switch (decidedBy) {
    case "extra_time":
      return t("match.tie.by.extraTime");
    case "penalties":
      return t("match.tie.by.penalties");
    case "aggregate":
      return t("match.tie.by.aggregate");
    case "away_goals":
      return t("match.tie.by.awayGoals");
    case "tiebreak":
      return t("match.tie.by.tiebreak");
    case "walkover":
      return t("match.tie.by.walkover");
    case "series":
      return t("match.tie.by.series");
    default:
      return null;
  }
}

type Prize = "champion" | "goesUp" | "staysUp" | "takesPlace" | "takesPosition" | "advances";
const PRIZE: Partial<Record<string, Prize>> = {
  title: "champion",
  promotion: "goesUp",
  stay_up: "staysUp",
  place: "takesPlace",
  position: "takesPosition",
};

/** What winning the tie gives: the title; where nothing comes after it, what the tie is for; else the next round. */
function prizeOf(round: RoundName | null | undefined): Prize {
  const what = round?.decides;
  return (what && (what === "title" || round.last) ? PRIZE[what] : null) ?? "advances";
}

function outcomeOf(
  tie: MatchTie,
  phase: Phase,
  names: { home: string; away: string },
  round: RoundName | null | undefined,
): string | null {
  if (phase !== "finished" || !tie.outcome) return null;
  const prize = prizeOf(round);
  // A single match says who won by its own score and its penalties line, and the round of the one for the third place is the place itself:
  // the tie matters where it takes several matches.
  if (tie.format === "single" && (prize === "advances" || prize === "takesPosition")) return null;
  if (prize !== "advances" && tie.outcome.contradicted) {
    // What came after disagrees with the winner on the pitch (an administrative decision): nobody is given a prize on it.
    return null;
  }
  const how = howOf(tie.outcome.decided_by);
  const said = t(`match.tie.${prize}`, { team: names[tie.outcome.winner] });
  return how ? `${said} · ${how}` : said;
}

/** Is the tie of a finished match over: decided, or with every match it plans already played. */
function settled(tie: MatchTie | null | undefined): boolean {
  return !tie || tie.state === "decided" || tie.played >= tie.legs;
}

/**
 * «Decide quién juega los octavos de final», under the round of the header; «Decidía…» once the tie is over (the first leg of an open
 * tie is over and still decides nothing). Nothing for a match that will not be played as it was, nor where the rules do not say it.
 */
export function decidesText(
  m: Pick<MatchSummary, "round_name">,
  phase: Phase,
  tie: MatchTie | null | undefined,
): string | null {
  const what = roundDecides(m);
  if (!what || (notPlayed(phase) && phase !== "postponed")) return null;
  const over = phase === "finished" && settled(tie);
  return t(over ? "match.tie.decided" : "match.tie.decides", { what });
}

export function tieView(
  tie: MatchTie | null | undefined,
  phase: Phase,
  live: Goals | null,
  names: { home: string; away: string },
  /** What the tie is for (`round_name`): a final names its champion, the last tie of a play-off who goes up or stays up. */
  round: RoundName | null | undefined = null,
): TieView | null {
  if (!tie) return null;
  const view: TieView = {
    place: placeOf(tie),
    score: scoreOf(tie, phase, live),
    outcome: outcomeOf(tie, phase, names, round),
  };
  return view.place || view.score || view.outcome ? view : null;
}
