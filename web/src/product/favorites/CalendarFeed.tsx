/**
 * «Tus partidos en tu calendario» (plan PM, PM-14-06, OP-43; FE-012), in Perfil > Tu fútbol: a secret link with the matches of the teams
 * the reader follows, for the calendar of their phone or computer. The link comes once, in the answer that makes it: it lives in this
 * component's memory while it is on screen - never in the query cache, the address or the browser's storage - and nothing can show it
 * again. Making another or taking it away breaks the one a calendar already has, so both ask first. No price, pick or forecast travels
 * in it, so it is offered in «Solo fútbol» too. Nothing is drawn while FBI_CALENDAR_FEED is off.
 *
 * On an Android the calendar is Google's, which only takes a link from a computer's browser: it says so before the link is made, and the
 * link is there to copy, without a button that opens nothing.
 */
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus, Check, Copy } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { CalendarFeedStatus } from "@/lib/api/v1/types_calendar_feed";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { installPlatform } from "@/lib/pwa";
import { formatDateTime, formatDateYear } from "@/lib/time";
import { ConfirmAction } from "@/product/shared/Confirm";
import { ErrorState, SkeletonCards } from "@/product/shared/States";
import { t } from "./calendarFeedText";
import { linksOf } from "./calendarLinks";

export function CalendarFeed() {
  const { calendarFeed } = usePmReaderSwitches();
  const feed = useQuery({ ...live.calendarFeed, enabled: calendarFeed });
  if (!calendarFeed) return null;
  return (
    <section
      aria-labelledby="calendar-feed-title"
      className="space-y-3 border-t border-border/70 pt-4"
      data-testid="calendar-feed"
    >
      <div className="space-y-1">
        <h3 id="calendar-feed-title" className="text-sm font-semibold">
          {t("calendarfeed.title")}
        </h3>
        <p className="text-xs text-muted-foreground">{t("calendarfeed.help")}</p>
      </div>
      {feed.data ? (
        <CalendarFeedCard status={feed.data} />
      ) : feed.isError ? (
        <ErrorState error={feed.error} onRetry={() => void feed.refetch()} />
      ) : (
        <SkeletonCards count={1} />
      )}
    </section>
  );
}

/** The card once its state is known. `madePath`: a link just made, for a test that draws it. */
export function CalendarFeedCard({
  status,
  madePath = null,
}: {
  status: CalendarFeedStatus;
  madePath?: string | null;
}) {
  const client = useQueryClient();
  const [path, setPath] = useState<string | null>(madePath);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  // the button that took the link away goes with it: the keyboard goes on from the one that makes another
  const [revoked, setRevoked] = useState(false);

  async function change(what: "make" | "revoke") {
    if (busy) return;
    setBusy(true);
    setFailed(false);
    try {
      if (what === "make") {
        const made = await v1.makeCalendarFeed();
        client.setQueryData(live.calendarFeed.queryKey, made.status);
        setPath(made.path);
      } else {
        client.setQueryData(live.calendarFeed.queryKey, await v1.revokeCalendarFeed());
        setPath(null);
        setRevoked(true);
      }
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3" aria-busy={busy}>
      {path && status.active ? <NewLink path={path} /> : null}
      {status.active ? (
        <>
          {path ? null : (
            <p className="text-sm" data-testid="calendar-feed-active">
              {t("calendarfeed.active", { date: formatDateYear(status.created_at) })}{" "}
              <span className="text-muted-foreground">
                {status.last_read_at
                  ? t("calendarfeed.read", { date: formatDateTime(status.last_read_at) })
                  : t("calendarfeed.neverRead")}
              </span>
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            {(["renew", "revoke"] as const).map((what) => (
              <ConfirmAction
                key={what}
                trigger={
                  <button
                    type="button"
                    disabled={busy}
                    data-testid={`calendar-feed-${what}`}
                    className="inline-flex min-h-11 items-center rounded-md border border-border-strong px-3 py-2 text-sm font-medium hover:bg-elevated disabled:opacity-60"
                  >
                    {t(`calendarfeed.${what}`)}
                  </button>
                }
                title={t(`calendarfeed.${what}Title`)}
                body={t(`calendarfeed.${what}Ask`)}
                confirm={t(`calendarfeed.${what}Yes`)}
                onConfirm={() => void change(what === "renew" ? "make" : "revoke")}
                testId={`calendar-${what}`}
              />
            ))}
          </div>
        </>
      ) : status.teams === 0 ? (
        <p className="text-sm text-muted-foreground" data-testid="calendar-feed-no-teams">
          {t("calendarfeed.noTeams")}
        </p>
      ) : (
        <>
          <Button
            type="button"
            loading={busy}
            autoFocus={revoked}
            onClick={() => void change("make")}
            data-testid="calendar-feed-make"
          >
            <CalendarPlus aria-hidden />
            {t("calendarfeed.make")}
          </Button>
          {installPlatform() === "android" ? (
            <p className="text-xs text-muted-foreground" data-testid="calendar-feed-android">
              {t("calendarfeed.android")}
            </p>
          ) : null}
        </>
      )}
      {failed ? (
        <p role="alert" className="text-sm text-negative" data-testid="calendar-feed-error">
          {t("calendarfeed.failed")}
        </p>
      ) : null}
    </div>
  );
}

/** The link that has just been made: to open with the calendar, or to copy. It is shown this once. */
function NewLink({ path }: { path: string }) {
  const [copied, setCopied] = useState(false);
  const at =
    typeof window === "undefined"
      ? { origin: "", host: "" }
      : { origin: window.location.origin, host: window.location.host };
  const links = linksOf(path, at);
  const android = installPlatform() === "android";
  // the button that made it is gone: the keyboard and the screen reader go on from here
  const title = useRef<HTMLParagraphElement>(null);
  useEffect(() => title.current?.focus(), []);
  return (
    <div
      className="space-y-3 rounded-lg border border-primary/40 bg-primary-soft/40 p-3"
      data-testid="calendar-feed-link"
    >
      <div role="status" className="space-y-1">
        <p ref={title} tabIndex={-1} className="text-sm font-semibold focus:outline-none">
          {t("calendarfeed.ready")}
        </p>
        <p className="text-xs text-muted-foreground">{t("calendarfeed.readyHelp")}</p>
      </div>
      <input
        readOnly
        value={links.https}
        aria-label={t("calendarfeed.link")}
        onFocus={(e) => e.currentTarget.select()}
        data-testid="calendar-feed-url"
        className="h-11 w-full min-w-0 rounded-md border border-border bg-background px-3 font-mono text-xs"
      />
      <div className="flex flex-wrap gap-2">
        {android ? null : (
          <a
            href={links.webcal}
            referrerPolicy="no-referrer"
            data-testid="calendar-feed-open"
            className={buttonVariants({ variant: "primary" })}
          >
            <CalendarPlus aria-hidden />
            {t("calendarfeed.open")}
          </a>
        )}
        <button
          type="button"
          onClick={() => {
            // refused or missing: the address is above, to select by hand
            void navigator.clipboard?.writeText(links.https).then(
              () => setCopied(true),
              () => undefined,
            );
          }}
          data-testid="calendar-feed-copy"
          className={buttonVariants({ variant: android ? "primary" : "secondary" })}
        >
          {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
          {copied ? t("calendarfeed.copied") : t("calendarfeed.copy")}
        </button>
      </div>
      <p className="text-xs text-muted-foreground">{t("calendarfeed.google")}</p>
    </div>
  );
}
