/**
 * What each side needs of the other matches (UX-409), in the reader's words, from the combinations the server counts (IA-525,
 * `combinations` of the reading). Pure: no React and no sums of its own - the count of the rivals that have to end behind, and of the ones
 * that may not end above, is the server's.
 *
 * A result that depends on others is read as the contract says: with at least `behind` rivals behind the side, it makes it; with fewer
 * than `not_above` of them not above it, it misses out; in between they are level on points and the regulation's criteria decide.
 */
import type {
  CombinationResult,
  CombinationRival,
  CombinationSide,
  CombinationStanding,
  MatchCombinations,
} from "@/lib/api/v1/types_reading";
import { getLocale } from "@/lib/i18n";
import { t } from "./needsText";

export type Verdict = CombinationResult["state"];

/** The sides the block tells of, the home one first; none when the match has no combinations. */
export function sidesOf(needs: MatchCombinations | null | undefined): CombinationSide[] {
  return needs ? [needs.home, needs.away].flatMap((side) => side ?? []) : [];
}

export function titleOf(sides: readonly CombinationSide[]): string {
  const [only, other] = sides;
  return only && !other ? t("needs.title.one", { team: only.team.name }) : t("needs.title.both");
}

const ORDINAL = new Intl.PluralRules("en", { type: "ordinal" });
const ENDING: Partial<Record<Intl.LDMLPluralRule, string>> = { one: "st", two: "nd", few: "rd" };

const points = (count: number) => t("needs.points", { count });

/** «12.º · 3 puntos»; without the place while the table does not decide it (`place_shared`). */
export function standingOf(side: CombinationSide): string {
  if (side.place === null || side.place_shared) return points(side.points);
  const n = side.place;
  const place = getLocale() === "en" ? `${n}${ENDING[ORDINAL.select(n)] ?? "th"}` : `${n}`;
  return `${t("needs.place", { place })} · ${points(side.points)}`;
}

/** An objective as a heading: the server's words («clasificarse para la final») with their first letter as one. */
export const headed = (words: string) => words.charAt(0).toUpperCase() + words.slice(1);

/** The result the block opens on: the first that depends on other matches. */
export function opensOn(results: readonly CombinationResult[]): CombinationResult["result"] {
  return (results.find((r) => r.state === "others") ?? results[0])?.result ?? "win";
}

/** «Al menos 5 de estos 6 tienen que terminar por detrás.» */
function behind(some: number, rivals: readonly CombinationRival[]): string {
  const n = rivals.length;
  if (n === 1) return t("needs.said.behindOnly", { team: rivals[0]!.team.name });
  if (some === n) return t("needs.said.behindAll", { n });
  return some === 1 ? t("needs.said.behindOne", { n }) : t("needs.said.behindSome", { some, n });
}

/** «Si 2 o más lo pasan, no lo consigue.» */
function passed(some: number, rivals: readonly CombinationRival[]): string {
  const n = rivals.length;
  if (n === 1) return t("needs.said.passedOnly", { team: rivals[0]!.team.name });
  if (some === n) return t("needs.said.passedAll", { n });
  return some === 1 ? t("needs.said.passedOne") : t("needs.said.passedSome", { some });
}

/** What a result gives the side, in one to three sentences. */
export function said(r: CombinationResult): string[] {
  if (r.state === "level") return [t("needs.said.level")];
  if (r.state !== "others") return [t("needs.said.settled")];
  const n = r.rivals.length;
  if (n === 0) return [t("needs.said.unknown")];
  // with so many of them above, the place is lost - when so many can end above at all
  const above = r.not_above === null ? null : n - r.not_above + 1;
  const canPass = r.rivals.filter((x) => x.above_with !== null).length;
  const out = above !== null && above >= 1 && above <= canPass ? passed(above, r.rivals) : null;
  if (r.certain !== true || r.behind === null)
    return [t("needs.said.levelAtBest"), ...(out ? [out] : [])];
  const enough = behind(r.behind, r.rivals);
  if (!out) return [enough, t("needs.said.elseTies")];
  // nobody can end level with it: not enough behind is the place lost, and saying both is saying it twice
  const ties = r.behind > (r.not_above ?? 0) || r.rivals.some((x) => x.level_with !== null);
  return ties ? [enough, out, t("needs.said.restTies")] : [enough, t("needs.said.elseOut")];
}

/** «Si gana, termina con 6 puntos.»: only where it depends on others - the rest is settled whatever the sum. */
export function endsOn(r: CombinationResult): string | null {
  if (r.points === null) return null;
  return t("needs.ends", { result: t(`needs.if.${r.result}`), points: points(r.points) });
}

/** Where each result of a rival's own match leaves it: win, draw and defeat; null with more than one match left. */
export function standingsOf(r: CombinationRival): readonly CombinationStanding[] | null {
  return r.if_wins && r.if_draws && r.if_loses ? [r.if_wins, r.if_draws, r.if_loses] : null;
}

/** A rival with more than one match left: the points that leave it level and the ones that put it above. */
export function takes(r: CombinationRival): string | null {
  const { level_with: level, above_with: above, left } = r;
  if (level !== null && above !== null)
    return t("needs.rivals.levelAndAbove", { level, above, left });
  if (level !== null) return t("needs.rivals.levelOnly", { level, left });
  return above === null ? null : t("needs.rivals.aboveOnly", { above, left });
}

/** Whom a rival plays in the match it has left. */
export function opponentOf(r: CombinationRival): string | null {
  if (!r.match) return null;
  return r.match.home.id === r.team.id ? r.match.away.name : r.match.home.name;
}
