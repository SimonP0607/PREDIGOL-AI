/**
 * Novedades (/updates; plan UX, B6 and section 40): what changed in PrediGol, newest first, in the reader's language -
 * the answer to what readers tell us. Opening it marks the newest entry as seen, and the dot on «Más» goes. An entry
 * born of the readers' comments says so; the others do not pretend. The latest are in sight and «Ver novedades anteriores»
 * (sheet T04) opens the rest. At the foot, the way to tell PrediGol what to change next: a suggestion (A14), or the help
 * when messages are off.
 */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import {
  BellRing,
  ChevronDown,
  ChevronRight,
  Megaphone,
  MessageSquarePlus,
  TrendingUp,
  Wrench,
  Zap,
} from "lucide-react";
import { UnreadDot } from "@/components/layout/MoreSheet";
import { PageHeader } from "@/components/layout/PageHeader";
import { buttonVariants } from "@/components/ui/button";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import { useAuth, useNoPrices } from "@/lib/auth/AuthProvider";
import type { PublicUpdate } from "@/lib/api/v1/types_announcements";
import { t, useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { formatDateYear } from "@/lib/time";
import { digestOf } from "@/product/profile/consents";
import { useReportProblem } from "@/product/support/report";
import { LATEST_UPDATE } from "./latest";
import {
  UPDATES,
  UPDATES_SHOWN,
  UPDATE_FILTERS,
  byDay,
  countByFilter,
  matchesFilter,
  toldTo,
  unseenOf,
  updateDay,
  type UpdateEntry,
  type UpdateFilter,
  type UpdateKind,
} from "./updates";
import { t as entryText } from "./updatesText";

/** A link inside the app, its path, its tab and its anchor apart (the router wants them so). */
function AppLink({
  to,
  children,
  className,
}: {
  to: string;
  children: ReactNode;
  className?: string | undefined;
}) {
  const [address = "/", hash] = to.split("#");
  const [path, query] = address.split("?");
  return (
    <Link
      to={(path || "/") as never}
      {...(query ? { search: Object.fromEntries(new URLSearchParams(query)) as never } : {})}
      {...(hash ? { hash } : {})}
      className={className}
    >
      {children}
    </Link>
  );
}

const KIND_TONE: Record<UpdateKind, string> = {
  new: "bg-primary-soft text-primary",
  improvement: "bg-info-soft text-info",
  fix: "bg-warning-soft text-warning",
  notice: "bg-gold-soft text-gold-strong",
};
const KIND_ICON = { new: Zap, improvement: TrendingUp, fix: Wrench, notice: Megaphone };

/** What the entry is, in a word (decision 9), with its icon (sheet T04): Nuevo, Mejora, Corrección or Aviso. */
function KindTag({ kind }: { kind: UpdateKind }) {
  const Icon = KIND_ICON[kind];
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1 rounded-full px-2.5 text-xs font-semibold",
        KIND_TONE[kind],
      )}
      data-testid="update-kind"
      data-kind={kind}
    >
      <Icon aria-hidden className="h-3 w-3" />
      {t(`support.updates.kind.${kind}`)}
    </span>
  );
}

/** ``unseen``: it was not here the last time the reader came (sheet T04: a green edge and the gold dot). */
function Entry({ entry, unseen }: { entry: UpdateEntry; unseen: boolean }) {
  const titleId = `update-${entry.id}`;
  return (
    <article
      aria-labelledby={titleId}
      data-testid="update"
      data-update={entry.id}
      data-unseen={unseen}
      className={cn("card-surface rounded-card p-4", unseen && "border-primary/40")}
    >
      <p className="flex flex-wrap items-center gap-2 text-caption text-muted-foreground">
        <KindTag kind={entry.kind} />
        <time dateTime={entry.id.slice(0, 10)}>{formatDateYear(updateDay(entry.id))}</time>
        {unseen ? (
          <span className="ml-auto inline-flex items-center">
            <UnreadDot />
          </span>
        ) : null}
      </p>
      <h2 id={titleId} className="mt-2 text-balance text-title leading-snug">
        {entryText(`updates.items.${entry.key}.title`)}
      </h2>
      {entry.fromReaders ? (
        <p
          className="mt-1.5 inline-flex rounded-full border border-gold/40 bg-gold-soft px-2 py-0.5 text-caption font-semibold text-gold-strong"
          data-testid="update-from-readers"
        >
          {t("support.updates.fromReaders")}
        </p>
      ) : null}
      <p className="mt-1.5 text-sm leading-relaxed text-foreground/90">
        {entryText(`updates.items.${entry.key}.body`)}
      </p>
      {entry.to && entry.go ? (
        <AppLink
          to={entry.to}
          className="tap-y relative mt-2 inline-flex min-h-6 items-center gap-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          {entryText(`updates.go.${entry.go}`)}
          <ChevronRight aria-hidden className="h-3.5 w-3.5" />
        </AppLink>
      ) : null}
    </article>
  );
}

/** An entry the owner wrote in the console (closing plan 4.3): his words in the reader's language, dated by its start. */
function OwnerEntry({ entry }: { entry: PublicUpdate }) {
  const { locale } = useI18n();
  const titleId = `update-owner-${entry.id}`;
  return (
    <article
      aria-labelledby={titleId}
      data-testid="update"
      data-update={`owner-${entry.id}`}
      className="card-surface rounded-card p-4"
    >
      <p className="flex flex-wrap items-center gap-2 text-caption text-muted-foreground">
        <KindTag kind="notice" />
        <time dateTime={entry.starts_at.slice(0, 10)}>{formatDateYear(entry.starts_at)}</time>
      </p>
      <h2 id={titleId} className="mt-2 text-title leading-snug">
        {locale === "en" ? entry.title_en : entry.title_es}
      </h2>
      <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-foreground/90">
        {locale === "en" ? entry.body_en : entry.body_es}
      </p>
    </article>
  );
}

/** The page from its entries (a test renders it without a session). ``onSuggest``: messages to PrediGol are on. */
export function UpdatesView({
  entries,
  owner = [],
  lastSeen = null,
  noPrices = false,
  onSuggest,
  notify,
}: {
  entries: readonly UpdateEntry[];
  /** What the owner published as updates: each goes where its day puts it. */
  owner?: readonly PublicUpdate[];
  /** The newest entry of the reader's last visit: what came after it is marked. Null on a first visit, when nothing is. */
  lastSeen?: string | null;
  /** «Solo fútbol» or a pause: nothing about odds, picks or parlays (`toldTo`). */
  noPrices?: boolean;
  onSuggest?: (() => void) | undefined;
  /** «Avisarme de novedades» (sheet T04): whether the reader's weekly summary, which names them, is on; absent when it is not offered. */
  notify?: { on: boolean } | undefined;
}) {
  // the filters of decision 9: everything, or one kind. The owner's communiqués are notices: they show under «Todo».
  const [filter, setFilter] = useState<UpdateFilter>("all");
  const [older, setOlder] = useState(false);
  const firstOlder = useRef<HTMLLIElement>(null);
  const told = toldTo(noPrices, entries);
  const counts = countByFilter(told);
  counts.all += owner.length;
  const listed = byDay(
    told.filter((e) => matchesFilter(e.kind, filter)),
    filter === "all" ? owner : [],
  );
  const shown = older ? listed : listed.slice(0, UPDATES_SHOWN);
  const unseen = unseenOf(entries, lastSeen);
  // the button that opened them is gone: the reading goes on at the first of them
  useEffect(() => {
    if (older) firstOlder.current?.focus({ preventScroll: true });
  }, [older]);
  return (
    <div className="mx-auto max-w-2xl space-y-5" data-testid="updates">
      <PageHeader title={t("support.updates.title")} description={t("support.updates.intro")} />
      {/* «Avisarme de novedades» (sheet T04) with the preference that already exists: the weekly summary by e-mail names
          the week's Novedades. The page says whether it is on and leads to where the reader decides it (their
          notifications, with its own words); it changes no consent from here. */}
      {notify ? (
        <Link
          to="/profile/$section"
          params={{ section: "notifications" }}
          data-testid="updates-notify"
          data-on={notify.on ? "true" : "false"}
          className="tap-y card-surface relative flex min-h-14 items-center gap-3 rounded-card px-4 py-3 hover:bg-elevated focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        >
          <BellRing aria-hidden className="h-5 w-5 shrink-0 text-primary" />
          <span className="min-w-0 flex-1">
            <span className="block text-sm font-semibold">{t("support.updates.notify.title")}</span>
            <span className="block text-caption text-muted-foreground">
              {t(notify.on ? "support.updates.notify.on" : "support.updates.notify.off")}
            </span>
          </span>
          <span className="shrink-0 text-sm font-semibold text-primary">
            {t(notify.on ? "support.updates.notify.change" : "support.updates.notify.turnOn")}
          </span>
        </Link>
      ) : null}
      <div
        role="radiogroup"
        aria-label={t("support.updates.filterLabel")}
        className="scroll-strip -mx-1 flex gap-2 px-1 py-1"
        data-testid="updates-filters"
      >
        {UPDATE_FILTERS.map((f) => (
          <button
            key={f}
            type="button"
            role="radio"
            aria-checked={filter === f}
            onClick={() => setFilter(f)}
            data-testid={`updates-filter-${f}`}
            className={cn(
              "tap-y relative inline-flex h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 text-[0.8125rem] font-semibold leading-none transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
              filter === f
                ? "border-primary/40 bg-primary-soft text-primary"
                : "border-transparent bg-elevated text-foreground-soft hover:text-foreground",
            )}
          >
            {t(`support.updates.filter.${f}`)}
            <span className="numeric text-xs opacity-80">{counts[f]}</span>
          </button>
        ))}
      </div>
      {shown.length === 0 ? (
        <p className="text-sm text-muted-foreground" data-testid="updates-empty">
          {t("support.updates.emptyFilter")}
        </p>
      ) : (
        <ol className="space-y-3" data-testid="updates-list">
          {shown.map((item, i) => (
            <li
              key={"notice" in item ? `owner-${item.notice.id}` : item.entry.id}
              {...(i === UPDATES_SHOWN
                ? { ref: firstOlder, tabIndex: -1, className: "focus:outline-none" }
                : {})}
            >
              {"notice" in item ? (
                <OwnerEntry entry={item.notice} />
              ) : (
                <Entry entry={item.entry} unseen={unseen.has(item.entry.id)} />
              )}
            </li>
          ))}
        </ol>
      )}
      {shown.length < listed.length ? (
        <button
          type="button"
          onClick={() => setOlder(true)}
          data-testid="updates-older"
          className={buttonVariants({ variant: "ghost", block: true })}
        >
          {entryText("updates.older")}
          <ChevronDown aria-hidden />
        </button>
      ) : null}
      <section
        aria-labelledby="updates-suggest-title"
        className="card-surface space-y-2 rounded-card p-4"
        data-testid="updates-suggest"
      >
        <h2
          id="updates-suggest-title"
          className="flex items-center gap-2 font-display text-base font-semibold"
        >
          <MessageSquarePlus aria-hidden className="h-4 w-4 text-primary" />
          {t("support.updates.suggest.title")}
        </h2>
        <p className="text-sm leading-relaxed text-muted-foreground">
          {t("support.updates.suggest.body")}
        </p>
        {onSuggest ? (
          <button
            type="button"
            onClick={onSuggest}
            data-testid="updates-suggest-open"
            className={buttonVariants({ variant: "primary", size: "sm" })}
          >
            {t("support.updates.suggest.action")}
          </button>
        ) : (
          <AppLink
            to="/help"
            className="tap-y relative inline-flex min-h-11 items-center gap-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            {entryText("updates.go.help")}
            <ChevronRight aria-hidden className="h-3.5 w-3.5" />
          </AppLink>
        )}
      </section>
    </div>
  );
}

export function UpdatesPage() {
  const auth = useAuth();
  const qc = useQueryClient();
  const report = useReportProblem();
  const noPrices = useNoPrices();
  const signedIn = auth.status === "signed-in";
  const seen = useQuery({ ...live.updatesSeen, enabled: signedIn });
  const notices = useQuery(live.announcements);
  const last = seen.data?.last_seen;
  const [before, setBefore] = useState<string | null>(null);
  // the newest entry seen: the dot on «Más» goes (a failure keeps it, and the next visit tries again). What was new when the
  // page opened stays marked while it is read.
  useEffect(() => {
    if (!signedIn || !seen.isSuccess || last === LATEST_UPDATE) return;
    setBefore(last ?? null);
    v1.markUpdatesSeen(LATEST_UPDATE)
      .then((saved) => qc.setQueryData(live.updatesSeen.queryKey, saved))
      .catch(() => undefined);
  }, [signedIn, seen.isSuccess, last, qc]);
  // the weekly summary by e-mail is what tells a reader about new entries (plan UX, B8): only while it is offered
  const { locale } = useI18n();
  const consents = useQuery({
    queryKey: ["me", "consents", locale],
    queryFn: () => v1.myConsents(locale),
    enabled: signedIn,
  });
  const digest = digestOf(consents.data);
  return (
    <UpdatesView
      entries={UPDATES}
      noPrices={noPrices}
      owner={notices.data?.updates ?? []}
      lastSeen={before}
      onSuggest={report.available ? () => report.open({ category: "suggestion" }) : undefined}
      notify={digest ? { on: digest.latest?.granted === true } : undefined}
    />
  );
}
