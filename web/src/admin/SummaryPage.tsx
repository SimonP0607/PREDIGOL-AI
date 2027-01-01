/**
 * «Resumen», the console's first page (UX-518; before, sheet AD1 over the technical overview): is PrediGol working, does anything wait for
 * the owner, how the day goes and what happened last - one screen. A line for each thing that asks for a decision, and only then: a zero is
 * not a task. The work of the engine, the database, the requests and the runs, which this page listed one by one (seventy-eight jobs with
 * their next run), are in «Estado del sistema». It reads what the pages below read, with their keys, and changes nothing.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import {
  AlertTriangle,
  Banknote,
  Check,
  ChevronRight,
  Circle,
  CircleCheck,
  Coins,
  DoorClosed,
  Hourglass,
  LifeBuoy,
  UserRound,
  UserRoundX,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { PageHeader } from "@/components/layout/PageHeader";
import { ApiErrorNotice } from "@/components/system/LiveState";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { ComponentHealth, Overview } from "@/lib/api/v1/types";
import type { AuditEvent } from "@/lib/api/v1/types_auth";
import type { Arrivals } from "@/lib/api/v1/types_customers";
import { useAuth } from "@/lib/auth/AuthProvider";
import { intlTag, t } from "@/lib/i18n";
import { fmtInt } from "@/lib/i18n/format";
import { formatDateLong, formatDateTime, formatRelative } from "@/lib/time";
import { cn } from "@/lib/utils";
import { healthReason } from "@/live/labels";
import { actionLabel } from "./auditDetail";

const PARTS = ["app", "database", "worker", "football_provider"] as const;

/** The first part of the system that is not well - one that is down before one that is only late -, with its name. */
export function firstProblem(
  system: Overview["system"],
): { part: (typeof PARTS)[number]; health: ComponentHealth } | null {
  const down = PARTS.find((p) => system[p].status === "down");
  const part = down ?? PARTS.find((p) => system[p].status !== "ok");
  return part ? { part, health: system[part] } : null;
}

/** «Todo funciona» with how old the newest datum is, or what is wrong and where to see it. */
export function SystemLine({ overview: o }: { overview: Overview }) {
  const problem = firstProblem(o.system);
  const last = o.freshness.last_payload_at;
  const down = problem?.health.status === "down";
  const Icon = problem ? AlertTriangle : CircleCheck;
  return (
    <Link
      to="/admin/system"
      data-testid="summary-system"
      data-status={problem ? problem.health.status : "ok"}
      className={cn(
        "surface-panel flex min-h-14 items-center gap-3 rounded-card px-4 py-3 transition-colors hover:bg-elevated",
        problem && (down ? "border-negative/50" : "border-warning/50"),
      )}
    >
      <Icon
        aria-hidden
        className={cn(
          "h-5 w-5 shrink-0",
          problem ? (down ? "text-negative" : "text-warning") : "text-positive",
        )}
      />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold">
          {problem
            ? t("admin.summary.system.problem", { part: t(`admin.summary.parts.${problem.part}`) })
            : t("admin.summary.system.ok")}
        </span>
        <span className="block break-words text-caption text-muted-foreground">
          {problem
            ? healthReason(problem.health)
            : last
              ? t("admin.summary.system.last", { when: formatRelative(last) })
              : t("admin.shell.noPayload")}
        </span>
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
    </Link>
  );
}

export interface Task {
  key: string;
  to: string;
  search?: Record<string, string>;
  icon: LucideIcon;
  text: string;
  note?: string | undefined;
  urgent?: boolean;
}

/** What waits for the owner: a line each, or that nothing does. */
export function WaitingView({ tasks }: { tasks: readonly Task[] }) {
  return (
    <section aria-labelledby="summary-waiting" data-testid="business-summary">
      <h2 id="summary-waiting" className="mb-2 text-title">
        {t("admin.summary.title")}
      </h2>
      <div className="surface-panel overflow-hidden rounded-card">
        {tasks.length === 0 ? (
          <p
            className="flex min-h-14 items-center gap-3 px-4 py-3 text-sm"
            data-testid="summary-nothing"
          >
            <Check aria-hidden className="h-5 w-5 shrink-0 text-positive" />
            {t("admin.summary.nothing")}
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {tasks.map((task) => (
              <li key={task.key}>
                <Link
                  to={task.to as never}
                  {...(task.search ? { search: task.search as never } : {})}
                  data-testid={`summary-${task.key}`}
                  className="flex min-h-14 items-center gap-3 px-4 py-3 transition-colors hover:bg-elevated"
                >
                  <span
                    className={cn(
                      "flex h-9 w-9 shrink-0 items-center justify-center rounded-field",
                      task.urgent ? "bg-gold-soft text-gold" : "bg-elevated text-muted-foreground",
                    )}
                  >
                    <task.icon aria-hidden className="h-[1.125rem] w-[1.125rem]" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold">{task.text}</span>
                    {task.note ? (
                      <span className="block break-words text-caption text-muted-foreground">
                        {task.note}
                      </span>
                    ) : null}
                  </span>
                  <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

const arrivals = { queryKey: ["v1", "admin", "customers", "arrivals"], queryFn: v1.arrivals };

/** The day's places for new accounts are taken: whoever comes now is told to come back later (UX-633). */
export function fullTask(a: Arrivals | undefined): Task[] {
  if (!a?.open || a.day.opened < a.fits) return [];
  return [
    {
      key: "full",
      to: "/admin/users",
      icon: DoorClosed,
      text: t("admin.summary.tasks.full"),
      note: [
        t("admin.summary.notes.full", { n: fmtInt(a.day.opened) }),
        a.turned_away > 0 ? t("admin.summary.notes.away", { count: a.turned_away }) : null,
      ]
        .filter(Boolean)
        .join(" · "),
      urgent: true,
    },
  ];
}

function useTasks(): { tasks: Task[]; ready: boolean } {
  const door = useQuery(arrivals);
  const payments = useQuery({
    queryKey: ["admin", "payment-requests", "submitted"],
    queryFn: () => v1.adminPaymentRequests("submitted"),
  });
  const support = useQuery({
    queryKey: ["admin", "support", "summary"],
    queryFn: () => v1.supportInbox({ status: "open" }),
  });
  const odds = useQuery(live.oddsStatus);
  const customers = useQuery({
    queryKey: ["v1", "admin", "customers", "summary"],
    queryFn: () => v1.customers({ limit: 1 }),
  });
  const pay = payments.data?.waiting ?? 0;
  const inbox = support.data?.counts;
  const late = (odds.data?.data?.by_book ?? []).filter((b) => b.stale > 0);
  const views = new Map((customers.data?.views ?? []).map((v) => [v.view, v.count]));
  const people = (view: "expiring" | "at_risk" | "errors", icon: LucideIcon): Task[] => {
    const count = views.get(view) ?? 0;
    if (count === 0) return [];
    return [
      {
        key: view,
        to: "/admin/users",
        search: { view },
        icon,
        text: t(`admin.summary.tasks.${view}`, { count }),
        note: t(`admin.summary.notes.${view}`),
      },
    ];
  };
  const tasks: Task[] = [
    ...fullTask(door.data?.data ?? undefined),
    ...(pay > 0
      ? [
          {
            key: "payments",
            to: "/admin/payments",
            icon: Banknote,
            text: t("admin.summary.tasks.payments", { count: pay }),
            note: t("admin.summary.notes.payments"),
            urgent: true,
          },
        ]
      : []),
    ...(inbox && inbox.waiting > 0
      ? [
          {
            key: "messages",
            to: "/admin/support",
            icon: LifeBuoy,
            text: t("admin.summary.tasks.messages", { count: inbox.waiting }),
            note:
              [
                inbox.late > 0 ? t("admin.summary.notes.late", { count: inbox.late }) : null,
                inbox.urgent > 0 ? t("admin.summary.notes.urgent", { count: inbox.urgent }) : null,
              ]
                .filter(Boolean)
                .join(" · ") || undefined,
            urgent: inbox.late + inbox.urgent > 0,
          },
        ]
      : []),
    ...people("expiring", Hourglass),
    ...people("at_risk", UserRound),
    ...people("errors", UserRoundX),
    ...(late.length > 0
      ? [
          {
            key: "books",
            to: "/odds/status",
            icon: Coins,
            text: t("admin.summary.tasks.books", { count: late.length }),
            note: late
              .map((b) => b.name)
              .slice(0, 3)
              .join(" · "),
          },
        ]
      : []),
  ];
  // «nothing waits» is said once every answer is in: one that failed is a page to open, not a peace of mind
  const ready =
    door.isSuccess &&
    payments.isSuccess &&
    support.isSuccess &&
    customers.isSuccess &&
    !odds.isPending;
  return { tasks, ready };
}

function Waiting() {
  const { tasks, ready } = useTasks();
  if (!ready && tasks.length === 0)
    return <div className="surface-panel h-24 animate-pulse rounded-card" aria-hidden />;
  return <WaitingView tasks={tasks} />;
}

function Figure({
  to,
  value,
  text,
  note,
  testId,
}: {
  to: string;
  value: number | null;
  text: string;
  note?: string;
  testId: string;
}) {
  return (
    <Link
      to={to as never}
      data-testid={testId}
      className="surface-panel rounded-card px-4 py-3 transition-colors hover:bg-elevated"
    >
      <span className="numeric block font-display text-2xl font-bold leading-tight">
        {value === null ? "—" : fmtInt(value)}
      </span>
      <span className="block text-caption text-muted-foreground">{text}</span>
      {note ? <span className="block text-caption text-subtle-foreground">{note}</span> : null}
    </Link>
  );
}

const ARRIVING = [
  ["opened", "/admin/users"],
  ["confirmed", "/admin/users"],
  ["paid", "/admin/payments"],
] as const;

/**
 * Who arrives by the open registration (UX-633): the week in figures, the last day under each, and how many accounts still fit. Nothing
 * while it is closed and nobody came by it in the week.
 */
export function ArrivalsView({ arrivals: a }: { arrivals: Arrivals }) {
  if (!a.open && a.week.opened === 0) return null;
  const left = Math.max(0, a.fits - a.day.opened);
  return (
    <section aria-labelledby="summary-arriving" data-testid="summary-arrivals">
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <h2 id="summary-arriving" className="text-title">
          {t("admin.summary.arrivals.title")}
        </h2>
        <p className="text-caption text-muted-foreground">{t("admin.summary.arrivals.window")}</p>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {ARRIVING.map(([what, to]) => (
          <Figure
            key={what}
            to={to}
            value={a.week[what]}
            text={t(`admin.summary.arrivals.${what}`, { count: a.week[what] })}
            note={t("admin.summary.arrivals.day", { n: fmtInt(a.day[what]) })}
            testId={`summary-arrivals-${what}`}
          />
        ))}
        {a.open ? (
          <Figure
            to="/admin/users"
            value={left}
            text={t("admin.summary.arrivals.left", { count: left })}
            note={t("admin.summary.arrivals.of", { n: fmtInt(a.fits) })}
            testId="summary-arrivals-left"
          />
        ) : null}
      </div>
    </section>
  );
}

/** What the registration needs before it opens, in order, each with the codes that hold it back. The switch is the last. */
const STEPS = [
  ["mail", ["email_off"]],
  ["legal", ["consent_gate_not_final", "terms_draft"]],
  ["membership", ["membership_not_enforced"]],
  ["payment", ["payment_not_configured", "price_not_set", "key_unavailable"]],
  ["switch", ["switch_off"]],
] as const;

/** While the registration is closed, what is left to open it: a line for each thing, and the ones already done in one. */
export function OpeningView({ arrivals: a }: { arrivals: Arrivals }) {
  const held = ([, codes]: (typeof STEPS)[number]) =>
    codes.some((code) => a.missing.includes(code));
  const left = STEPS.filter(held);
  const done = STEPS.filter((step) => !held(step));
  if (left.length === 0) return null;
  return (
    <section aria-labelledby="summary-opening" data-testid="summary-opening">
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <h2 id="summary-opening" className="text-title">
          {t("admin.summary.opening.title")}
        </h2>
        <p className="text-caption text-muted-foreground">
          {t("admin.summary.opening.left", { count: left.length })}
        </p>
      </div>
      <div className="surface-panel overflow-hidden rounded-card">
        <ul className="divide-y divide-border">
          {left.map(([step]) => (
            <li key={step} className="flex min-h-14 items-center gap-3 px-4 py-3" data-step={step}>
              <Circle aria-hidden className="h-5 w-5 shrink-0 text-gold" />
              <span className="min-w-0">
                <span className="block text-sm font-semibold">
                  {t(`admin.summary.opening.step.${step}`)}
                </span>
                <span className="block text-caption text-muted-foreground">
                  {t(`admin.summary.opening.note.${step}`, { n: fmtInt(a.fits) })}
                </span>
              </span>
            </li>
          ))}
        </ul>
        {done.length > 0 ? (
          <p className="flex items-center gap-3 border-t border-border px-4 py-3 text-caption text-muted-foreground">
            <CircleCheck aria-hidden className="h-5 w-5 shrink-0 text-positive" />
            {t("admin.summary.opening.done", {
              list: new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(
                done.map(([step]) => t(`admin.summary.opening.name.${step}`)),
              ),
            })}
          </p>
        ) : null}
      </div>
    </section>
  );
}

function Arriving() {
  const found = useQuery(arrivals).data?.data;
  return found ? (
    <>
      {found.open ? null : <OpeningView arrivals={found} />}
      <ArrivalsView arrivals={found} />
    </>
  ) : null;
}

/** The day in four figures, each the door to its page. */
function Today({ overview: o }: { overview: Overview }) {
  const board = useLiveQuery(live.liveBoard);
  const day = useLiveQuery(live.daily(undefined));
  const customers = useQuery({
    queryKey: ["v1", "admin", "customers", "summary"],
    queryFn: () => v1.customers({ limit: 1 }),
  });
  const text = (label: string, value: number | null | undefined) =>
    t(`admin.summary.figures.${label}`, { count: value ?? 0 });
  const inPlay = board.data?.data.matches.length ?? null;
  const picks = day.data ? (day.data.data.set?.items.length ?? 0) : null;
  const accounts = customers.data?.views.find((v) => v.view === "all")?.count ?? null;
  return (
    <section aria-labelledby="summary-today">
      <h2 id="summary-today" className="mb-2 text-title">
        {t("admin.summary.today")}
      </h2>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Figure to="/live" value={inPlay} text={text("live", inPlay)} testId="summary-live" />
        <Figure
          to="/matches"
          value={o.fixtures.upcoming_24h}
          text={text("next", o.fixtures.upcoming_24h)}
          testId="summary-next"
        />
        <Figure to="/picks" value={picks} text={text("picks", picks)} testId="summary-picks" />
        <Figure
          to="/admin/users"
          value={accounts}
          text={text("accounts", accounts)}
          testId="summary-accounts"
        />
      </div>
    </section>
  );
}

function Latest({
  title,
  to,
  action,
  testId,
  children,
}: {
  title: string;
  to: string;
  action: string;
  testId: string;
  children: ReactNode;
}) {
  return (
    <section className="surface-panel rounded-card p-4" data-testid={testId}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-title">{title}</h2>
        <Link
          to={to as never}
          className="tap relative shrink-0 text-caption font-semibold text-primary hover:underline"
        >
          {action}
        </Link>
      </div>
      {children}
    </section>
  );
}

/** What the owner does to get in or to press a button here is not news to him. */
export function newsOf(events: readonly AuditEvent[], me: string | undefined): AuditEvent[] {
  return events.filter(
    (e) =>
      e.actor_email !== me || !/^(login|logout|mfa|session|admin|preferences)\b/.test(e.action),
  );
}

function LastThings() {
  const auth = useAuth();
  const news = useQuery({ queryKey: ["admin", "announcements"], queryFn: v1.announcements });
  const audit = useQuery(live.authAudit());
  const events = newsOf(audit.data?.data ?? [], auth.user?.email);
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Latest
        title={t("admin.summary.activity")}
        to="/admin/audit"
        action={t("admin.summary.seeAll")}
        testId="summary-activity"
      >
        {audit.data && events.length === 0 ? (
          <p className="mt-2 text-sm text-muted-foreground">{t("admin.summary.quiet")}</p>
        ) : null}
        <ul className="mt-1 divide-y divide-border">
          {events.slice(0, 4).map((e) => (
            <li key={e.id} className="flex items-baseline justify-between gap-3 py-2 text-sm">
              <span className="min-w-0 break-words">
                {actionLabel(e.action)}
                {(e.target_email ?? e.actor_email ?? e.email) ? (
                  <span className="block text-caption text-muted-foreground [overflow-wrap:anywhere]">
                    {e.target_email ?? e.actor_email ?? e.email}
                  </span>
                ) : null}
              </span>
              <span
                className="numeric shrink-0 text-caption text-muted-foreground"
                title={formatDateTime(e.at)}
              >
                {formatRelative(e.at)}
              </span>
            </li>
          ))}
        </ul>
      </Latest>
      <Latest
        title={t("admin.summary.announcements")}
        to="/admin/announcements"
        action={t("admin.summary.write")}
        testId="summary-announcements"
      >
        {news.data && news.data.items.length === 0 ? (
          <p className="mt-2 text-sm text-muted-foreground">{t("admin.summary.noAnnouncements")}</p>
        ) : (
          <ul className="mt-1 divide-y divide-border">
            {(news.data?.items ?? []).slice(0, 4).map((a) => (
              <li key={a.id} className="flex items-baseline justify-between gap-3 py-2 text-sm">
                <span className="min-w-0 break-words">
                  {a.title_es || a.title_en || `#${a.id}`}
                </span>
                <span className="shrink-0 text-caption text-muted-foreground">
                  {t(`admin.summary.state.${a.status}`)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Latest>
    </div>
  );
}

export function SummaryPage() {
  const overview = useLiveQuery(live.overview);
  const o = overview.data?.data;
  return (
    <div className="space-y-5">
      <PageHeader
        title={t("admin.pages.overview.title")}
        description={formatDateLong(new Date())}
      />
      {overview.isError ? (
        <ApiErrorNotice error={overview.error} />
      ) : o ? (
        <SystemLine overview={o} />
      ) : (
        <div className="surface-panel h-14 animate-pulse rounded-card" aria-hidden />
      )}
      <Waiting />
      <Arriving />
      {o ? <Today overview={o} /> : null}
      <LastThings />
    </div>
  );
}
