/**
 * The Spanish of the first visit's namespaces: what every reader downloads (UX-349, UX-360). `router.tsx` puts it in place before
 * anything is drawn, and nothing else imports it: a deploy that changes a text changes this file's chunk and the entry, and the rest of
 * the app stays in the reader's cache (UX-366). Its English is english.ts, for a reader who has the product in English.
 */
import auth from "@/locales/es/auth.json";
import center from "@/locales/es/center.json";
import common from "@/locales/es/common.json";
import errors from "@/locales/es/errors.json";
import explain from "@/locales/es/explain.json";
import explorer from "@/locales/es/explorer.json";
import glossary from "@/locales/es/glossary.json";
import guides from "@/locales/es/guides.json";
import home from "@/locales/es/home.json";
import intelligence from "@/locales/es/intelligence.json";
import legal from "@/locales/es/legal.json";
import live from "@/locales/es/live.json";
import markets from "@/locales/es/markets.json";
import match from "@/locales/es/match.json";
import matches from "@/locales/es/matches.json";
import nav from "@/locales/es/nav.json";
import notices from "@/locales/es/notices.json";
import odds from "@/locales/es/odds.json";
import onboarding from "@/locales/es/onboarding.json";
import parlays from "@/locales/es/parlays.json";
import picks from "@/locales/es/picks.json";
import profile from "@/locales/es/profile.json";
import profiles from "@/locales/es/profiles.json";
import push from "@/locales/es/push.json";
import records from "@/locales/es/records.json";
import stats from "@/locales/es/stats.json";
import support from "@/locales/es/support.json";
import transparency from "@/locales/es/transparency.json";
import { CATALOGS, type Catalog } from "./catalogs";

const SPANISH: Record<string, Catalog> = {
  auth,
  common,
  errors,
  home,
  live,
  markets,
  match,
  matches,
  nav,
  odds,
  parlays,
  picks,
  profile,
  center,
  records,
  glossary,
  legal,
  transparency,
  onboarding,
  guides,
  support,
  push,
  explain,
  notices,
  explorer,
  intelligence,
  profiles,
  stats,
};

/** Puts the words where `translate` looks. A namespace already there stays. */
export function addSpanish(): void {
  for (const [namespace, words] of Object.entries(SPANISH)) CATALOGS.es[namespace] ??= words;
}

addSpanish();
