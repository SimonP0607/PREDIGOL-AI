/**
 * The profile's index (UX-515; plan UX, B1): its sections, in the order a reader looks for them, the addresses that lead to each
 * and the one line each says, in the reader's words - pure, so every line is tested without a page. The counts come from
 * GET /me/account; never an internal word (a role, a shadow state, a set's name).
 */
import type { AccountSummary } from "@/lib/api/v1/types_account";
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { LOCALE_NAMES } from "@/lib/i18n/catalogs";
import { formatDateLong, zoneName } from "@/lib/time";
import { t as housesText } from "@/product/houses/housesText";
import { namesOf } from "@/product/houses/names";
import { t as wellbeingText } from "@/product/wellbeing/wellbeingText";

/** The sections, each also its own address: /profile/privacy, and /profile#privacy as the e-mails write it. */
export const BLOCKS = [
  "account",
  "membership",
  "football",
  "houses",
  "notifications",
  "region",
  "wellbeing",
  "privacy",
] as const;
export type BlockKey = (typeof BLOCKS)[number];

/**
 * Addresses of a place inside a section, and the section that holds it: the ones that already led into the profile (e-mails, Home,
 * the console) before they shared a screen. Each is the id of its place there. «Seguridad» is part of the account since UX-515.
 */
export const PLACES: Readonly<Record<string, BlockKey>> = {
  language: "region",
  timezone: "region",
  security: "account",
  sessions: "account",
  mfa: "account",
  password: "account",
};

/** Ayuda is a page of its own: the profile only leads to it, from its row and from its old addresses. */
export const HELP = "help";

/** The section an address names (#privacy, #football, #language), or null. */
export function blockOfHash(hash: string): BlockKey | null {
  const id = hash.replace(/^#/, "");
  if ((BLOCKS as readonly string[]).includes(id)) return id as BlockKey;
  return PLACES[id] ?? null;
}

function day(iso: string | null): string {
  return iso ? formatDateLong(iso) : "";
}

/** The account's state in words: «Activa», «En prueba hasta el 7 de noviembre», «Administrador». */
export function accountState(admin: boolean, m: MembershipSummary | null): string {
  if (admin) return t("common.roleAdmin");
  if (!m) return t("profile.centre.state.active");
  switch (m.state) {
    case "none":
      // registered and without its first month: it opens only what a limited account does
      return t(m.limited ? "profile.centre.state.none" : "profile.centre.state.active");
    case "active":
      return m.ends_at
        ? t("profile.centre.state.activeUntil", { date: day(m.ends_at) })
        : t("profile.centre.state.active");
    case "renewed":
      return t("profile.centre.state.activeUntil", { date: day(m.ends_at) });
    case "trial":
      return t("profile.centre.state.trial", { date: day(m.ends_at) });
    case "expiring":
      return m.kind === "trial"
        ? t("profile.centre.state.expiringTrial", { date: day(m.ends_at) })
        : t("profile.centre.state.expiring", { date: day(m.ends_at) });
    case "grace":
      return t("profile.centre.state.grace", { date: day(m.grace_until) });
    case "expired":
      return t("profile.centre.state.expired");
    case "suspended":
      return t("profile.centre.state.suspended");
  }
}

/** What the reader sees or chose not to: from the account itself (GET /auth/me), not from the summary. */
export interface WellbeingLine {
  footballOnly: boolean;
  pausedUntil: string | null;
}

/** The rows of the index: the account and the membership have cards of their own above them. */
export type RowKey = Exclude<BlockKey, "account" | "membership"> | typeof HELP;

/** The line a row says. `places`: the names of the reader's houses and markets, which are not in the account's summary (UX-568). */
export function blockSummary(
  key: RowKey,
  a: AccountSummary,
  wellbeing: WellbeingLine = { footballOnly: false, pausedUntil: null },
  places: readonly string[] = [],
): string {
  switch (key) {
    case "football": {
      const { leagues, teams, suggested } = a.football;
      if (suggested) return t("profile.centre.summary.footballSuggested");
      if (leagues === 0 && teams === 0) return t("profile.centre.summary.footballNone");
      const parts = [
        teams > 0 ? t("profile.centre.summary.teams", { count: teams, n: teams }) : null,
        leagues > 0 ? t("profile.centre.summary.leagues", { count: leagues, n: leagues }) : null,
      ].filter((p): p is string => p !== null);
      return parts.join(" · ");
    }
    case "houses":
      return places.length > 0 ? namesOf(places) : housesText("mybooks.summaryNone");
    case "region": {
      const language =
        LOCALE_NAMES[a.region.language as keyof typeof LOCALE_NAMES] ?? a.region.language;
      return `${language} · ${zoneName(a.region.timezone)}`;
    }
    case "notifications": {
      const n = a.notifications;
      if (n.email_status === "bounced") return t("profile.centre.summary.emailBounced");
      if (n.email_status === "complained") return t("profile.centre.summary.emailComplained");
      return t("profile.centre.summary.notices");
    }
    case "wellbeing":
      if (wellbeing.pausedUntil)
        return wellbeingText("wellbeing.summary.paused", { date: day(wellbeing.pausedUntil) });
      return wellbeingText(
        wellbeing.footballOnly ? "wellbeing.summary.on" : "wellbeing.summary.off",
      );
    case "privacy": {
      const p = a.privacy;
      if (p.consents_due.length > 0)
        return t("profile.centre.summary.consentsDue", {
          count: p.consents_due.length,
          n: p.consents_due.length,
        });
      if (p.open_requests > 0)
        return p.next_deadline
          ? t("profile.centre.summary.requestsUntil", {
              count: p.open_requests,
              n: p.open_requests,
              date: day(p.next_deadline),
            })
          : t("profile.centre.summary.requests", { count: p.open_requests, n: p.open_requests });
      return t("profile.centre.summary.privacyOk");
    }
    case HELP: {
      const h = a.help;
      if (h.answered > 0)
        return t("profile.centre.summary.answered", { count: h.answered, n: h.answered });
      if (h.waiting > 0)
        return t("profile.centre.summary.waiting", { count: h.waiting, n: h.waiting });
      return t("profile.centre.summary.helpNone");
    }
  }
}

/** The server's rule (`fbi.auth.names`, SEG-044): the same for whoever signs up and for whoever changes it later. */
export const ALIAS_MAX = 24;

/** The alias as the server will keep it, or the reason it cannot be: never empty, never longer than 24. */
export function aliasProblem(raw: string): "empty" | "long" | null {
  const value = raw.trim();
  if (!value) return "empty";
  if (value.length > ALIAS_MAX) return "long";
  return null;
}
