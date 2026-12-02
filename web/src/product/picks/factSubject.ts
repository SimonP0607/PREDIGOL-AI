/**
 * Whose fact it is, for a pick on one side of a match: the chosen team's or the rival's. Kept apart from the explanation's
 * text so a leg's line can say it without bringing the whole explanation into the first visit's JS.
 */
import type { ReadingFact } from "@/lib/api/v1/types_reading";

export type FactSubject = "chosen" | "rival" | null;

export function factSubject(
  pick: { market_key: string; selection: string },
  fact: Pick<ReadingFact, "params">,
): FactSubject {
  if (pick.market_key !== "1X2") return null;
  const backed = pick.selection.toLowerCase();
  const side = fact.params["side"];
  if ((backed !== "home" && backed !== "away") || (side !== "home" && side !== "away")) {
    return null;
  }
  return side === backed ? "chosen" : "rival";
}

/**
 * Which way a fact points for a 1X2 pick, when the fact itself says so: a run without a loss helps the side it belongs to and
 * hurts the other; a run without a win does the opposite. The same holds for a form fact whose whole window (four matches or
 * more) holds no win or no loss: that is read off its own sequence, nothing is estimated. Every other fact (rest, xG, table)
 * is neutral here: the card does not guess a direction the reading did not give. Without a known side nothing is claimed.
 */
const UNBEATEN = "streak_unbeaten";
const WINLESS = "streak_winless";
const FORM = "form";
const FORM_MIN = 4;

type Run = "unbeaten" | "winless" | null;

function runOf(code: string, params: Record<string, unknown> | undefined): Run {
  if (code === UNBEATEN) return "unbeaten";
  if (code === WINLESS) return "winless";
  if (code !== FORM) return null;
  const seq = params?.["sequence"];
  if (typeof seq !== "string" || seq.length < FORM_MIN || !/^[WDL]+$/.test(seq)) return null;
  if (!seq.includes("W")) return "winless";
  if (!seq.includes("L")) return "unbeaten";
  return null;
}

export function leaning(
  code: string,
  subject: FactSubject,
  params?: Record<string, unknown>,
): "for" | "against" | null {
  const run = runOf(code, params);
  if (subject === null || run === null) return null;
  const good = (run === "unbeaten") === (subject === "chosen");
  return good ? "for" : "against";
}
