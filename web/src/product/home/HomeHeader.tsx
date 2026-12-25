/**
 * Today, in the reader's zone, and — only when it matters — how late what is in play is (the one freshness line of the
 * page, plan UX AP-I02): a reader hears of a delay; the administrator always sees the hour.
 */
import type { ReactNode } from "react";
import { Clock } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { isDelayed } from "@/lib/freshness";
import { formatDateLong, formatRelative, formatTime } from "@/lib/time";
import { GuideButton } from "@/product/guides/GuideButton";
import { DataDelayed } from "@/product/shared/DataDelayed";
import { SkeletonBlock } from "@/product/shared/States";
import { ShadowToggle } from "@/product/shared/ShadowToggle";

/** A first name longer than this is not used in the greeting: the page says the day instead. */
export const GREETING_MAX = 18;

export function HomeHeader({
  freshness,
  inPlay = false,
  admin = false,
  loading,
  name,
  selector,
}: {
  /** Null until the page has data: nothing is claimed about what it could not load. */
  freshness: { live_at: string | null } | null;
  /** A match is being played: only then does the live reading's age mean anything (D16). */
  inPlay?: boolean;
  /** The administrator always sees the hour of the reading; a reader, only a delay. */
  admin?: boolean;
  loading: boolean;
  /** How the reader is greeted (their name's first word); without it, the page's title is the day. */
  name?: string | null | undefined;
  /** «Para ti / Todo», beside the greeting at a desk and under it on a phone (sheets I02 and I06). */
  selector?: ReactNode;
}) {
  // the name's first word; a long one without spaces is an address or a handle, not how anybody is greeted
  const word = name?.trim().split(/\s+/)[0] ?? "";
  const first = word.length <= GREETING_MAX ? word : "";
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-4 gap-y-3">
      <div className="min-w-0">
        <h1 className="font-display">
          {/* the day above the greeting, in the reader's zone (sheet I01) */}
          <span className="block text-label text-primary">
            <span className="sr-only">{t("common.day.today")} </span>
            <span className="first-letter:uppercase" data-testid="home-date">
              {formatDateLong(Date.now())}
            </span>
          </span>{" "}
          {/* láminas I01/I07: a quiet line under the date on a phone and a tablet; I06: the page's big title at a desk */}
          <span
            className="mt-1 block text-[1.125rem] font-medium leading-tight tracking-tight [overflow-wrap:anywhere] lg:text-[2.75rem] lg:tracking-[-0.02em]"
            data-testid="home-hello"
          >
            {first ? t("home.hello", { name: first }) : t("common.day.today")}
          </span>
        </h1>
        <HomeFreshness freshness={freshness} inPlay={inPlay} admin={admin} loading={loading} />
      </div>
      {/* The «?» of Inicio (UX-070): its own guide again, at the end of the header as on every screen with a guide. */}
      <div
        className={cn(
          "flex flex-wrap items-center gap-2",
          // with the selector the group takes its own line on a phone, the selector across it
          selector ? "max-sm:w-full max-sm:justify-end" : "",
        )}
      >
        {selector}
        <ShadowToggle />
        <GuideButton guide="home" />
      </div>
    </header>
  );
}

/** The line under the greeting: nothing, a delay (reader) or the hour of the reading (administrator). */
export function HomeFreshness({
  freshness,
  inPlay,
  admin,
  loading,
}: {
  freshness: { live_at: string | null } | null;
  inPlay: boolean;
  admin: boolean;
  loading: boolean;
}) {
  // a reader almost never gets this line (only a delay), so none is announced: its outline came and went, and the page with it (UX-488)
  if (loading) return admin ? <SkeletonBlock className="mt-2 h-3.5 w-44" /> : null;
  if (freshness && admin) {
    return (
      <p
        className="mt-1.5 flex items-center gap-1.5 text-xs text-muted-foreground"
        data-testid="home-freshness"
      >
        <Clock aria-hidden className="h-3.5 w-3.5 shrink-0 text-subtle-foreground" />
        {freshness.live_at
          ? t("home.liveUpdatedAt", {
              time: formatTime(freshness.live_at),
              when: formatRelative(freshness.live_at),
            })
          : t("home.liveNone")}
      </p>
    );
  }
  if (freshness && inPlay && isDelayed("live", freshness.live_at)) {
    return <DataDelayed className="mt-1.5" testId="home-freshness" />;
  }
  return null;
}
