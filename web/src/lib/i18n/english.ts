/**
 * The English of the first visit's namespaces (catalogs.ts has the Spanish): a chunk of its own, which only a reader who has the
 * product in English downloads (UX-360). The server imports it at its start (src/server.ts): it writes the head in both.
 */
import admin from "@/locales/en/admin.json";
import auth from "@/locales/en/auth.json";
import center from "@/locales/en/center.json";
import common from "@/locales/en/common.json";
import errors from "@/locales/en/errors.json";
import explain from "@/locales/en/explain.json";
import explorer from "@/locales/en/explorer.json";
import glossary from "@/locales/en/glossary.json";
import guides from "@/locales/en/guides.json";
import home from "@/locales/en/home.json";
import intelligence from "@/locales/en/intelligence.json";
import legal from "@/locales/en/legal.json";
import live from "@/locales/en/live.json";
import markets from "@/locales/en/markets.json";
import match from "@/locales/en/match.json";
import matches from "@/locales/en/matches.json";
import nav from "@/locales/en/nav.json";
import notices from "@/locales/en/notices.json";
import odds from "@/locales/en/odds.json";
import onboarding from "@/locales/en/onboarding.json";
import parlays from "@/locales/en/parlays.json";
import picks from "@/locales/en/picks.json";
import profile from "@/locales/en/profile.json";
import profiles from "@/locales/en/profiles.json";
import push from "@/locales/en/push.json";
import records from "@/locales/en/records.json";
import stats from "@/locales/en/stats.json";
import support from "@/locales/en/support.json";
import transparency from "@/locales/en/transparency.json";
import { CATALOGS, type Catalog } from "./catalogs";

const ENGLISH: Record<string, Catalog> = {
  admin,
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
  records,
  glossary,
  legal,
  transparency,
  onboarding,
  guides,
  support,
  push,
  intelligence,
  profiles,
  stats,
  notices,
  center,
  explain,
  explorer,
};

/** Puts the words where `translate` looks. A namespace already there stays. */
export function addEnglish(): void {
  for (const [namespace, words] of Object.entries(ENGLISH)) CATALOGS.en[namespace] ??= words;
}

addEnglish();
