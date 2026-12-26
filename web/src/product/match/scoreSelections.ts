/**
 * The selections of the bets on the goals that a table of words cannot hold (IA-577): the ones that ask two things at once
 * («Valencia y ambos marcan»), a number («3 goles», «7 goles o más»), a stretch of them («2 o 3 goles») or by how many a side wins
 * («Valencia por 2»). The API names them as the price tables write them - "Home/Yes", "7+", "2-3", "1 by 2" -; a key this does not
 * know gives null and reads as the page's generic text, never as the key. Pure.
 */
import { t } from "@/lib/i18n";

type Sides = { home: string; away: string };

const COUNT = /^(\d{1,2})(\+?)$/;
const BAND = /^(\d{1,2})-(\d{1,2})$/;
const MARGIN = /^([12]) by (\d)(\+?)$/;
/** The second word of «Home/Yes», «Draw/Over»: what is asked beside the result. */
const ALSO: Readonly<Record<string, string>> = {
  Yes: "both",
  No: "notBoth",
  Over: "over",
  Under: "under",
};

function side(word: string, sides: Sides): string | null {
  if (word === "Home") return sides.home;
  if (word === "Away") return sides.away;
  return word === "Draw" ? t("common.draw") : null;
}

function goals(selection: string): string | null {
  const count = COUNT.exec(selection);
  if (!count) return null;
  const n = Number(count[1]);
  return count[2]
    ? t("match.catalog.selection.goalsOrMore", { n })
    : t("match.catalog.selection.goals", { count: n });
}

/** «2 o 3 goles», «De 2 a 4 goles»; one that is a number reads as the number. */
function band(selection: string): string | null {
  const found = BAND.exec(selection);
  if (!found) return goals(selection);
  const [from, to] = [Number(found[1]), Number(found[2])];
  return t(`match.catalog.selection.${to === from + 1 ? "goalsEither" : "goalsBand"}`, {
    from,
    to,
  });
}

function margin(selection: string, sides: Sides): string | null {
  if (selection === "No goal") return t("match.catalog.selection.noGoal");
  if (selection === "Score Draw") return t("match.catalog.selection.scoreDraw");
  const found = MARGIN.exec(selection);
  if (!found) return null;
  const team = found[1] === "1" ? sides.home : sides.away;
  return t(`match.catalog.selection.${found[3] ? "winsByOrMore" : "winsBy"}`, {
    team,
    n: found[2] ?? "",
  });
}

/** «Valencia y ambos marcan», «Empate y más de» (the row's line follows). */
function resultAnd(selection: string, sides: Sides): string | null {
  const [first = "", second = "", ...rest] = selection.split("/");
  const result = side(first, sides);
  const also = ALSO[second];
  if (!result || !also || rest.length > 0) return null;
  return t(`match.catalog.selection.resultAnd.${also}`, { result });
}

/** «Ambos marcan y más de», with the total last because the row's line follows it. */
function totalAnd(selection: string): string | null {
  const [total = "", both = "", ...rest] = selection.split("/");
  const [of, yes] = [ALSO[total], ALSO[both]];
  if ((of !== "over" && of !== "under") || (yes !== "both" && yes !== "notBoth") || rest.length > 0)
    return null;
  return t(`match.catalog.selection.totalAnd.${yes}.${of}`);
}

/** What a selection of these kinds says; null for another kind, or a key this does not know. */
export function scoreSelection(kind: string, selection: string, sides: Sides): string | null {
  switch (kind) {
    case "result_and_btts":
    case "result_and_total":
      return resultAnd(selection, sides);
    case "total_and_btts":
      return totalAnd(selection);
    case "exact_count":
      return goals(selection);
    case "count_band":
      return band(selection);
    case "winning_margin":
      return margin(selection, sides);
    default:
      return null;
  }
}
