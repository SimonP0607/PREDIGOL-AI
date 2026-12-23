/**
 * The derbies and the clásicos by their name (UX-412; the owner's yes of 23-dec-2026): «El derbi sevillano» in the header of the match and
 * «Derbi sevillano» under its teams in the list of Partidos. The API gives the name with its article, as it goes after «Es…»
 * (`MatchSummary.rivalry`, IA-531); here it opens a line, or stands alone in a mark. A match without a name says nothing: that two clubs
 * share a city makes no derby.
 */
import type { MatchSummary, RivalryName } from "@/lib/api/v1/types";
import { getLocale, intlTag } from "@/lib/i18n";

type Named = Pick<MatchSummary, "rivalry">;

/** The article of a common name; the one of a proper name stays («El Tráfico», «Le Classique»): it is written with a capital. */
const ARTICLE = /^(?:el|la|un|una|the|an?) /;
/** «del fútbol argentino», "of Argentine football": in the list its competition, with its flag, is written above. */
const WHOSE = / (?:del fútbol \p{Ll}+|of \p{Lu}\p{L}+ football)$/u;

function nameOf(r: RivalryName): string {
  return getLocale() === "en" ? r.en : r.es;
}

function opened(name: string): string {
  return name.charAt(0).toLocaleUpperCase(intlTag()) + name.slice(1);
}

/** «El derbi sevillano», «Un clásico del fútbol portugués»: whole, as a line of the header. */
export function rivalryLine(m: Named): string | null {
  return m.rivalry ? opened(nameOf(m.rivalry)) : null;
}

/** «Derbi sevillano», «Superclásico»: the mark of a row of the list. */
export function rivalryTag(m: Named): string | null {
  return m.rivalry ? opened(nameOf(m.rivalry).replace(ARTICLE, "").replace(WHOSE, "")) : null;
}
