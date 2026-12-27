/**
 * A women's side and an age group, by the words a reader writes (UX-549). The stored names carry a mark in English - «Arsenal W»,
 * «Chelsea U21», «Germany W U17» - and nobody who wrote «arsenal femenino» or «chelsea sub-21» found them.
 */
import { fold, holds } from "@/lib/fold";

/** «fem» is enough: the answers come while the word is being written. */
const WOMEN = /^(?:fem|feme|femen[a-z]*|women|womens|women's|ladies)$/;
/** «sub-21», «sub 21», «sub21» and «under 21». */
const AGE = /(^|\s)(?:sub|under)[\s.-]*(1[5-9]|2[0-3])(?=\s|$)/g;
const MARK = /^(?:w|u\d\d)$/;

/**
 * What to look for besides the text itself: «Arsenal femenino» -> «arsenal w», «chelsea sub-21» -> «chelsea u21». Null for a text without
 * one of those words, and for a word alone: its mark is in hundreds of names.
 */
export function storedSide(typed: string): string | null {
  const text = fold(typed).trim().split(/\s+/).join(" ");
  const words = text.replace(AGE, "$1u$2").split(" ");
  const names = words.filter((w) => !WOMEN.test(w) && !MARK.test(w));
  if (names.length === 0) return null;
  const marks = words.filter((w) => MARK.test(w));
  if (words.some((w) => WOMEN.test(w)) && !marks.includes("w")) marks.unshift("w");
  const side = [...names, ...marks].join(" ");
  return side === text ? null : side;
}

/** Whether a stored name carries every mark of a side: «Arsenal W» those of «arsenal w», neither «Arsenal» nor «Arsenal U21». */
export function carries(name: string, side: string): boolean {
  const words = fold(name).split(/\s+/);
  return side.split(" ").every((word) => !MARK.test(word) || words.includes(word));
}

/** Whether some names hold what was typed, as it is written or by the marks: a list that is searched without asking the API. */
export function holdsSide(names: string, typed: string): boolean {
  if (holds(names, typed.trim())) return true;
  const side = storedSide(typed);
  if (side === null) return false;
  const hay = ` ${fold(names)} `;
  return side
    .split(" ")
    .every((word) => (MARK.test(word) ? hay.includes(` ${word} `) : hay.includes(word)));
}
