/**
 * «Avisos y correos» (UX-515; plan UX, A5 and B7; F12; UX-594): first this device, how much PrediGol tells and what, with the bot to ask when
 * they do not arrive (UX-605), and the e-mails the reader can choose, with the ones that always arrive in one sentence - and, when their address bounced or they marked a message as
 * spam, why nothing arrives -; at the end, everything it warned about in the last 30 days.
 */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Bell, ChevronRight } from "lucide-react";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import type {
  EmailCategory,
  MessageCategory,
  NotificationPreferences,
} from "@/lib/api/v1/types_messaging";
import { t } from "@/lib/i18n";
import { track } from "@/lib/track";
import { formatDateLong } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Card, ErrorState, errorMessage, SkeletonCards } from "@/product/shared/States";
import { AskTheBot } from "@/product/telegram/AskTheBot";
import { FOCUS, Group } from "./Block";
import { DigestSection } from "./DigestSection";
import { PushSection } from "./PushSection";
import { SwitchRow } from "./SwitchRow";

export const PREFERENCES_KEY = ["me", "notification-preferences"] as const;

/** The e-mails: the ones the reader chooses, one by one, and the ones that always arrive, in a sentence. */
export function NotificationsView({
  prefs,
  busy,
  failure,
  onToggle,
}: {
  prefs: NotificationPreferences;
  busy: MessageCategory | null;
  failure: string | null;
  onToggle: (item: EmailCategory) => void;
}) {
  return (
    <Group
      title={t("profile.notifications.email")}
      testId="notifications"
      className="space-y-0 py-1.5"
    >
      {prefs.email_status !== "ok" ? (
        <div
          role="status"
          className="my-2 flex gap-2 rounded-control border border-warning/40 bg-warning-soft p-3 text-xs"
          data-testid="notify-email-status"
        >
          <AlertTriangle aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
          <span>
            {t(`profile.notifications.status.${prefs.email_status}`)}
            {prefs.email_status_at ? (
              <span className="block text-muted-foreground">
                {t("profile.notifications.statusSince", {
                  date: formatDateLong(prefs.email_status_at),
                })}
              </span>
            ) : null}
          </span>
        </div>
      ) : null}
      <ul className="divide-y divide-border">
        {prefs.email
          .filter((item) => !item.locked)
          .map((item) => (
            <li key={item.category} data-testid={`notify-${item.category}`}>
              <SwitchRow
                on={item.on}
                busy={busy === item.category}
                onToggle={() => onToggle(item)}
                title={t(`profile.notifications.category.${item.category}`)}
                help={t(`profile.notifications.categoryHelp.${item.category}`)}
              />
            </li>
          ))}
        <DigestSection />
      </ul>
      {failure ? (
        <p role="alert" className="py-2 text-xs text-negative">
          {failure}
        </p>
      ) : null}
      <p
        className="border-t border-border py-3 text-xs text-muted-foreground"
        data-testid="notify-always"
      >
        {t("profile.notifications.alwaysSent")}
      </p>
    </Group>
  );
}

/** The way to «Avisos» (decision 1; sheet U04): only while the inbox is open (FBI_INBOX). */
function InboxRow() {
  const open = useAuth().user?.inbox === true;
  if (!open) return null;
  return (
    <Card as="div" className="overflow-hidden p-0">
      <Link
        to="/inbox"
        data-testid="notifications-inbox"
        className={cn("flex min-h-14 items-center gap-3 px-4 py-2.5 hover:bg-elevated/40", FOCUS)}
      >
        <Bell aria-hidden className="h-5 w-5 shrink-0 text-primary" />
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold">{t("push.inbox.row")}</span>
          <span className="block text-xs text-muted-foreground">{t("push.inbox.rowHelp")}</span>
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
      </Link>
    </Card>
  );
}

export function NotificationsPanel() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: PREFERENCES_KEY, queryFn: v1.myNotificationPreferences });
  const [busy, setBusy] = useState<MessageCategory | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  async function toggle(item: EmailCategory) {
    setBusy(item.category);
    setFailure(null);
    try {
      const next = await v1.updateNotificationPreferences({ email: { [item.category]: !item.on } });
      qc.setQueryData(PREFERENCES_KEY, next);
      track(item.on ? "notification_disabled" : "notification_enabled", {
        channel: "email",
        category: item.category,
      });
    } catch (err) {
      setFailure(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <PushSection beside={<AskTheBot topic="avisos" />} />
      {q.isPending ? (
        <SkeletonCards count={2} />
      ) : q.isError ? (
        <Card as="div">
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        </Card>
      ) : (
        <NotificationsView
          prefs={q.data}
          busy={busy}
          failure={failure}
          onToggle={(item) => void toggle(item)}
        />
      )}
      <InboxRow />
    </>
  );
}
