import { getLocale } from "@/lib/i18n";

const RULES = new Intl.PluralRules("en", { type: "ordinal" });
const ENDING: Partial<Record<Intl.LDMLPluralRule, string>> = { one: "st", two: "nd", few: "rd" };

/** A place in a table: «2.º», «2nd». */
export function ordinal(n: number): string {
  return getLocale() === "en" ? `${n}${ENDING[RULES.select(n)] ?? "th"}` : `${n}.º`;
}
