/**
 * The UI strings of the first visit, per language and namespace. A key is "<namespace>.<path>", e.g.
 * "nav.home" or "picks.empty.title". What only one screen or only the console says travels with that screen
 * instead (`textsOf` in texts.ts, UX-349): its text file adds the namespace, and lazyNamespaces.test.ts checks that whoever
 * uses it imports it. The same keys in both languages (src/lib/i18n/i18n.test.ts checks it).
 */
import esAdmin from "@/locales/es/admin.json";
import esAuth from "@/locales/es/auth.json";
import esCommon from "@/locales/es/common.json";
import esErrors from "@/locales/es/errors.json";
import esHome from "@/locales/es/home.json";
import esLive from "@/locales/es/live.json";
import esMarkets from "@/locales/es/markets.json";
import esMatch from "@/locales/es/match.json";
import esMatches from "@/locales/es/matches.json";
import esNav from "@/locales/es/nav.json";
import esOdds from "@/locales/es/odds.json";
import esParlays from "@/locales/es/parlays.json";
import esPicks from "@/locales/es/picks.json";
import esProfile from "@/locales/es/profile.json";
import esCenter from "@/locales/es/center.json";
import esRecords from "@/locales/es/records.json";
import esGlossary from "@/locales/es/glossary.json";
import esLegal from "@/locales/es/legal.json";
import esTransparency from "@/locales/es/transparency.json";
import esOnboarding from "@/locales/es/onboarding.json";
import esGuides from "@/locales/es/guides.json";
import esSupport from "@/locales/es/support.json";
import esPush from "@/locales/es/push.json";
import esExplain from "@/locales/es/explain.json";
import esIntelligence from "@/locales/es/intelligence.json";
import esProfiles from "@/locales/es/profiles.json";
import esStats from "@/locales/es/stats.json";
import esNotices from "@/locales/es/notices.json";
import esExplorer from "@/locales/es/explorer.json";
import enAdmin from "@/locales/en/admin.json";
import enAuth from "@/locales/en/auth.json";
import enCommon from "@/locales/en/common.json";
import enErrors from "@/locales/en/errors.json";
import enHome from "@/locales/en/home.json";
import enLive from "@/locales/en/live.json";
import enMarkets from "@/locales/en/markets.json";
import enMatch from "@/locales/en/match.json";
import enMatches from "@/locales/en/matches.json";
import enNav from "@/locales/en/nav.json";
import enOdds from "@/locales/en/odds.json";
import enParlays from "@/locales/en/parlays.json";
import enPicks from "@/locales/en/picks.json";
import enProfile from "@/locales/en/profile.json";
import enCenter from "@/locales/en/center.json";
import enRecords from "@/locales/en/records.json";
import enGlossary from "@/locales/en/glossary.json";
import enLegal from "@/locales/en/legal.json";
import enTransparency from "@/locales/en/transparency.json";
import enOnboarding from "@/locales/en/onboarding.json";
import enGuides from "@/locales/en/guides.json";
import enSupport from "@/locales/en/support.json";
import enPush from "@/locales/en/push.json";
import enExplain from "@/locales/en/explain.json";
import enIntelligence from "@/locales/en/intelligence.json";
import enProfiles from "@/locales/en/profiles.json";
import enStats from "@/locales/en/stats.json";
import enNotices from "@/locales/en/notices.json";
import enExplorer from "@/locales/en/explorer.json";

export type Locale = "es" | "en";

/** Each language named in itself - the same in every language (plan UX, A1, F08: the switch said "ES" / "EN"). */
export const LOCALE_NAMES: Readonly<Record<Locale, string>> = { es: "Español", en: "English" };
export type Catalog = { [key: string]: string | Catalog };

export const CATALOGS: Record<Locale, Catalog> = {
  es: {
    admin: esAdmin,
    auth: esAuth,
    common: esCommon,
    errors: esErrors,
    home: esHome,
    live: esLive,
    markets: esMarkets,
    match: esMatch,
    matches: esMatches,
    nav: esNav,
    odds: esOdds,
    parlays: esParlays,
    picks: esPicks,
    profile: esProfile,
    center: esCenter,
    records: esRecords,
    glossary: esGlossary,
    legal: esLegal,
    transparency: esTransparency,
    onboarding: esOnboarding,
    guides: esGuides,
    support: esSupport,
    push: esPush,
    explain: esExplain,
    notices: esNotices,
    explorer: esExplorer,
    intelligence: esIntelligence,
    profiles: esProfiles,
    stats: esStats,
  },
  en: {
    admin: enAdmin,
    auth: enAuth,
    common: enCommon,
    errors: enErrors,
    home: enHome,
    live: enLive,
    markets: enMarkets,
    match: enMatch,
    matches: enMatches,
    nav: enNav,
    odds: enOdds,
    parlays: enParlays,
    picks: enPicks,
    profile: enProfile,
    center: enCenter,
    records: enRecords,
    glossary: enGlossary,
    legal: enLegal,
    transparency: enTransparency,
    onboarding: enOnboarding,
    guides: enGuides,
    support: enSupport,
    push: enPush,
    explain: enExplain,
    notices: enNotices,
    explorer: enExplorer,
    intelligence: enIntelligence,
    profiles: enProfiles,
    stats: enStats,
  },
};
