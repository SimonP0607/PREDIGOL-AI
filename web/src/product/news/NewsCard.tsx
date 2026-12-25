/**
 * One news card (plan UX, A10; section 27) with its seven elements: the headline (kind and protagonist), the source and its
 * standing in words, the time in the reader's zone, PrediGol's own summary (never the article), the relevance for the match,
 * the status - in words, never only a colour, its explanation on a tap - and the link to the original in a new tab
 * (`rel="noopener noreferrer"`). A contradiction is one card with each claim and its own sources. From IA-016 it also says its relation
 * with the match: what it is about and which side it touches.
 */
import { useId, type ReactNode } from "react";
import {
  ArrowLeftRight,
  BadgeCheck,
  CircleDot,
  CircleHelp,
  ExternalLink,
  History,
  SignalHigh,
  SignalLow,
  SignalMedium,
  Tag,
  type LucideIcon,
} from "lucide-react";
import { hintProps } from "@/components/system/tapHint";
import { t } from "@/lib/i18n";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import type { NewsClaim, NewsItem, NewsRelevance, NewsStatus } from "@/lib/api/v1/types_news";
import {
  headline,
  itemLabel,
  kindLabel,
  ownHeadline,
  relation,
  shownInSpanish,
  summaryLang,
  sourceLine,
  statusHelp,
  statusLabel,
  summary,
  whenText,
  whenTitle,
} from "./news";
import { whole } from "@/product/shared/whole";

const STATUS_TONE: Readonly<Record<NewsStatus, string>> = {
  CONFIRMED: "border-positive/40 bg-positive-soft text-positive",
  PROBABLE: "border-info/40 bg-info-soft text-info",
  CONTRADICTORY: "border-warning/40 bg-warning-soft text-warning",
  RUMOR: "border-border-strong bg-elevated text-muted-foreground",
  OUTDATED: "border-border bg-elevated/60 text-subtle-foreground",
};

const STATUS_ICON: Readonly<Partial<Record<NewsStatus, LucideIcon>>> = {
  CONFIRMED: BadgeCheck,
  PROBABLE: CircleDot,
  CONTRADICTORY: ArrowLeftRight,
  RUMOR: CircleHelp,
  OUTDATED: History,
};

const RELEVANCE_ICON: Readonly<Partial<Record<NewsRelevance, LucideIcon>>> = {
  high: SignalHigh,
  medium: SignalMedium,
  low: SignalLow,
};

export function StatusChip({ status, bare = false }: { status: NewsStatus; bare?: boolean }) {
  const Icon = STATUS_ICON[status];
  // a state or a relevance this page does not know yet is left out: without its icon the whole tab failed (UX-495)
  if (!Icon) return null;
  const help = statusHelp(status);
  return (
    <span
      {...(bare ? {} : hintProps(help))}
      data-testid="news-status"
      data-status={status}
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-micro font-semibold",
        STATUS_TONE[status],
      )}
    >
      <Icon aria-hidden className="h-3 w-3 shrink-0" />
      {statusLabel(status)}
      {bare ? null : <span className="sr-only">: {help}</span>}
    </span>
  );
}

export function RelevanceChip({ relevance }: { relevance: NewsRelevance }) {
  const Icon = RELEVANCE_ICON[relevance];
  if (!Icon) return null;
  const help = t("match.news.relevance.help");
  return (
    <span
      {...hintProps(help)}
      data-testid="news-relevance"
      data-relevance={relevance}
      className="inline-flex items-center gap-1 rounded-full border border-border px-2 py-0.5 text-micro font-medium text-muted-foreground"
    >
      <Icon aria-hidden className="h-3 w-3 shrink-0" />
      {t(`match.news.relevance.${relevance}`)}
      <span className="sr-only">: {help}</span>
    </span>
  );
}

/**
 * What the card has to do with the match (IA-016): its topic and the side it touches, from what the card already carries. Under its
 * team's heading (`bare`, UX-496) the side is said already.
 */
export function RelationChip({
  item,
  bare = false,
}: {
  item: Pick<NewsItem, "kind" | "news_type" | "team" | "claims">;
  bare?: boolean;
}) {
  const help = t("match.news.relationHelp");
  return (
    <span
      {...hintProps(help)}
      data-testid="news-relation"
      data-kind={item.kind}
      className="inline-flex items-center gap-1 rounded-full border border-border px-2 py-0.5 text-micro font-medium text-muted-foreground"
    >
      <Tag aria-hidden className="h-3 w-3 shrink-0" />
      {bare ? itemLabel(item) : relation(item)}
      <span className="sr-only">: {help}</span>
    </span>
  );
}

function SourceLink({ claim }: { claim: NewsClaim }) {
  const primary = claim.sources.find((s) => s.url);
  if (!primary?.url) {
    return (
      <span className="text-caption text-subtle-foreground" data-testid="news-no-link">
        {t("match.news.noLink")}
      </span>
    );
  }
  return (
    <a
      href={primary.url}
      target="_blank"
      rel="noopener noreferrer"
      data-testid="news-link"
      onClick={() => track("news_link_clicked")}
      className="tap-y relative inline-flex items-center gap-1 text-caption font-semibold text-primary underline-offset-2 hover:underline"
    >
      {t("match.news.read")}
      {/* which source, and that it opens another tab: after the words on the screen, never in their place (WCAG 2.5.3) */}
      <span className="sr-only">{t("match.news.readDetail", { source: primary.name })}</span>
      <ExternalLink aria-hidden className="h-3 w-3 shrink-0" />
    </a>
  );
}

function ClaimView({
  item,
  claim,
  labelled,
  when = null,
}: {
  item: NewsItem;
  claim: NewsClaim;
  labelled: boolean;
  /** The time of the card, on the line of the link (UX-496); null: the card says it elsewhere. */
  when?: ReactNode;
}) {
  const sources = claim.sources;
  return (
    <div className="space-y-1" data-testid="news-claim" data-assertion={claim.assertion}>
      {labelled ? (
        <p className="text-micro font-semibold uppercase tracking-[0.06em] text-muted-foreground">
          {kindLabel(item.kind, claim.assertion)}
        </p>
      ) : null}
      <p
        className="text-sm leading-relaxed text-foreground/90"
        data-testid="news-summary"
        lang={summaryLang(claim)}
      >
        {whole(summary(item, claim))}{" "}
        {shownInSpanish(claim) ? (
          <span className="text-caption text-subtle-foreground" data-testid="news-in-spanish">
            {t("match.news.inSpanish")}
          </span>
        ) : null}
      </p>
      <p className="text-caption text-muted-foreground" data-testid="news-source">
        <span className="font-medium">
          {t(sources.length > 1 ? "match.news.sources" : "match.news.source")}
        </span>{" "}
        {sources.length
          ? sources.map((s, i) => (
              <span key={`${s.name}-${i}`} data-tier={s.tier}>
                {i > 0 ? "; " : null}
                <span className="break-words">{sourceLine(s)}</span>
              </span>
            ))
          : t("match.news.someSource")}
      </p>
      {when ? (
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
          {when}
          <SourceLink claim={claim} />
        </div>
      ) : (
        <SourceLink claim={claim} />
      )}
    </div>
  );
}

export function NewsCard({
  item,
  now,
  noStatus = false,
  underTeam = false,
  action,
}: {
  item: NewsItem;
  now?: number | undefined;
  /** Inicio says the status beside the match's title, so its card does not say it twice. */
  noStatus?: boolean;
  /**
   * Under the heading of its team, with its crest (UX-496): the title leads and does not name the team again, and the time goes
   * with the link. The same seven elements, one line less.
   */
  underTeam?: boolean;
  /** A way into the item, inside the card at its foot (lámina 10: the result is one card, not a card and a loose link). */
  action?: ReactNode;
}) {
  const id = useId();
  const contradiction = item.claims.length > 1;
  const Title = underTeam ? "h4" : "h3";
  const title = (
    <Title
      id={id}
      className={cn("break-words text-sm font-semibold leading-snug", underTeam ? null : "mt-2")}
      data-testid="news-headline"
    >
      {whole(headline(item, underTeam))}
    </Title>
  );
  const time = (
    <time
      dateTime={item.published_at ?? item.seen_at}
      {...hintProps(whenTitle(item))}
      data-testid="news-time"
      className={cn("text-caption text-subtle-foreground", underTeam ? null : "ml-auto")}
    >
      {whenText(item, now)}
    </time>
  );
  return (
    <article
      aria-labelledby={id}
      data-testid="news-card"
      data-item={item.id}
      data-status={item.status}
      data-kind={item.kind}
      className={cn(
        "min-w-0 rounded-xl border border-border bg-card p-3.5",
        item.status === "OUTDATED" && "bg-card/70",
      )}
    >
      {underTeam ? title : null}
      <div className={cn("flex flex-wrap items-center gap-1.5", underTeam && "mt-1.5")}>
        {noStatus ? null : <StatusChip status={item.status} />}
        <RelevanceChip relevance={item.relevance} />
        {/* the title of the card says what kind of news it is, unless it is PrediGol's own headline */}
        {underTeam && !ownHeadline(item) ? null : <RelationChip item={item} bare={underTeam} />}
        {underTeam ? null : time}
      </div>
      {underTeam ? null : title}
      <div
        className={cn(
          "mt-1.5",
          contradiction && "mt-2.5 space-y-3 border-l-2 border-warning/40 pl-3",
        )}
      >
        {item.claims.map((claim, i) => (
          <ClaimView
            key={i}
            item={item}
            claim={claim}
            labelled={contradiction}
            when={underTeam && i === 0 ? time : null}
          />
        ))}
      </div>
      {action ? <div className="mt-2.5 border-t border-border/70 pt-2.5">{action}</div> : null}
    </article>
  );
}
