/**
 * In a women's side the page speaks of women (UX-551): «Arquera», «Delantera», «Sancionada». Only Spanish needs it - English says the same
 * of everybody -, so a text keeps one key and its words change as it goes out. Only a text about a player, or about the players of a side,
 * comes through here: «Fuera del estadio» has nothing to do with it.
 */
import { getLocale } from "@/lib/i18n";

/** Who is spoken of, and what is said of him. */
const SAID: ReadonlyMap<string, string> = new Map([
  ["arquero", "arquera"],
  ["arqueros", "arqueras"],
  ["delantero", "delantera"],
  ["delanteros", "delanteras"],
  ["jugador", "jugadora"],
  ["jugadores", "jugadoras"],
  ["goleador", "goleadora"],
  ["goleadores", "goleadoras"],
  ["capitán", "capitana"],
  ["sancionado", "sancionada"],
  ["lesionado", "lesionada"],
  ["recuperado", "recuperada"],
  ["convocado", "convocada"],
  ["inactivo", "inactiva"],
  ["apto", "apta"],
]);

/** Only right before one of those: «otro jugador», never «un dedo de la mano». */
const BEFORE: ReadonlyMap<string, string> = new Map([
  ["un", "una"],
  ["el", "la"],
  ["los", "las"],
  ["del", "de la"],
  ["al", "a la"],
  ["este", "esta"],
  ["ese", "esa"],
  ["otro", "otra"],
]);

/** The last group of a squad, on its own line. */
const ALONE = "Otros";

/** The mark a women's side carries in its name, as it is stored («Arsenal W») or as the page says it («Alemania Femenina»). */
const MARK = /\s(?:W|Women|Femenin[oa])(?:\s(?:U|Sub-)\d{2})?$/;

export function womenSide(name: string | null | undefined): boolean {
  return MARK.test((name ?? "").trim());
}

/** The text as it is, or as it is said of women. */
export function ofWomen(text: string, women: boolean): string {
  if (!women || getLocale() !== "es") return text;
  if (text === ALONE) return "Otras";
  return text.replace(/\p{L}+/gu, (word, at: number) => {
    const next = /^\s(\p{L}+)/u.exec(text.slice(at + word.length))?.[1]?.toLowerCase();
    const low = word.toLowerCase();
    const said = SAID.get(low) ?? (next && SAID.has(next) ? BEFORE.get(low) : undefined);
    if (!said) return word;
    return word[0] === low[0] ? said : said[0]!.toUpperCase() + said.slice(1);
  });
}
