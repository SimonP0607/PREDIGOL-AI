/**
 * A competition's country in the reader's language.
 *
 * The API stores the provider's English name ("Netherlands") and, when it has one, an
 * ISO code ("NL", or "GB-ENG" for the home nations). The code is what gets translated;
 * "World" competitions (friendlies, Nations League...) carry no country at all.
 */
import { getLocale, intlTag, t, translateOr } from "@/lib/i18n";

const NAMES = new Map<string, Intl.DisplayNames | null>();

function displayNames(tag: string): Intl.DisplayNames | null {
  if (!NAMES.has(tag)) {
    try {
      NAMES.set(tag, new Intl.DisplayNames([tag], { type: "region" }));
    } catch {
      NAMES.set(tag, null);
    }
  }
  return NAMES.get(tag) ?? null;
}

/**
 * The code a competition's country goes by: the stored one or, for the competitions that come without it («Non League Premier»,
 * England), the one its English name stands for. The same country is then one, whichever way it was stored (UX-351).
 */
export function countryCode(
  country: string | null | undefined,
  code: string | null | undefined,
): string | null {
  return (code ?? "").trim().toUpperCase() || codeFromEnglish(country);
}

/** What football calls them, where Intl says something else («Côte d’Ivoire», «RAE de Hong Kong (China)», «Myanmar (Birmania)») or nothing (GB-*). */
const OWN_NAMES = new Set([
  "GB-ENG",
  "GB-SCT",
  "GB-WLS",
  "GB-NIR",
  "CI",
  "CD",
  "HK",
  "MM",
  "MO",
  "PS",
]);

/** A country's name in the reader's language; null for a code that is not one. */
export function regionName(code: string): string | null {
  if (OWN_NAMES.has(code)) return translateOr(`matches.country.${code}`, "") || null;
  if (!/^[A-Z]{2}$/.test(code)) return null;
  try {
    const local = displayNames(intlTag())?.of(code);
    return local && local !== code ? local : null;
  } catch {
    return null;
  }
}

export function countryLabel(
  country: string | null | undefined,
  code: string | null | undefined,
): string | null {
  const name = (country ?? "").trim();
  if (!name || name.toLowerCase() === "world") return null;
  // an unknown code: the stored name stands
  return regionName(countryCode(name, code) ?? "") ?? name;
}

/**
 * The provider's spellings that are not the English name Intl gives the country («USA», «Czech Republic», «Turkey»): the
 * code they stand for. The home nations are GB-*, named from the catalogs.
 */
export const SPELLINGS: Record<string, string> = {
  usa: "US",
  "united states of america": "US",
  "korea republic": "KR",
  "korea dpr": "KP",
  "czech republic": "CZ",
  turkey: "TR",
  turkiye: "TR",
  "ivory coast": "CI",
  "cote d ivoire": "CI",
  bosnia: "BA",
  "bosnia and herzegovina": "BA",
  macedonia: "MK",
  "fyr macedonia": "MK",
  "chinese taipei": "TW",
  "hong kong": "HK",
  "cape verde": "CV",
  "cape verde islands": "CV",
  "congo dr": "CD",
  "dr congo": "CD",
  "trinidad and tobago": "TT",
  "republic of ireland": "IE",
  "rep of ireland": "IE",
  palestine: "PS",
  myanmar: "MM",
  england: "GB-ENG",
  scotland: "GB-SCT",
  wales: "GB-WLS",
  "northern ireland": "GB-NIR",
};

/** «Czech-Republic», «Côte d'Ivoire» -> «czech republic», «cote d ivoire»: how a name is compared. */
export function plain(name: string): string {
  return name
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

let english: Map<string, string> | null = null;

/** Codes Intl names that are not a country a referee comes from (the EU, the UN, «Unknown Region», pseudo-locales). */
const NOT_COUNTRIES = new Set(["EU", "EZ", "UN", "ZZ", "QO", "XA", "XB"]);

/**
 * Codes ISO withdrew and Intl still names as the country that took their place: «France» is FX as well as FR, «Russia» SU, «Serbia» YU. The
 * last one read won, so a country stored without its code got one that no region and no filter knows (UX-548).
 */
const WITHDRAWN = new Set("AN BU CS DD DY FX HV NH RH SU TP UK VD YD YU ZR".split(" "));

/** Every region's English name, as Intl spells it, to its ISO code: built once. */
export function englishCodes(): Map<string, string> {
  if (english) return english;
  english = new Map();
  const names = displayNames("en");
  if (!names) return english;
  const A = "A".charCodeAt(0);
  for (let i = 0; i < 26; i++) {
    for (let j = 0; j < 26; j++) {
      const code = String.fromCharCode(A + i, A + j);
      if (NOT_COUNTRIES.has(code) || WITHDRAWN.has(code)) continue;
      try {
        const name = names.of(code);
        if (name && name !== code) english.set(plain(name), code);
      } catch {
        /* not a region code */
      }
    }
  }
  return english;
}

/** The code of a country the provider names in English; null when the name cannot be matched to one with certainty. */
function codeFromEnglish(country: string | null | undefined): string | null {
  const key = plain(country ?? "");
  if (!key) return null;
  const codes = englishCodes();
  // Intl writes «Antigua & Barbuda», the provider «Antigua and Barbuda»
  return SPELLINGS[key] ?? codes.get(key) ?? codes.get(key.replaceAll(" and ", " ")) ?? null;
}

/**
 * A country the provider names only in English («Spain», «Czech-Republic», «England»), in the reader's language
 * («España», «República Checa», «Inglaterra»). Null when the name cannot be matched to a country with certainty: a name in
 * the provider's English is never shown to a Spanish reader, it is left out.
 */
export function countryFromEnglish(country: string | null | undefined): string | null {
  const code = codeFromEnglish(country);
  return code ? regionName(code) : null;
}

/** «Germany W», «Brazil U20», «Arsenal W», «Barcelona W U19»: a name and the marks the provider writes after it. */
const MARKED = /^(.+?)( W)?(?: U(\d{2}))?( W)?$/i;

/**
 * A national side is named after its country, in the provider's English («Denmark», «Brazil U20», «Germany W»): in the reader's
 * language, women's and age-group sides too («Brasil Sub-20», «Alemania Femenina»). Null for a side that is not a country's.
 */
export function nationName(name: string | null | undefined): string | null {
  const parts = MARKED.exec((name ?? "").trim());
  const country = countryFromEnglish(parts?.[1]);
  if (!country) return null;
  return [
    country,
    parts?.[2] || parts?.[4] ? t("matches.national.women") : null,
    parts?.[3] ? t("matches.national.under", { n: parts[3] }) : null,
  ]
    .filter(Boolean)
    .join(" ");
}

/**
 * A club's women's or age-group side by its name in the reader's language: «Arsenal W» is «Arsenal Femenino», and «Chelsea U21», «Chelsea
 * Sub-21» (UX-550). Null for a name with neither mark: a club keeps its own.
 */
export function clubSide(name: string | null | undefined): string | null {
  const parts = MARKED.exec((name ?? "").trim());
  const women = !!(parts?.[2] || parts?.[4]);
  if (!parts?.[1] || !(women || parts[3])) return null;
  return [
    parts[1],
    women ? t("matches.national.club") : null,
    parts[3] ? t("matches.national.under", { n: parts[3] }) : null,
  ]
    .filter(Boolean)
    .join(" ");
}

/**
 * A tournament between countries, or one of clubs the provider names in plain English («World Cup», «Friendlies Clubs»), in the
 * reader's language. Null for a competition that keeps its own name («Serie A», «UEFA Champions League»).
 */
export function tournamentName(name: string | null | undefined): string | null {
  const key = nameKey(name);
  return key ? translateOr(`matches.tournament.${key}`, "") || null : null;
}

/** «la República Dominicana», «las Islas Feroe», «los Países Bajos»: the countries Spanish says with their article inside a name. */
function withArticle(place: string): string {
  if (getLocale() !== "es") return place;
  if (/^República /.test(place)) return `la ${place}`;
  if (/^Islas /.test(place)) return `las ${place}`;
  return /^(Países Bajos|Emiratos|Territorios)/.test(place) ? `los ${place}` : place;
}

/** The nouns the provider files any country's cup under. */
const COMMON_NOUNS: ReadonlySet<string> = new Set(["cup", "super_cup", "league_cup"]);

/**
 * A country's competition the provider names with a common noun («Cup», «Super Cup», «League Cup», the «FA Cup» of Scotland) or as it no
 * longer is («Feminine Division 1»): «Copa de Bélgica», «Supercopa de España» (IA-511). By country and name, because the noun alone is
 * a dozen competitions. A cup of a country nobody has written there is said by its noun and its country, in the reader's language:
 * «Super Cup» of Algeria, in the calendar of a club, is «Supercopa de Argelia» (UX-557). Null for the ones that have a name of their own.
 */
export function domesticName(
  name: string | null | undefined,
  country: string | null | undefined,
): string | null {
  const key = nameKey(name);
  const where = nameKey(country);
  const own = key && where ? translateOr(`matches.domestic.${where}.${key}`, "") || null : null;
  if (own !== null || !COMMON_NOUNS.has(key)) return own;
  const place = countryFromEnglish(country);
  return place ? t(`matches.common.${key}`, { country: withArticle(place) }) : null;
}

/**
 * A competition's name with its country: «Championship · Escocia». Some twenty names belong to more than one country («Premier League»,
 * «Primera División»), so a list, a filter or a heading that mixes countries says which (UX-475). The name alone for a competition of
 * many countries, and for one that says its country already («Supercopa de España»).
 */
export function competitionLabel(c: {
  name: string;
  country?: string | null | undefined;
  country_code?: string | null | undefined;
}): string {
  const country = countryLabel(c.country, c.country_code);
  return country && !plain(c.name).includes(plain(country)) ? `${c.name} · ${country}` : c.name;
}

/** «Division Profesional - Apertura» -> «division_profesional_apertura», the key of a name in the dictionary. */
export function nameKey(name: string | null | undefined): string {
  return (name ?? "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");
}
