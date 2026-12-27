/** What «¿Quién gana?» (UX-527) says of its answer: pure, for the card and its tests. */
import type { MatchVote, VoteChoice, VoteSplit } from "@/lib/api/v1/types_votes";
import { t } from "./text";

export const CHOICES: readonly VoteChoice[] = ["home", "draw", "away"];

export type TeamNames = Record<"home" | "away", string>;

/** Of a hundred, how many: whole numbers, as the forecast's. */
export function hundredths(share: number): number {
  return Math.round(share * 100);
}

/** The likeliest, the first of two equal ones: the one a row paints green. */
export function likeliest(split: VoteSplit): VoteChoice {
  return CHOICES.reduce((best, c) => (split[c] > split[best] ? c : best));
}

export function mineLine(mine: VoteChoice, names: TeamNames): string {
  return mine === "draw" ? t("votes.yours.draw") : t("votes.yours.team", { team: names[mine] });
}

/** «Acertaste: ganó Nacional», «Votaste por Millonarios y fue empate». Null for who did not vote. */
export function resultLine(v: MatchVote, names: TeamNames): string | null {
  const { mine, result } = v;
  if (mine === null || result === null) return null;
  const team = result === "draw" ? "" : names[result];
  if (mine === result)
    return result === "draw" ? t("votes.result.hitDraw") : t("votes.result.hitTeam", { team });
  const said = mine === "draw" ? t("votes.result.theDraw") : names[mine];
  return result === "draw"
    ? t("votes.result.missDraw", { mine: said })
    : t("votes.result.missTeam", { mine: said, team });
}

/** Who else was right - or, for who did not vote, how many readers were. Null when there is nothing to say. */
export function othersLine(v: MatchVote, names: TeamNames): string | null {
  const { mine, result, predigol } = v;
  if (result === null) return null;
  const split = v.views?.readers.split ?? null;
  const n = split ? hundredths(split[result]) : null;
  if (mine === null)
    return n === null
      ? null
      : result === "draw"
        ? t("votes.others.forDraw", { n })
        : t("votes.others.forTeam", { n, team: names[result] });
  const theirs = predigol === null ? null : predigol === result;
  if (mine !== result)
    return theirs === null ? null : t(theirs ? "votes.others.predigolDid" : "votes.others.neither");
  if (theirs === null) return n === null ? null : t("votes.others.readersToo", { n });
  if (theirs) return n === null ? t("votes.others.predigolToo") : t("votes.others.bothToo", { n });
  return n === null ? t("votes.others.notPredigol") : t("votes.others.notPredigolReaders", { n });
}

/** Whether a match that takes no more votes has anything to show: the reader's own, or a share of the others'. */
export function worthShowing(v: MatchVote): boolean {
  return v.open || v.mine !== null || (v.views?.readers.split ?? null) !== null;
}
