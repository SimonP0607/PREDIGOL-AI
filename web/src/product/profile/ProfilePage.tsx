/**
 * Perfil (UX-515; plan UX, B1; section 21; sheets U01-U07): who the account is and its membership first, then one list with the
 * rest - teams and leagues, notices and e-mails, language and hours, «solo fútbol», privacy - and Ayuda, which is a page of its
 * own. Each opens on its own screen. An e-mail's button or a page leads to one by its address: /profile#privacy, #notifications,
 * #membership, #sessions. Preferences are stored on the account.
 */
import { useEffect, type ReactNode } from "react";
import { Link, useNavigate } from "@tanstack/react-router";
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import {
  Bell,
  CalendarClock,
  ChevronRight,
  Languages,
  LifeBuoy,
  Lock,
  LogOut,
  PauseCircle,
  Star,
  Store,
  UserRound,
} from "lucide-react";
import { useAuth, useNoPrices, useUxFixSwitches, useWellbeing } from "@/lib/auth/AuthProvider";
import { live } from "@/lib/api/v1/queries";
import type { AccountSummary } from "@/lib/api/v1/types_account";
import type { Me } from "@/lib/api/v1/types_auth";
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { buttonVariants } from "@/components/ui/button";
import { FootballPanel } from "@/product/favorites/FootballPanel";
import { useGuideScreen } from "@/product/guides/context";
import { HousesPanel } from "@/product/houses/HousesPanel";
import { t as housesText } from "@/product/houses/housesText";
import { useMyPlaces } from "@/product/houses/useMyPlaces";
import { MembershipCard } from "@/product/membership/MembershipCard";
import { membershipLine, membershipQuiet, showsDaysLeft } from "@/product/membership/membership";
import { Card, PageTitle } from "@/product/shared/States";
import { t as wellbeingText } from "@/product/wellbeing/wellbeingText";
import { AccountPanel } from "./AccountPanel";
import { BlockList, BlockRow, FOCUS, SectionScreen } from "./Block";
import { HELP, blockOfHash, blockSummary, type BlockKey, type RowKey } from "./centre";
import { NotificationsPanel } from "./NotificationsPanel";
import { PrivacyPanel } from "./PrivacyPanel";
import { RegionPanel } from "./RegionPanel";
import { WellbeingSettings } from "./WellbeingSettings";

interface Section {
  key: BlockKey;
  icon: ReactNode;
  title: string;
  /** One sentence under the title of its screen. */
  lead?: string;
  body: () => ReactNode;
}

/** What each section is called and drawn with, on the index and on its own screen. */
function useSections(user: Me | null, data: AccountSummary | undefined): Section[] {
  const wellbeing = useWellbeing().available;
  // in «solo fútbol» or a pause there are no odds to speak of: what the reader chose is kept, and back when it ends (PM-14-07)
  const noPrices = useNoPrices();
  const houses = useUxFixSwitches().myBooks && !noPrices;
  if (!user) return [];
  const all: Section[] = [
    {
      key: "account",
      icon: <UserRound />,
      title: t("profile.account"),
      body: () => <AccountPanel user={user} summary={data} />,
    },
    {
      key: "membership",
      icon: <CalendarClock />,
      title: t("profile.membership.title"),
      body: () => <MembershipCard />,
    },
    {
      key: "football",
      icon: <Star />,
      title: t("onboarding.panel.title"),
      lead: t("onboarding.panel.help"),
      body: () => <FootballPanel />,
    },
    {
      key: "houses",
      icon: <Store />,
      title: housesText("mybooks.title"),
      lead: housesText("mybooks.lead"),
      body: () => <HousesPanel />,
    },
    {
      key: "notifications",
      icon: <Bell />,
      title: t("profile.notifications.title"),
      body: () => <NotificationsPanel />,
    },
    {
      key: "region",
      icon: <Languages />,
      title: t("profile.centre.region"),
      body: () => <RegionPanel />,
    },
    {
      key: "wellbeing",
      icon: <PauseCircle />,
      title: wellbeingText("wellbeing.title"),
      lead: wellbeingText("wellbeing.intro"),
      body: () => <WellbeingSettings />,
    },
    {
      key: "privacy",
      icon: <Lock />,
      title: t("legal.privacy.title"),
      body: () => <PrivacyPanel />,
    },
  ];
  // the membership's section exists only for an account with one (the owner's has none); «Solo fútbol», once the owner opened it
  return all.filter(
    (s) =>
      (s.key !== "membership" || Boolean(user.membership)) &&
      (s.key !== "wellbeing" || wellbeing) &&
      (s.key !== "houses" || houses),
  );
}

/**
 * The old addresses of the profile (decision 7): /profile#privacy, #language, #sessions - in e-mails, guides and links -
 * are sent to the section's screen, on arrival and when a link inside a section names another one. The hash is kept
 * when it is a place inside the section (#sessions in Cuenta), so the page can still bring it into view.
 */
function useOldAddress(current: BlockKey | null): void {
  const navigate = useNavigate();
  useEffect(() => {
    if (typeof window === "undefined") return;
    const go = () => {
      const raw = window.location.hash.replace(/^#/, "");
      if (raw === HELP) {
        void navigate({ to: "/help", replace: true });
        return;
      }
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

/** /profile: the index (sheet U01) - who the account is, its membership, the rest in a list and the way out. */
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

/** Who the account is (sheet U01): the initials, the name and the address, part of it hidden; it opens «Cuenta y seguridad». */
function IdentityCard({ user }: { user: Me }) {
  return (
    <Card as="div" className="overflow-hidden rounded-feature p-0">
      <h2 className="m-0" data-guide="profile-account">
        <Link
          to="/profile/$section"
          params={{ section: "account" }}
          data-testid="profile-toggle-account"
          // lower on a phone held sideways: its guide's card is docked under it and must leave it in sight
          className={cn(
            "flex items-center gap-3.5 px-4 py-3.5 hover:bg-elevated/40 short:py-2",
            FOCUS,
          )}
        >
          <span
            aria-hidden
            className="flex h-14 w-14 shrink-0 items-center justify-center rounded-card border border-gold/45 bg-gold-soft font-display text-lg font-bold text-gold-strong short:h-11 short:w-11 short:text-base"
          >
            {identityInitials(user.display_name)}
          </span>
          <span className="min-w-0 flex-1" data-testid="profile-identity">
            <span className="block truncate font-display text-lg font-bold leading-tight">
              {user.display_name}
            </span>
            <span className="block truncate text-xs font-normal text-muted-foreground short:hidden">
              {maskedEmail(user.email)}
            </span>
            <span className="mt-1 block text-xs font-semibold text-primary short:mt-0.5">
              {t("profile.account")}
            </span>
          </span>
          <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
        </Link>
      </h2>
    </Card>
  );
}

/** Until when the account opens PrediGol, in the gold of the membership (sheet U07); it opens its screen. */
function MembershipRow({ membership: m }: { membership: MembershipSummary }) {
  const quiet = membershipQuiet(m);
  return (
    <Card as="div" premium className="overflow-hidden p-0">
      <h2 className="m-0" data-guide="profile-membership">
        <Link
          to="/profile/$section"
          params={{ section: "membership" }}
          data-testid="profile-toggle-membership"
          data-state={m.state}
          className={cn("flex items-center gap-3.5 px-4 py-3.5 hover:bg-white/[0.03]", FOCUS)}
        >
          <CalendarClock aria-hidden className="h-5 w-5 shrink-0 text-gold-strong" />
          <span className="min-w-0 flex-1">
            <span className="block text-title">{t("profile.membership.title")}</span>
            <span
              className="mt-0.5 block text-xs font-normal text-foreground-soft"
              data-testid="profile-summary-membership"
            >
              {membershipLine(m)}
            </span>
          </span>
          {quiet ? (
            showsDaysLeft(m) ? (
              <span className="numeric shrink-0 text-xs font-semibold text-gold-strong">
                {t("profile.membership.days", { count: m.days_left ?? 0 })}
              </span>
            ) : null
          ) : (
            <span className="shrink-0 rounded-full bg-gold px-3 py-1 text-xs font-bold text-background">
              {t(
                m.state === "suspended"
                  ? "profile.membership.see"
                  : m.state === "none"
                    ? "profile.membership.start"
                    : "profile.membership.renew",
              )}
            </span>
          )}
          <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
        </Link>
      </h2>
    </Card>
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
  const wellbeing = useWellbeing();
  const sections = useSections(user, data).filter(
    (s): s is Section & { key: RowKey } => s.key !== "account" && s.key !== "membership",
  );
  const places = useMyPlaces().mine;
  const lineOf = (key: RowKey) =>
    data ? blockSummary(key, data, wellbeing, places?.all.map((p) => p.name) ?? []) : null;
  const asks = (key: RowKey) =>
    data !== undefined &&
    ((key === "notifications" && data.notifications.email_status !== "ok") ||
      (key === "privacy" && data.privacy.consents_due.length > 0));
  return (
    <div className="mx-auto max-w-3xl space-y-3" data-testid="account-centre">
      <PageTitle guide="profile" title={t("profile.title")} />
      <IdentityCard user={user} />
      {user.membership ? <MembershipRow membership={user.membership} /> : null}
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
      <BlockList>
        {sections.map((s) => (
          <BlockRow
            key={s.key}
            id={s.key}
            icon={s.icon}
            title={s.title}
            summary={lineOf(s.key)}
            alert={asks(s.key)}
            waiting={summary.isPending}
          />
        ))}
        <BlockRow
          id={HELP}
          icon={<LifeBuoy />}
          title={t("profile.centre.help.title")}
          summary={lineOf(HELP)}
          waiting={summary.isPending}
        />
      </BlockList>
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
  const sections = useSections(user, summary.data);
  const open = sections.find((s) => s.key === key) ?? null;
  const known = open !== null;
  useOldAddress(key);
  useEffect(() => {
    if (!user) return;
    if (section === HELP) void navigate({ to: "/help", replace: true });
    else if (!known || !key) void navigate({ to: "/profile", replace: true });
    // an old address in the path (/profile/security, /profile/language): the section that holds it, at its place
    else if (key !== section)
      void navigate({
        to: "/profile/$section",
        params: { section: key },
        hash: section,
        replace: true,
      });
  }, [user, known, key, section, navigate]);
  // a place inside the section named by the address (#sessions): into view once the section is drawn
  useEffect(() => {
    if (!user || !known || typeof window === "undefined") return;
    const id = window.location.hash.replace(/^#/, "");
    if (!id || id === key) return;
    window.requestAnimationFrame(() =>
      document.getElementById(id)?.scrollIntoView({ block: "start" }),
    );
  }, [user, known, key, section]);
  if (!user || !open) return null;
  return (
    <SectionScreen id={open.key} title={open.title} lead={open.lead} sections={sections}>
      {open.body()}
    </SectionScreen>
  );
}
