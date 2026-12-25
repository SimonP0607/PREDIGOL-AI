/**
 * The account centre (plan UX, B1; section 21): the profile in eight blocks - Cuenta, Fútbol, Idioma y zona,
 * Notificaciones, Privacidad, Seguridad, Membresía and Ayuda - each a card that folds (folded under 1024 px, with the one
 * line it says from GET /me/account; open at a desk). An e-mail's button or a page leads to a block by its address:
 * /profile#privacy, #notifications, #membership, #football. Preferences are stored on the account.
 */
import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "@tanstack/react-router";
import { useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import {
  Bell,
  CalendarClock,
  Check,
  KeyRound,
  Languages,
  LifeBuoy,
  Lock,
  Loader2,
  LogOut,
  MapPin,
  ShieldCheck,
  Star,
  UserRound,
} from "lucide-react";
import { useWellbeing, useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { Me } from "@/lib/api/v1/types_auth";
import { LOCALES, t, useI18n, type Locale } from "@/lib/i18n";
import { t as wellbeingText } from "@/product/wellbeing/wellbeingText";
import { LOCALE_NAMES } from "@/lib/i18n/catalogs";
import { detectTimeZone, formatTime, listTimeZones, zoneAbbrev, zoneName } from "@/lib/time";
import { findTimeZones } from "@/lib/timeZones";
import { PageTitle, errorMessage } from "@/product/shared/States";
import { LiveApiError } from "@/lib/api/v1/client";
import { cn } from "@/lib/utils";
import { AccessPanel, SessionsPanel, TwoFactorPanel } from "./SecurityPanels";
import { NotificationsPanel } from "./NotificationsPanel";
import { MembershipCard } from "@/product/membership/MembershipCard";
import { PrivacyPanel } from "./PrivacyPanel";
import { FootballPanel } from "@/product/favorites/FootballPanel";
import { AccountPanel } from "./AccountPanel";
import { useGuideScreen } from "@/product/guides/context";
import { BlockRow, SectionScreen } from "./Block";
import { DisplaySettings } from "./DisplaySettings";
import { WellbeingSettings } from "./WellbeingSettings";
import { RadioCards } from "./RadioCards";

/** What a language changes, said in that language (sheet U03). */
const LOCALE_HINTS: Record<Locale, string> = {
  es: "Textos, fechas y números con coma decimal",
  en: "Texts, dates and numbers with a decimal point",
};
import { HelpPanel } from "./HelpPanel";
import { blockOfHash, blockSummary, type BlockKey } from "./centre";
import { buttonVariants } from "@/components/ui/button";
import type { AccountSummary } from "@/lib/api/v1/types_account";
import { fieldVariants } from "@/components/ui/field";

function TimeZonePicker() {
  const auth = useAuth();
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const zones = useMemo(listTimeZones, []);
  const device = detectTimeZone();
  const current = auth.timeZone;
  const matches = useMemo(() => findTimeZones(zones, query).slice(0, 60), [query, zones]);

  async function choose(zone: string) {
    setBusy(zone);
    setError(null);
    try {
      await auth.updatePreferences({ timezone: zone });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className="numeric rounded-md border border-gold/40 bg-gold-soft px-2 py-1 text-sm font-semibold text-gold-strong"
          data-testid="current-timezone"
        >
          {current} · {zoneAbbrev(Date.now(), current)}
        </span>
        {/* The zone in words, in the reader's language (plan UX, A1, F09). */}
        <span className="text-xs text-foreground" data-testid="current-timezone-name">
          {zoneName(current)}
        </span>
        <span className="text-xs text-muted-foreground">
          {t("profile.currentTime", { time: formatTime(Date.now()) })}
        </span>
      </div>
      {device !== current ? (
        <button
          type="button"
          onClick={() => void choose(device)}
          className={buttonVariants({ variant: "secondary", size: "xs" })}
        >
          <MapPin aria-hidden className="h-3.5 w-3.5" />
          {t("profile.detect", { zone: device })}
        </button>
      ) : null}
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder={t("profile.searchZoneHint")}
        aria-label={t("profile.searchZone")}
        data-testid="timezone-search"
        className={fieldVariants({ size: "sm" })}
      />
      {matches.length === 0 ? (
        <p role="status" className="text-sm text-muted-foreground" data-testid="timezone-none">
          {t("common.searchEmpty")}
        </p>
      ) : null}
      <ul
        className={cn(
          "max-h-64 overflow-y-auto rounded-md border border-border",
          matches.length === 0 && "hidden",
        )}
        role="listbox"
        aria-label={t("profile.timezone")}
      >
        {matches.map((z) => (
          // The item is only a wrapper: the option is the button, so the listbox owns its options (axe, line base of
          // A0: aria-required-parent, listitem and aria-required-children on this list).
          <li key={z} role="presentation">
            <button
              type="button"
              role="option"
              aria-selected={z === current}
              data-testid={`tz-${z}`}
              onClick={() => void choose(z)}
              disabled={busy !== null}
              className={cn(
                "flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm hover:bg-elevated pointer-coarse:min-h-11",
                z === current && "bg-elevated",
              )}
            >
              {/* it may go on to the next line after a slash, never inside «Johannesburg» (UX-482) */}
              <span className="min-w-0 break-words">
                {z.replace(/_/g, " ").replace(/\//g, "/\u200b")}
              </span>
              <span className="flex shrink-0 items-center gap-2 text-caption text-muted-foreground">
                {zoneAbbrev(Date.now(), z)}
                {busy === z ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : z === current ? (
                  <Check className="h-3.5 w-3.5 text-primary" />
                ) : null}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {error ? (
        <p role="alert" className="text-xs text-negative">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function PasswordForm() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string; problems?: string[] } | null>(
    null,
  );

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await v1.changePassword(current, next);
      setCurrent("");
      setNext("");
      setMessage({ ok: true, text: t("profile.passwordChanged") });
    } catch (err) {
      const problems =
        err instanceof LiveApiError ? err.problems.map((p) => t(`errors.problem.${p}`)) : [];
      setMessage({ ok: false, text: errorMessage(err), problems });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="grid gap-3 sm:grid-cols-2">
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("profile.currentPassword")}</span>
        <input
          type="password"
          autoComplete="current-password"
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
          className={cn(fieldVariants({ size: "sm" }), "mt-1")}
        />
      </label>
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("profile.newPassword")}</span>
        <input
          type="password"
          autoComplete="new-password"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          className={cn(fieldVariants({ size: "sm" }), "mt-1")}
        />
      </label>
      <p className="text-caption text-subtle-foreground sm:col-span-2">
        {t("profile.passwordRules")}
      </p>
      {message ? (
        <div
          role={message.ok ? "status" : "alert"}
          className={cn("text-xs sm:col-span-2", message.ok ? "text-positive" : "text-negative")}
        >
          {message.text}
          {message.problems?.length ? (
            <ul className="mt-1 list-disc pl-4">
              {message.problems.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
      <div className="sm:col-span-2">
        <button
          type="submit"
          disabled={busy || !current || !next}
          className={buttonVariants({ variant: "primary", size: "sm" })}
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />}
          {t("profile.changePassword")}
        </button>
      </div>
    </form>
  );
}

/** ``id``: the place an address names inside its section (/profile#sessions; centre.ts, PLACES). */
function Subsection({
  id,
  title,
  children,
}: {
  id?: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section
      id={id}
      className="scroll-mt-20 space-y-3 border-t border-border/70 pt-4 first:border-0 first:pt-0"
    >
      <h2 className="font-display text-sm font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function RegionPanel() {
  const auth = useAuth();
  const wellbeing = useWellbeing();
  const { locale } = useI18n();
  return (
    <div className="space-y-4" data-testid="region-panel">
      <Subsection id="language" title={t("profile.language")}>
        <p className="text-xs text-muted-foreground">{t("profile.languageHelp")}</p>
        {/* sheet U03: each language as a card that says what changes with it, in its own language */}
        <RadioCards<Locale>
          value={locale}
          onChange={(l) => void auth.setLocale(l)}
          label={t("profile.language")}
          testId="profile-lang"
          options={LOCALES.map((l) => ({
            value: l,
            lang: l,
            title: LOCALE_NAMES[l],
            body: LOCALE_HINTS[l],
          }))}
        />
      </Subsection>
      <Subsection id="timezone" title={t("profile.timezone")}>
        <p className="text-xs text-muted-foreground">{t("profile.timezoneHelp")}</p>
        <TimeZonePicker />
      </Subsection>
      <Subsection title={t("profile.display.title")}>
        <DisplaySettings />
      </Subsection>
      {/* «Solo fútbol» and the voluntary pause (PM-14-07; FBI_WELLBEING): nothing while the owner has not opened it */}
      {wellbeing.available ? (
        <Subsection id="wellbeing" title={wellbeingText("wellbeing.title")}>
          <WellbeingSettings />
        </Subsection>
      ) : null}
    </div>
  );
}

function SecurityPanel({ user }: { user: Me }) {
  return (
    <div className="space-y-4" data-testid="security-panel">
      <Subsection id="password" title={t("profile.centre.password")}>
        <PasswordForm />
      </Subsection>
      <Subsection id="mfa" title={t("profile.securityPanel.mfaTitle")}>
        <TwoFactorPanel user={user} />
      </Subsection>
      <Subsection id="sessions" title={t("profile.securityPanel.sessionsTitle")}>
        <SessionsPanel />
      </Subsection>
      <Subsection title={t("profile.securityPanel.accessTitle")}>
        <AccessPanel />
      </Subsection>
    </div>
  );
}

/** What each section is called and drawn with, on the index and on its own screen. */
function sectionsOf(user: Me, data: AccountSummary | undefined) {
  const all: Array<{
    key: BlockKey;
    icon: ReactNode;
    title: string;
    bare?: boolean;
    body: () => ReactNode;
  }> = [
    {
      key: "account",
      icon: <UserRound className="h-5 w-5" />,
      title: t("profile.account"),
      body: () => <AccountPanel user={user} summary={data} />,
    },
    {
      key: "football",
      icon: <Star className="h-5 w-5" />,
      title: t("onboarding.panel.title"),
      body: () => <FootballPanel />,
    },
    {
      key: "region",
      icon: <Languages className="h-5 w-5" />,
      title: t("profile.centre.region"),
      body: () => <RegionPanel />,
    },
    {
      key: "notifications",
      icon: <Bell className="h-5 w-5" />,
      title: t("profile.notifications.title"),
      body: () => <NotificationsPanel />,
    },
    {
      key: "privacy",
      icon: <Lock className="h-5 w-5" />,
      title: t("legal.privacy.title"),
      body: () => <PrivacyPanel />,
    },
    {
      key: "security",
      icon: <ShieldCheck className="h-5 w-5" />,
      title: t("profile.security"),
      body: () => <SecurityPanel user={user} />,
    },
    {
      key: "membership",
      icon: <CalendarClock className="h-5 w-5" />,
      title: t("profile.membership.title"),
      bare: true,
      body: () => <MembershipCard />,
    },
    {
      key: "help",
      icon: <LifeBuoy className="h-5 w-5" />,
      title: t("profile.centre.help.title"),
      body: () => <HelpPanel summary={data} />,
    },
  ];
  // the membership's section exists only for an account with one (the owner's has none)
  return all.filter((s) => s.key !== "membership" || Boolean(user.membership));
}

/**
 * The old addresses of the profile (decision 7): /profile#privacy, #language, #sessions - in e-mails, guides and links -
 * are sent to the section's screen, on arrival and when a link inside a section names another one. The hash is kept
 * when it is a place inside the section (#sessions in Seguridad), so the page can still bring it into view.
 */
function useOldAddress(current: BlockKey | null): void {
  const navigate = useNavigate();
  useEffect(() => {
    if (typeof window === "undefined") return;
    const go = () => {
      const raw = window.location.hash.replace(/^#/, "");
      const key = blockOfHash(raw);
      if (!key || key === current) return;
      void navigate({
        to: "/profile/$section",
        params: { section: key },
        ...(raw === key ? {} : { hash: raw }),
        replace: true,
      });
    };
    go();
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, [current, navigate]);
}

/** /profile: the index (sheet U01) - who the account is, the eight sections and the way out. */
/** The first letters of the name's first two words, as the account's badge (the same two the bar shows). */
export function identityInitials(name: string): string {
  const words = name
    .trim()
    .split(/[\s._-]+/)
    .filter(Boolean);
  const two = words.length > 1 ? words[0]![0]! + words[1]![0]! : (words[0] ?? "?").slice(0, 2);
  return two.toUpperCase();
}

/** An address as a screen shows it over someone's shoulder: its first letter, dots and its domain. */
export function maskedEmail(email: string): string {
  const at = email.lastIndexOf("@");
  if (at < 1) return email;
  return `${email[0]}•••••${email.slice(at)}`;
}

export function ProfileIndexPage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const user = auth.user;
  const summary = useQuery({ ...live.account, enabled: Boolean(user) });
  useOldAddress(null);
  useGuideScreen("profile", { ready: Boolean(user) });
  if (!user) return null;
  return (
    <ProfileIndex
      user={user}
      summary={summary}
      onSignOut={() => void auth.signOut().then(() => navigate({ to: "/login" }))}
    />
  );
}

function ProfileIndex({
  user,
  summary,
  onSignOut,
}: {
  user: Me;
  summary: UseQueryResult<AccountSummary>;
  onSignOut: () => void;
}) {
  const data = summary.data;
  const sections = sectionsOf(user, data);
  return (
    <div className="mx-auto max-w-3xl space-y-3" data-testid="account-centre">
      <PageTitle
        guide="profile"
        title={t("profile.title")}
        subtitle={t("profile.centre.subtitle")}
      />
      {/* who the account is, before its sections (sheet U01): the initials, the name and the address, part of it hidden */}
      <div
        className="card-surface flex items-center gap-3.5 rounded-feature px-4 py-3.5"
        data-testid="profile-identity"
      >
        <span
          aria-hidden
          className="flex h-14 w-14 shrink-0 items-center justify-center rounded-card border border-gold/45 bg-gold-soft font-display text-lg font-bold text-gold-strong"
        >
          {identityInitials(user.display_name)}
        </span>
        <span className="min-w-0">
          <span className="block truncate font-display text-lg font-bold leading-tight">
            {user.display_name}
          </span>
          <span className="block truncate text-caption text-muted-foreground">
            {maskedEmail(user.email)}
          </span>
        </span>
      </div>
      {summary.isError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center gap-2 rounded-control border border-border px-4 py-3 text-xs text-muted-foreground"
          data-testid="account-summary-error"
        >
          {t("profile.centre.summaryError")}
          <button
            type="button"
            onClick={() => void summary.refetch()}
            className={buttonVariants({ variant: "secondary", size: "xs" })}
          >
            {t("common.retry")}
          </button>
        </div>
      ) : null}
      {sections.map((s) => (
        <BlockRow
          key={s.key}
          id={s.key}
          icon={s.icon}
          title={s.title}
          summary={data ? blockSummary(s.key, data) : null}
          waiting={summary.isPending}
        />
      ))}
      <button
        type="button"
        onClick={onSignOut}
        className={cn(buttonVariants({ variant: "danger", size: "sm" }), "mt-2")}
      >
        <LogOut aria-hidden />
        {t("profile.signOut")}
      </button>
    </div>
  );
}

/** /profile/<section>: one section on its own screen (sheets U02-U07). An address that names none goes to the index. */
export function ProfileSectionPage({ section }: { section: string }) {
  const auth = useAuth();
  const navigate = useNavigate();
  const user = auth.user;
  const key = blockOfHash(section);
  const summary = useQuery({ ...live.account, enabled: Boolean(user) });
  useOldAddress(key);
  const known = key !== null && (key !== "membership" || Boolean(user?.membership));
  useEffect(() => {
    if (user && !known) void navigate({ to: "/profile", replace: true });
    // an alias in the path (/profile/language): the section's own address
    else if (user && key && key !== section)
      void navigate({ to: "/profile/$section", params: { section: key }, replace: true });
  }, [user, known, key, section, navigate]);
  // a place inside the section named by the address (#sessions): into view once the section is drawn
  useEffect(() => {
    if (!user || !known || typeof window === "undefined") return;
    const id = window.location.hash.replace(/^#/, "");
    if (!id || id === key) return;
    window.requestAnimationFrame(() =>
      document.getElementById(id)?.scrollIntoView({ block: "start" }),
    );
  }, [user, known, key]);
  if (!user || !known || !key) return null;
  return <ProfileSection user={user} data={summary.data} section={key} />;
}

function ProfileSection({
  user,
  data,
  section,
}: {
  user: Me;
  data: AccountSummary | undefined;
  section: BlockKey;
}) {
  const s = sectionsOf(user, data).find((x) => x.key === section);
  if (!s) return null;
  return (
    <SectionScreen id={s.key} icon={s.icon} title={s.title} bare={s.bare ?? false}>
      {s.body()}
    </SectionScreen>
  );
}
