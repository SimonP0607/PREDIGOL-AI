/**
 * «Actividad» (UX-518; before, «Auditoría»): who signed in and what changed, a day at a time. A row says what happened, who did it, to whom
 * and from which device; pressed, it opens on the rest: the address, the whole device and every detail. The six columns it was, with the
 * device as the browser writes it, took ten screens. The API never stores a password or a token here.
 */
import { useState } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Segmented } from "@/components/ui/segmented";
import { live } from "@/lib/api/v1/queries";
import type { AuditEvent } from "@/lib/api/v1/types_auth";
import { t } from "@/lib/i18n";
import {
  dayBounds,
  dayKey,
  formatDateLong,
  formatDateTime,
  formatTime,
  relativeDay,
  todayKey,
} from "@/lib/time";
import { cn } from "@/lib/utils";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { actionLabel, detailRows, detailText, deviceOf } from "./auditDetail";

/** The kinds the console always lists; the trail adds every other kind it holds (plan UX, B10). */
const KNOWN_ACTIONS = [
  "login.succeeded",
  "login.password_ok",
  "login.failed",
  "login.refused",
  "login.locked",
  "logout",
  "mfa.verified",
  "mfa.failed",
  "mfa.enrolled",
  "mfa.recovery_code_used",
  "mfa.reset",
  "mfa.disabled",
  "user.created",
  "user.role_changed",
  "user.status_changed",
  "user.unlocked",
  "user.mfa_requirement_changed",
  "user.email_change_asked",
  "user.email_kept",
  "user.email_changed",
  "user.telegram_linked",
  "user.telegram_unlinked",
  "password.changed",
  "password.change_refused",
  "password.reset",
  "session.revoked",
  "preferences.updated",
  "admin.write",
];

const TONE: Record<string, string> = {
  "login.failed": "text-negative",
  "login.refused": "text-negative",
  "login.locked": "text-negative",
  "mfa.failed": "text-negative",
  "password.change_refused": "text-negative",
  "user.role_changed": "text-gold",
  "user.status_changed": "text-warning",
  "user.email_change_asked": "text-warning",
  "user.email_changed": "text-warning",
  "user.email_kept": "text-negative",
  "mfa.reset": "text-warning",
  "password.reset": "text-warning",
};

const FAMILIES = ["all", "access", "accounts", "membership", "console"] as const;
type FamilyChoice = (typeof FAMILIES)[number];

/** The day in figures (decision 12): which actions each one adds up. Counted from the trail's own rows of today. */
export const TODAY_FIGURES: ReadonlyArray<{
  key: string;
  actions: readonly string[];
  tone?: string;
}> = [
  { key: "logins", actions: ["login.succeeded"] },
  { key: "failed", actions: ["login.failed", "login.refused"], tone: "text-negative" },
  { key: "locked", actions: ["login.locked"], tone: "text-negative" },
  { key: "console", actions: ["admin.write"] },
  { key: "payments", actions: ["membership.payment_recorded"] },
];

export function sumOf(counts: ReadonlyMap<string, number>, actions: readonly string[]): number {
  return actions.reduce((n, a) => n + (counts.get(a) ?? 0), 0);
}

/** The events a day at a time, in the reader's own zone and in the order they came (the newest first). */
export function byDay(events: readonly AuditEvent[]): Array<{ day: string; events: AuditEvent[] }> {
  const days: Array<{ day: string; events: AuditEvent[] }> = [];
  for (const e of events) {
    const day = dayKey(e.at);
    const last = days.at(-1);
    if (last?.day === day) last.events.push(e);
    else days.push({ day, events: [e] });
  }
  return days;
}

function dayTitle(at: string): string {
  const near = relativeDay(at);
  return near === "today" || near === "yesterday" ? t(`common.day.${near}`) : formatDateLong(at);
}

/** «Hoy · 14 inicios de sesión · 5 intentos fallidos»: only what there was; nothing at all is said too. */
function Today({ onLocked }: { onLocked: () => void }) {
  // the reader's own midnight: what the page calls «hoy»
  const since = new Date(dayBounds(todayKey()).from).toISOString();
  const day = useQuery({ ...live.authAuditSince(since) });
  if (!day.data) return null;
  const counts = new Map(day.data.data.map((a) => [a.action, a.count]));
  const figures = TODAY_FIGURES.map((f) => ({ ...f, n: sumOf(counts, f.actions) })).filter(
    (f) => f.n > 0,
  );
  return (
    <p className="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-sm" data-testid="audit-today">
      <span className="font-semibold">{t("common.day.today")}</span>
      {figures.length === 0 ? (
        <span className="text-muted-foreground">{t("admin.audit.today.none")}</span>
      ) : (
        figures.map((f) => (
          <span
            key={f.key}
            className={f.tone ?? "text-muted-foreground"}
            data-testid={`audit-today-${f.key}`}
          >
            {t(`admin.audit.today.${f.key}`, { count: f.n })}
          </span>
        ))
      )}
      {figures.some((f) => f.key === "locked") ? (
        <button
          type="button"
          data-testid="audit-watch-locked"
          onClick={onLocked}
          className="tap-y relative font-semibold text-primary hover:underline"
        >
          {t("admin.audit.watch.see")}
        </button>
      ) : null}
    </p>
  );
}

function Row({ event: e }: { event: AuditEvent }) {
  const who = e.actor_email ?? e.email;
  const whom = e.target_email && e.target_email !== who ? e.target_email : null;
  const device = deviceOf(e.detail);
  const short = detailText(e.detail);
  return (
    <li>
      <details className="group/row">
        <summary className="grid cursor-pointer list-none grid-cols-[4rem_minmax(0,1fr)_1rem] items-baseline gap-x-3 px-4 py-2.5 transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring md:grid-cols-[4.5rem_minmax(0,1.3fr)_minmax(0,1.5fr)_minmax(0,0.8fr)_1rem] [&::-webkit-details-marker]:hidden">
          <span className="numeric text-caption text-muted-foreground">{formatTime(e.at)}</span>
          <span className="min-w-0">
            <span className={cn("block break-words text-sm font-medium", TONE[e.action])}>
              {actionLabel(e.action)}
            </span>
            {short ? (
              <span className="block break-words text-caption text-muted-foreground">{short}</span>
            ) : null}
          </span>
          <span className="col-start-2 min-w-0 break-words text-caption text-foreground-soft md:col-start-3">
            {who ?? t("admin.audit.system")}
            {whom ? <span className="text-muted-foreground"> → {whom}</span> : null}
          </span>
          {device ? (
            <span className="col-start-2 min-w-0 text-caption text-muted-foreground md:col-start-4">
              {device}
            </span>
          ) : null}
          <ChevronDown
            aria-hidden
            className="col-start-3 row-start-1 h-4 w-4 self-center text-subtle-foreground transition-transform group-open/row:rotate-180 motion-reduce:transition-none md:col-start-5"
          />
        </summary>
        <dl className="mx-4 mb-3 grid gap-x-6 gap-y-1.5 rounded-field bg-elevated px-3 py-2.5 text-caption sm:grid-cols-2">
          {[
            [t("admin.audit.when"), formatDateTime(e.at)] as const,
            ...(e.ip ? [[t("admin.audit.ip"), e.ip] as const] : []),
            ...detailRows(e.detail),
          ].map(([label, value]) => (
            <div key={label} className="flex min-w-0 gap-2">
              <dt className="shrink-0 text-muted-foreground">{label}</dt>
              <dd className="min-w-0 [overflow-wrap:anywhere]">{value}</dd>
            </div>
          ))}
        </dl>
      </details>
    </li>
  );
}

export function AuditPage() {
  const [action, setAction] = useState<string>("");
  const [family, setFamily] = useState<FamilyChoice>("all");
  const q = useInfiniteQuery({
    ...live.authAuditPages(action || undefined, family === "all" ? undefined : family),
  });
  const held = useQuery({ ...live.authAuditActions });
  const actions = [...new Set([...KNOWN_ACTIONS, ...(held.data?.data ?? []).map((a) => a.action)])]
    .map((a) => ({ value: a, label: actionLabel(a) }))
    .sort((a, b) => a.label.localeCompare(b.label));
  const events = q.data?.pages.flatMap((p) => p.data) ?? [];
  const total = q.data?.pages[0]?.meta.total ?? events.length;
  return (
    <div className="space-y-4">
      <PageHeader
        title={t("admin.pages.audit.title")}
        description={t("admin.pages.audit.description")}
      />
      <Today
        onLocked={() => {
          setFamily("all");
          setAction("login.locked");
        }}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Segmented
          value={family}
          onChange={setFamily}
          label={t("admin.audit.families.label")}
          testId="audit-family"
          className="max-w-full"
          options={FAMILIES.map((f) => ({ value: f, label: t(`admin.audit.families.${f}`) }))}
        />
        {/* Wraps on a phone: the longest action's name made the select push the page 21 px sideways at 320 px. */}
        <select
          value={action}
          onChange={(e) => setAction(e.target.value)}
          aria-label={t("admin.audit.filter")}
          className="h-10 min-w-0 max-w-full rounded-field border border-input bg-background px-3 text-sm pointer-coarse:h-11"
        >
          <option value="">{t("admin.audit.allActions")}</option>
          {actions.map((a) => (
            <option key={a.value} value={a.value}>
              {a.label}
            </option>
          ))}
        </select>
      </div>
      {q.isPending ? (
        <SkeletonCards />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      ) : events.length === 0 ? (
        <EmptyState title={t("admin.audit.empty")} />
      ) : (
        <div className="space-y-4" data-testid="audit-table">
          {byDay(events).map(({ day, events: rows }) => (
            <section key={day} aria-labelledby={`audit-${day}`}>
              <h2 id={`audit-${day}`} className="mb-2 text-title first-letter:uppercase">
                {dayTitle(rows[0]!.at)}
              </h2>
              <Card className="overflow-hidden">
                <ul className="divide-y divide-border/60">
                  {rows.map((e) => (
                    <Row key={e.id} event={e} />
                  ))}
                </ul>
              </Card>
            </section>
          ))}
        </div>
      )}
      {events.length > 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-2 text-caption text-muted-foreground">
          <span data-testid="audit-shown">
            {t("admin.audit.shown", { shown: events.length, total })}
          </span>
          {q.hasNextPage ? (
            <button
              type="button"
              data-testid="audit-more"
              disabled={q.isFetchingNextPage}
              onClick={() => void q.fetchNextPage()}
              className="tap-y relative rounded-md border border-border-strong px-3 py-1.5 text-xs font-medium disabled:opacity-50"
            >
              {t("admin.audit.loadMore")}
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
