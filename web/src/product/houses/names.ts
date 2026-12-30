/** The names of the reader's houses and markets in a sentence (UX-568). */
import { intlTag } from "@/lib/i18n";
import { t } from "./housesText";

const NAMED = 3;

/** «Betano, Bet365 y Polymarket»; of more than four, the first three and how many more: «Betano, Bet365, Pinnacle y 4 más». */
export function namesOf(names: readonly string[]): string {
  const said =
    names.length > NAMED + 1
      ? [...names.slice(0, NAMED), t("mybooks.others", { count: names.length - NAMED })]
      : names;
  return new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(said);
}
