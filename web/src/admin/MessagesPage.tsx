/**
 * «Correos» (plan UX, A5; before, «Mensajes»): whether sending is on, the day's cap, the last seven days by what became of them and the
 * latest e-mails - whom to, which one, its fate and, when it did not leave, why in words. An e-mail opens as it would leave now. How each
 * template looks waits folded under them (UX-518): it was the first thing on the page, above what had happened.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, Loader2, Mail, RefreshCw } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { v1 } from "@/lib/api/v1/client";
import type { MessageStatus, OutboxMessage, OutboxSummary } from "@/lib/api/v1/types_messaging";
import { t } from "@/lib/i18n";
import { fmtInt } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Card, ErrorState } from "@/product/shared/States";
import { EmailFrame, EmailPreview } from "./EmailPreview";
import { t as te } from "./emailText";
import { Fold } from "./Fold";
import { failureText, STATUSES, templateName } from "./messages";

const TONE: Readonly<Record<MessageStatus, string>> = {
  queued: "border-border-strong text-muted-foreground",
  sent: "border-positive/40 bg-positive-soft text-positive",
  failed: "border-negative/40 bg-negative-soft text-negative",
  bounced: "border-negative/40 bg-negative-soft text-negative",
  complained: "border-warning/40 bg-warning-soft text-warning",
  suppressed: "border-border-strong text-muted-foreground",
};

function StatusBadge({ status }: { status: MessageStatus }) {
  return (
    <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", TONE[status])}>
      {t(`admin.messages.status.${status}`)}
    </span>
  );
}

function Preview({ id }: { id: number }) {
  const q = useQuery({
    queryKey: ["admin", "messages", "preview", id],
    queryFn: () => v1.messagePreview(id),
  });
  if (q.isPending) return <Loader2 aria-hidden className="h-4 w-4 animate-spin" />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />;
  return (
    <div className="space-y-2 rounded-md bg-elevated/60 p-3" data-testid={`message-preview-${id}`}>
      <p className="text-sm font-semibold">{q.data.subject}</p>
      <EmailFrame html={q.data.html} title={te("emailpreview.queueFrame")} />
      <pre className="whitespace-pre-wrap break-words font-sans text-xs">{q.data.text}</pre>
      {q.data.link ? (
        <p className="text-xs">
          {t("admin.messages.link")}:{" "}
          <a
            href={q.data.link}
            className="break-all font-medium text-primary underline-offset-4 hover:underline"
            data-testid="message-preview-link"
          >
            {q.data.link}
          </a>
        </p>
      ) : null}
    </div>
  );
}

/** Which e-mail, whom to and what became of it; pressed, the row opens on the e-mail itself. */
function MessageRow({ message }: { message: OutboxMessage }) {
  const [open, setOpen] = useState(false);
  const when = message.sent_at
    ? formatDateTime(message.sent_at)
    : message.next_attempt_at
      ? t("admin.messages.nextAt", { date: formatDateTime(message.next_attempt_at) })
      : formatDateTime(message.created_at);
  return (
    <li data-testid={`message-${message.id}`}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        data-testid="message-preview-toggle"
        className="flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <span className="flex min-w-0 flex-1 flex-wrap items-start justify-between gap-x-3 gap-y-1">
          <span className="min-w-0 grow basis-52">
            <span className="block text-sm font-medium" data-testid="message-template">
              {templateName(message.template)}
            </span>
            <span className="block break-all text-caption text-muted-foreground">
              {message.user_email}
            </span>
            {message.last_error ? (
              <span className="block text-caption text-negative" title={message.last_error}>
                {failureText(message.last_error)}
              </span>
            ) : null}
          </span>
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="numeric text-caption text-muted-foreground">
              {when}
              {/* one attempt is what an e-mail takes: only a second one is worth a word */}
              {message.attempts > 1
                ? ` · ${t("admin.messages.attempts", { count: message.attempts })}`
                : ""}
            </span>
            <StatusBadge status={message.status} />
          </span>
        </span>
        <ChevronDown
          aria-hidden
          className={cn(
            "mt-1 h-4 w-4 shrink-0 text-subtle-foreground transition-transform motion-reduce:transition-none",
            open && "rotate-180",
          )}
        />
      </button>
      {open ? (
        <div className="px-4 pb-4">
          <Preview id={message.id} />
        </div>
      ) : null}
    </li>
  );
}

export function QueueState({ summary }: { summary: OutboxSummary }) {
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs" data-testid="messages-state">
      <span
        className={cn(
          "rounded-full border px-2 py-0.5 font-semibold",
          summary.sending
            ? "border-positive/40 bg-positive-soft text-positive"
            : "border-warning/40 bg-warning-soft text-warning",
        )}
      >
        {summary.sending ? t("admin.messages.sendingOn") : t("admin.messages.sendingOff")}
      </span>
      {!summary.provider ? (
        <span className="text-muted-foreground">{t("admin.messages.providerMissing")}</span>
      ) : null}
      <span className="text-muted-foreground">
        {t("admin.messages.today", { sent: summary.sent_today, cap: summary.daily_cap })}
      </span>
    </div>
  );
}

export function MessagesPage() {
  const [status, setStatus] = useState<MessageStatus | undefined>(undefined);
  const q = useQuery({
    queryKey: ["admin", "messages", status ?? "all"],
    queryFn: () => v1.messageQueue(status),
  });
  // what the week held, and the one being looked at: a button for nothing is a button too many
  const held = STATUSES.filter((s) => s === status || (q.data?.counts[s] ?? 0) > 0);
  return (
    <div className="space-y-5">
      <PageHeader
        title={t("admin.pages.messages.title")}
        description={t("admin.pages.messages.description")}
        actions={
          <button
            type="button"
            onClick={() => void q.refetch()}
            aria-label={t("common.retry")}
            className="tap relative rounded-md border border-border-strong p-2 hover:bg-elevated"
          >
            <RefreshCw aria-hidden className={cn("h-4 w-4", q.isFetching && "animate-spin")} />
          </button>
        }
      />
      <div className="space-y-3">
        {q.isPending ? (
          <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
        ) : q.isError ? (
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        ) : (
          <>
            <QueueState summary={q.data} />
            {held.length > 0 ? (
              <div
                className="flex flex-wrap items-center gap-2"
                role="group"
                aria-label={t("admin.messages.filter")}
              >
                {[undefined, ...held].map((s) => (
                  <button
                    key={s ?? "all"}
                    type="button"
                    aria-pressed={status === s}
                    onClick={() => setStatus(s)}
                    data-testid={`messages-filter-${s ?? "all"}`}
                    className={cn(
                      "tap-y relative min-w-11 rounded-full border px-3 py-1.5 text-xs font-medium pointer-coarse:py-2.5",
                      status === s
                        ? "border-primary bg-primary/10 text-foreground"
                        : "border-border-strong text-muted-foreground hover:bg-elevated",
                    )}
                  >
                    {s
                      ? `${t(`admin.messages.status.${s}`)} · ${fmtInt(q.data.counts[s] ?? 0)}`
                      : t("admin.messages.all")}
                  </button>
                ))}
                <span className="text-caption text-muted-foreground">
                  {t("admin.messages.countsHelp")}
                </span>
              </div>
            ) : null}
            {q.data.messages.length === 0 ? (
              <p className="flex items-center gap-2 text-sm text-muted-foreground">
                <Mail aria-hidden className="h-4 w-4" />
                {t("admin.messages.empty")}
              </p>
            ) : (
              <Card className="overflow-hidden">
                <ul className="divide-y divide-border/60" data-testid="messages-list">
                  {q.data.messages.map((m) => (
                    <MessageRow key={m.id} message={m} />
                  ))}
                </ul>
              </Card>
            )}
          </>
        )}
      </div>
      <Fold
        title={te("emailpreview.title")}
        note={te("emailpreview.intro")}
        testId="email-preview-fold"
        lazy
      >
        <EmailPreview />
      </Fold>
    </div>
  );
}
