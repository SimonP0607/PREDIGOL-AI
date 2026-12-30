/**
 * Ayuda (/help, plan UX, A14; section 32; UX-516): the reader finds the answer alone or writes to PrediGol. The search first, with
 * three common doubts one tap away; then the assistant and the way to write, side by side; the reader's own messages with their
 * state; the questions by group, each one opening in place (/help#faq-renew opens that one); what explains PrediGol - how it works,
 * the glossary, how it is doing, the short tours. The other channels (WhatsApp, an address, Telegram) only once the owner has
 * published one. «Juego responsable» is one of the groups, and is in every page's foot. Reachable from the menu (two taps from any screen), from every error and with the membership
 * ended or suspended (A8's limited paths). The two questions about the notices on the devices (B7) only while the owner made them
 * available. Somebody who writes in the search that they may hurt themselves is told where to call (UX-596).
 */
import { useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useRouterState } from "@tanstack/react-router";
import {
  Bell,
  BookOpen,
  CalendarDays,
  ChevronRight,
  Compass,
  CreditCard,
  Gauge,
  HeartHandshake,
  KeyRound,
  Mail,
  MessageCircle,
  MessagesSquare,
  Receipt,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Target,
  type LucideIcon,
} from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { fieldVariants } from "@/components/ui/field";
import { live } from "@/lib/api/v1/queries";
import type { ContactChannel, SupportContact, SupportTicket } from "@/lib/api/v1/types_support";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatDateTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { WhatsappLink } from "@/product/support/WhatsappLink";
import { Card, LoadingBlock, PageTitle } from "@/product/shared/States";
import { usePush } from "@/product/push/usePush";
import { ticketsInOrder, useReportProblem } from "@/product/support/report";
import { GuidesPanel } from "@/product/guides/GuidesPanel";
import { useTransparencyOpen } from "@/product/transparency/useTransparencyOpen";
import { AppLink } from "./AppLink";
import { CrisisCall } from "./CrisisCall";
import { AssistantSheet } from "./HelpAssistant";
import { inCrisis } from "./harm";
import { faqSearch } from "./helpSearch";
import { useFaqLink } from "./useFaqLink";
import { reachOf, reachPhrase, type Reach } from "./reach";
import { HOW_PATH } from "./howItWorks";
import {
  FAQ_GROUPS,
  faqAvailable,
  faqAnchor,
  faqAnswer,
  faqQuestion,
  type FaqGroup,
  type FaqId,
} from "./faq";

// the system's secondary button («Noche de partido», sheet 3) for the ways to reach PrediGol
const linkClass = buttonVariants({ variant: "secondary", size: "sm" });

/** «Escríbenos», wherever the help offers it: the sheet that writes to PrediGol. Nothing while messages are off. */
export function ReportButton({ className }: { className?: string }) {
  const report = useReportProblem();
  if (!report.available) return null;
  return (
    <button
      type="button"
      onClick={() => report.open()}
      data-testid="help-report"
      className={cn(buttonVariants({ variant: "primary", size: "sm" }), className)}
    >
      <MessagesSquare aria-hidden className="h-4 w-4" />
      {t("support.help.write")}
    </button>
  );
}

/** Three common doubts, one tap from the search (sheet H01): each fills the search with its words. The third is about picks:
 * «Solo fútbol» and a pause do without it. */
const QUICK_QUERIES = ["mail", "renew", "nopicks"] as const;

const GROUP_ICON: Record<FaqGroup, LucideIcon> = {
  start: Compass,
  account: KeyRound,
  membership: CreditCard,
  matches: CalendarDays,
  picks: Target,
  settlement: Receipt,
  notices: Bell,
  privacy: ShieldCheck,
  responsible: HeartHandshake,
};

/** `typed`: what its search begins with (a test writes it). */
export function HelpPage({ typed = "" }: { typed?: string } = {}) {
  const state = useQuery(live.support);
  // the channels that are published: an answer names only these (AP-H01)
  const reach = useMemo(() => reachOf(state.data?.contact), [state.data?.contact]);
  const push = usePush();
  const hash = useRouterState({ select: (s) => s.location.hash.replace(/^#/, "") });
  const [query, setQuery] = useState(typed);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const searching = query.trim().length > 0;
  const crisis = searching && inCrisis(query);
  const pushOn = push.available;
  const bot = Boolean(state.data?.contact?.telegram_bot);
  const visible = useMemo(() => faqAvailable({ push: pushOn, telegram: bot }), [pushOn, bot]);
  const shown = useMemo(() => new Set(faqSearch(query, visible, reach)), [query, visible, reach]);
  const groups = FAQ_GROUPS.map(
    (g) => [g.id, g.items.filter((id) => shown.has(id))] as const,
  ).filter(([, items]) => items.length > 0);
  const enabled = state.data?.enabled ?? true;
  const tickets = state.data?.tickets ?? [];
  const assistant = Boolean(state.data?.assistant);
  const whatsapp = state.data?.contact?.whatsapp ?? null;
  const noPrices = useNoPrices();
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-5" data-testid="help-page">
      <PageTitle title={t("support.help.heading")} />
      {/* sheet H01: the search first, with three common doubts one tap away */}
      <div className="sticky top-sticky z-10 -mx-1 -mt-2 bg-background/95 px-1 py-2 backdrop-blur">
        <label className="relative block">
          <span className="sr-only">{t("support.help.searchLabel")}</span>
          <Search
            aria-hidden
            className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-subtle-foreground"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("support.help.searchPlaceholder")}
            data-testid="help-search"
            className={cn(fieldVariants(), "h-13 pl-11 text-base sm:text-sm")}
          />
        </label>
        <p className="mt-1.5 text-caption text-subtle-foreground" aria-live="polite">
          {searching && !crisis
            ? shown.size === 0
              ? t("support.help.noResults", { q: query.trim() })
              : t("support.help.results", { count: shown.size })
            : null}
        </p>
      </div>
      {crisis ? <InCrisis /> : null}
      {!searching ? (
        <div className="-mt-3 flex flex-wrap gap-2" data-testid="help-quick">
          {QUICK_QUERIES.filter((k) => k !== "nopicks" || !noPrices).map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setQuery(t(`support.help.quick.${k}.q`))}
              className="tap-y relative inline-flex min-h-8 items-center rounded-full border border-border bg-card px-3 text-[0.8125rem] font-semibold hover:bg-elevated focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
            >
              {t(`support.help.quick.${k}.label`)}
            </button>
          ))}
        </div>
      ) : null}
      {/* while the answer of what is on has not come, its place (UX-443): no tile appears under the finger */}
      {state.isPending ? (
        <LoadingBlock className="h-28 rounded-card" />
      ) : (
        <HelpActions
          assistant={assistant}
          onAssistant={() => setAssistantOpen(true)}
          canWrite={enabled}
          contact={state.data?.contact ?? null}
        />
      )}
      {assistant ? (
        <AssistantSheet
          open={assistantOpen}
          onOpenChange={setAssistantOpen}
          faqShown={visible}
          whatsapp={whatsapp}
          reach={reach}
        />
      ) : null}
      {tickets.length > 0 && !searching ? (
        <MyTickets tickets={tickets} readOnly={!enabled} />
      ) : null}
      {groups.length > 0 && !crisis ? (
        <section aria-labelledby="help-faq" className="flex flex-col gap-2" data-testid="help-faq">
          <h2 id="help-faq" className="text-title">
            {t("support.help.faqTitle")}
          </h2>
          <div className="card-surface divide-y divide-border rounded-card">
            {groups.map(([group, items]) => {
              const Icon = GROUP_ICON[group];
              const open = searching || items.some((id) => hash === faqAnchor(id));
              return (
                <details
                  key={`${group}-${searching ? "found" : "all"}-${hash}`}
                  open={open || undefined}
                  className="group/faq"
                  data-testid="help-group"
                  data-group={group}
                >
                  <summary className="flex min-h-14 cursor-pointer list-none items-center gap-3 px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
                    <Icon aria-hidden className="h-5 w-5 shrink-0 text-primary" />
                    <h3 id={`help-${group}`} className="min-w-0 flex-1 text-sm font-semibold">
                      {t(`support.help.groups.${group}`)}
                    </h3>
                    <ChevronRight
                      aria-hidden
                      className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/faq:rotate-90"
                    />
                  </summary>
                  <div className="flex flex-col gap-2 px-3 pb-3">
                    {items.map((id) => (
                      <Question
                        key={`${id}-${searching ? "found" : "all"}`}
                        id={id}
                        open={searching || hash === faqAnchor(id)}
                        reach={reach}
                      />
                    ))}
                  </div>
                </details>
              );
            })}
          </div>
        </section>
      ) : null}
      {searching ? null : (
        <>
          <MoreHelp />
          <OtherChannels contact={state.data?.contact ?? null} />
          <p
            className="flex items-start gap-2 text-caption text-muted-foreground"
            data-testid="help-never"
          >
            <ShieldCheck aria-hidden className="mt-px h-4 w-4 shrink-0 text-gold" />
            {t("support.help.never")}
          </p>
        </>
      )}
    </div>
  );
}

/** Somebody who writes in the search that they may hurt themselves (UX-596): where to call, and never «nada coincide». */
export function InCrisis() {
  return (
    <div
      role="alert"
      data-testid="help-crisis"
      className="card-surface -mt-2 rounded-card p-4 text-sm leading-relaxed"
    >
      <CrisisCall testId="help-crisis-call" className="sm:flex-row" />
    </div>
  );
}

const ACTION_TILE =
  "tap-y motion-press card-surface relative flex min-h-24 min-w-0 flex-1 basis-40 flex-col justify-between gap-3 rounded-card p-4 text-left hover:bg-elevated focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary";

/**
 * The two things a reader comes to Ayuda for when the search is not enough, side by side (sheet H01; UX-516): the assistant, which
 * answers at once with the help's own texts (only while it is on; sheet H02), and a person, who answers what they write (only while
 * messages are on). With messages off, the page says how else to reach PrediGol, or that there is no way for now.
 */
function HelpActions({
  assistant,
  onAssistant,
  canWrite,
  contact,
}: {
  assistant: boolean;
  onAssistant: () => void;
  canWrite: boolean;
  contact: SupportContact | null;
}) {
  const report = useReportProblem();
  const writeOn = canWrite && report.available;
  const reach = reachOf(contact);
  const icon = "h-6 w-6 shrink-0";
  const text = (title: string, note: string) => (
    <span className="min-w-0">
      <span className="block text-sm font-semibold">{title}</span>
      <span className="block text-caption text-muted-foreground">{note}</span>
    </span>
  );
  return (
    <div className="flex flex-col gap-2" data-testid="help-contact">
      {assistant || writeOn ? (
        <div className="flex flex-wrap gap-2" data-testid="help-actions">
          {assistant ? (
            <button
              type="button"
              onClick={onAssistant}
              className={ACTION_TILE}
              data-testid="help-action-assistant"
              aria-haspopup="dialog"
            >
              <Sparkles aria-hidden className={cn(icon, "text-primary")} />
              {text(t("support.help.actions.assistant"), t("support.help.actions.assistantNote"))}
            </button>
          ) : null}
          {writeOn ? (
            <button
              type="button"
              onClick={() => report.open()}
              className={ACTION_TILE}
              data-testid="help-report"
              aria-haspopup="dialog"
            >
              <MessagesSquare aria-hidden className={cn(icon, "text-gold")} />
              {text(t("support.help.write"), t("support.help.actions.writeNote"))}
            </button>
          ) : null}
        </div>
      ) : null}
      {canWrite ? null : (
        <p className="text-sm text-muted-foreground" data-testid="help-paused">
          {reach.whatsapp || reach.email
            ? t("support.help.contact.off", { reach: reachPhrase(reach) })
            : t("support.help.contact.nothing")}
        </p>
      )}
    </div>
  );
}

function Question({ id, open, reach }: { id: FaqId; open: boolean; reach: Reach }) {
  const link = useFaqLink(id);
  return (
    <details
      id={faqAnchor(id)}
      open={open || undefined}
      data-testid="help-question"
      data-faq={id}
      className="card-surface group scroll-mt-[calc(var(--app-sticky-top,4rem)+5.5rem)] rounded-card"
    >
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-xl px-4 py-3 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <span>{faqQuestion(id)}</span>
        <ChevronRight
          aria-hidden
          className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open:rotate-90"
        />
      </summary>
      <div className="px-4 pb-4">
        <p className="text-sm leading-relaxed text-muted-foreground">{faqAnswer(id, reach)}</p>
        {link ? (
          <AppLink
            to={link.to}
            className="tap-y relative mt-2 inline-flex min-h-6 items-center gap-1 text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            {t(`support.help.go.${link.label}`)}
            <ChevronRight aria-hidden className="h-3.5 w-3.5" />
          </AppLink>
        ) : null}
      </div>
    </details>
  );
}

/** How many of the reader's messages are in sight; the rest open under them. */
const TICKETS_SHOWN = 3;

function MyTickets({ tickets, readOnly }: { tickets: SupportTicket[]; readOnly: boolean }) {
  const row = (ticket: SupportTicket) => (
    <li key={ticket.id}>
      <Link
        to="/help/messages/$ticketId"
        params={{ ticketId: String(ticket.id) }}
        data-testid={`help-ticket-${ticket.id}`}
        className={ROW}
      >
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug">
            {t(`support.report.category.${ticket.category}.label`)}
          </span>
          <span className="block text-caption text-muted-foreground">
            {t("support.help.tickets.number", { id: ticket.id })} ·{" "}
            {formatDateTime(ticket.opened_at)}
          </span>
        </span>
        <span
          className={cn(
            "shrink-0 rounded-full px-2 py-0.5 text-caption font-semibold",
            ticket.status === "answered"
              ? "bg-gold-soft text-gold-strong"
              : ticket.status === "open"
                ? "bg-warning/15 text-warning"
                : "bg-muted text-muted-foreground",
          )}
        >
          {t(`support.help.tickets.status.${ticket.status}`)}
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
      </Link>
    </li>
  );
  const ordered = ticketsInOrder(tickets);
  const rest = ordered.slice(TICKETS_SHOWN);
  return (
    <section
      id="tickets"
      aria-labelledby="help-tickets"
      className="flex scroll-mt-[calc(var(--app-sticky-top,4rem)+5.5rem)] flex-col gap-2"
      data-testid="help-tickets"
    >
      <h2 id="help-tickets" className="text-title">
        {t("support.help.tickets.title")}
      </h2>
      {readOnly ? (
        <p className="text-caption text-muted-foreground">{t("support.help.tickets.readOnly")}</p>
      ) : null}
      <Card as="div" className="overflow-hidden p-0">
        <ul className="divide-y divide-border">{ordered.slice(0, TICKETS_SHOWN).map(row)}</ul>
        {rest.length > 0 ? (
          <details className="group border-t border-border" data-testid="help-tickets-more">
            <summary className="flex min-h-11 cursor-pointer items-center px-4 text-sm font-semibold text-primary group-open:hidden">
              {t("support.help.tickets.more", { count: rest.length })}
            </summary>
            <ul className="divide-y divide-border">{rest.map(row)}</ul>
          </details>
        ) : null}
      </Card>
    </section>
  );
}

const ROW =
  "flex min-h-14 items-center gap-3.5 px-4 py-3 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring";

function Row({
  to,
  icon: Icon,
  title,
  body,
  testId,
}: {
  to: string;
  icon: LucideIcon;
  title: string;
  body: string;
  testId?: string;
}) {
  return (
    <AppLink to={to} className={ROW}>
      <Icon aria-hidden className="h-5 w-5 shrink-0 text-primary" />
      <span className="min-w-0 flex-1" data-testid={testId}>
        <span className="block text-sm font-semibold">{title}</span>
        <span className="block text-caption text-muted-foreground">{body}</span>
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
    </AppLink>
  );
}

/** What explains PrediGol, in one list: how it works, the glossary, how it is doing and the short tours. */
function MoreHelp() {
  const transparency = useTransparencyOpen();
  return (
    <section aria-labelledby="help-more" className="flex flex-col gap-2">
      <h2 id="help-more" className="text-title">
        {t("support.help.more.title")}
      </h2>
      <Card as="div" className="divide-y divide-border overflow-hidden p-0">
        <Row
          to={HOW_PATH}
          icon={Compass}
          title={t("support.help.more.howItWorks")}
          body={t("support.help.more.howItWorksBody")}
          testId="help-how-it-works"
        />
        <Row
          to="/help/glossary"
          icon={BookOpen}
          title={t("support.help.more.glossary")}
          body={t("support.help.more.glossaryBody")}
          testId="help-glossary"
        />
        {transparency ? (
          <Row
            to="/transparency"
            icon={Gauge}
            title={t("transparency.page.link")}
            body={t("transparency.page.linkHint")}
            testId="help-transparency"
          />
        ) : null}
        {/* Plan UX-051: the guides (the welcome tour, the screens'), to see again, and the reader's own switch. */}
        <GuidesPanel />
      </Card>
    </section>
  );
}

const DEFAULT_ORDER: readonly ContactChannel[] = ["whatsapp", "email", "telegram"];

function Channel({
  icon,
  title,
  body,
  action,
  testId,
}: {
  icon: ReactNode;
  title: string;
  body: string;
  action: ReactNode;
  testId?: string;
}) {
  return (
    <li className="flex flex-wrap items-center gap-x-3.5 gap-y-2 px-4 py-3" data-testid={testId}>
      <span className="shrink-0">{icon}</span>
      <div className="min-w-0 flex-1 basis-32">
        <p className="text-sm font-semibold">{title}</p>
        <p className="break-words text-caption text-muted-foreground">{body}</p>
      </div>
      {action}
    </li>
  );
}

/**
 * The ways to PrediGol outside the app (sheet H03): its bot in Telegram (UX-537), WhatsApp, the address and the Telegram channel, each with
 * what it is for, in the owner's order (FBI_SUPPORT_CHANNELS). A channel the owner has not given is not drawn; with none, neither is the block.
 */
function OtherChannels({ contact }: { contact: SupportContact | null }) {
  const whatsapp = contact?.whatsapp ?? null;
  const email = contact?.email ?? null;
  const hours = contact?.hours ?? null;
  // the official channel, announcements only (decision 6): the server gives the link only if it is a t.me address, and
  // the page checks it again before making it a link
  const telegram =
    contact?.telegram_url && contact.telegram_url.startsWith("https://t.me/")
      ? contact.telegram_url
      : null;
  const order = contact?.channels?.length ? contact.channels : DEFAULT_ORDER;
  const icon = "h-5 w-5";
  // the bot goes first (UX-537): it answers at once, at any hour, and passes on what it cannot answer
  const bot = contact?.telegram_bot ? (
    <Channel
      key="bot"
      icon={<Send aria-hidden className={cn(icon, "text-info")} />}
      title={t("support.help.channels.bot")}
      body={t("support.help.channels.botBody")}
      testId="help-channel-bot"
      action={
        <a
          href={`https://t.me/${contact.telegram_bot}`}
          target="_blank"
          rel="noopener noreferrer"
          className={linkClass}
          data-testid="help-bot"
        >
          {t("support.help.channels.botOpen")}
        </a>
      }
    />
  ) : null;
  const channels: Record<ContactChannel, ReactNode> = {
    tickets: null,
    whatsapp: whatsapp ? (
      <Channel
        key="whatsapp"
        icon={<MessageCircle aria-hidden className={cn(icon, "text-positive")} />}
        title={t("support.help.contact.whatsapp")}
        body={
          hours
            ? t("support.help.contact.hours", { hours })
            : t("support.help.channels.whatsappBody")
        }
        testId="help-channel-whatsapp"
        action={
          <WhatsappLink
            digits={whatsapp}
            text={t("support.help.contact.whatsappText")}
            className={linkClass}
            testId="help-whatsapp"
          >
            {t("support.help.channels.whatsappOpen")}
          </WhatsappLink>
        }
      />
    ) : null,
    email: email ? (
      <Channel
        key="email"
        icon={<Mail aria-hidden className={cn(icon, "text-muted-foreground")} />}
        title={t("support.help.contact.email")}
        body={email}
        testId="help-channel-email"
        action={
          <a href={`mailto:${email}`} className={linkClass} data-testid="help-email">
            {t("support.help.channels.emailOpen")}
          </a>
        }
      />
    ) : null,
    telegram: telegram ? (
      <Channel
        key="telegram"
        icon={<Send aria-hidden className={cn(icon, "text-info")} />}
        title={t("support.help.contact.telegram")}
        body={t("support.help.channels.telegramBody")}
        testId="help-channel-telegram"
        action={
          <a
            href={telegram}
            target="_blank"
            rel="noopener noreferrer"
            className={linkClass}
            data-testid="help-telegram"
          >
            {t("support.help.channels.telegramOpen")}
          </a>
        }
      />
    ) : null,
  };
  const shown = [bot, ...order.map((channel) => channels[channel])].filter(Boolean);
  if (shown.length === 0) return null;
  return (
    <section
      id="contact"
      aria-labelledby="help-channels"
      className="flex scroll-mt-[calc(var(--app-sticky-top,4rem)+1rem)] flex-col gap-2"
      data-testid="help-channels"
    >
      <h2 id="help-channels" className="text-title">
        {t("support.help.channels.title")}
      </h2>
      <Card as="div" className="overflow-hidden p-0">
        <ul className="divide-y divide-border">{shown}</ul>
      </Card>
    </section>
  );
}
