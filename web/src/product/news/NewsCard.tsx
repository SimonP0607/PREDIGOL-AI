/**
 * One news card (plan UX, A10; section 27; UX-509): the news itself is the title, then what is left of PrediGol's own summary (never the
 * article), how sure it is - in words, never only a colour, its explanation on a tap -, what kind of news it is when the title does not
 * say it, when it was published, who says it and the link to the original in a new tab (`rel="noopener noreferrer"`). A contradiction
 * is one card with each claim and its own sources.
 *
 * The relevance orders the cards and is not written on them: «Relevancia alta» was on every one.
 */
import { useId } from "react";
import {
  ArrowLeftRight,
  BadgeCheck,
  CircleDot,
  CircleHelp,
  ExternalLink,
  History,
  type LucideIcon,
} from "lucide-react";
import { hintProps } from "@/components/system/tapHint";
import { t } from "@/lib/i18n";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import type { NewsClaim, NewsItem, NewsSource, NewsStatus } from "@/lib/api/v1/types_news";
import {
  byStanding,
  confirmedBy,
  kindBeside,
  kindLabel,
  levelHelp,
  shownInSpanish,
  sourcesLine,
  statusHelp,
  statusLabel,
  summary,
  summaryLang,
  told,
  whenBrief,
  whenTitle,
} from "./news";
import { whole } from "@/product/shared/whole";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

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

export function StatusChip({
  status,
  bare = false,
  help = statusHelp(status),
}: {
  status: NewsStatus;
  bare?: boolean;
  /** What this item's level rests on, when it is known (UX-539); the level's own otherwise. */
  help?: string;
}) {
  const Icon = STATUS_ICON[status];
  // a state this page does not know yet is left out: without its icon the whole tab failed (UX-495)
  if (!Icon) return null;
  return (
    <span
      {...(bare ? {} : hintProps(help))}
      data-testid="news-status"
      data-status={status}
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-micro font-semibold",
        STATUS_TONE[status],
      )}
    >
      <Icon aria-hidden className="h-3 w-3 shrink-0" />
      {statusLabel(status)}
      {bare ? null : <span className="sr-only">: {help}</span>}
    </span>
  );
}

/** How sure an item is and, of a confirmed one, by whom, side by side: «Confirmado» «por la lista del partido» (UX-539). For a line that wraps. */
export function ItemLevel({ item, bare = false }: { item: NewsItem; bare?: boolean }) {
  const by = confirmedBy(item);
  return (
    <>
      <StatusChip status={item.status} bare={bare} help={levelHelp(item)} />
      {by ? <span data-testid="news-confirmed-by">{by}</span> : null}
    </>
  );
}

/** «Leer en sport.es», to the article in a new tab; what a source without a page of its own says instead. */
export function SourceLink({ sources }: { sources: readonly NewsSource[] }) {
  const first = byStanding(sources).find((s) => s.url);
  if (!first?.url) {
    return (
      <span className="text-caption text-subtle-foreground" data-testid="news-no-link">
        {t("match.news.noLink")}
      </span>
    );
  }
  return (
    <a
      href={first.url}
      target="_blank"
      rel="noopener noreferrer"
      data-testid="news-link"
      onClick={() => track("news_link_clicked")}
      className="tap-y relative inline-flex max-w-full items-center gap-1 text-caption font-semibold text-primary underline-offset-2 hover:underline"
    >
      <span className="min-w-0 break-words">
        {t("match.news.readAt", { source: first.name })}
        <span className="sr-only">{t("match.news.newTab")}</span>
      </span>
      <ExternalLink aria-hidden className="h-3 w-3 shrink-0" />
    </a>
  );
}

/** «(en español)» after a summary that has no translation, on a page in another language. */
export function InSpanish({ claim }: { claim: NewsClaim }) {
  return shownInSpanish(claim) ? (
    <>
      {" "}
      <span className="text-caption text-subtle-foreground" data-testid="news-in-spanish">
        {t("match.news.inSpanish")}
      </span>
    </>
  ) : null;
}

/** Who says it and the way to it, on one line where both fit; `when`, for a list, the time of the newest. */
export function SourcesFoot({
  sources,
  when,
}: {
  sources: readonly NewsSource[];
  when?: string | undefined;
}) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
      <p
        className="min-w-0 break-words text-caption text-muted-foreground"
        data-testid="news-source"
      >
        {sourcesLine(sources)}
        {when ? <span className="whitespace-nowrap"> · {when}</span> : null}
      </p>
      <SourceLink sources={sources} />
    </div>
  );
}

/** One side of a contradiction: what it says, and who. */
function ClaimView({ item, claim }: { item: NewsItem; claim: NewsClaim }) {
  return (
    <div className="space-y-1" data-testid="news-claim" data-assertion={claim.assertion}>
      <p className="text-caption font-semibold text-muted-foreground">
        {ofWomen(kindLabel(item.kind, claim.assertion), womenSide(item.team?.name))}
      </p>
      <p
        className="text-sm leading-relaxed text-foreground/90"
        data-testid="news-summary"
        lang={summaryLang(claim)}
      >
        {whole(summary(item, claim))}
        <InSpanish claim={claim} />
      </p>
      <SourcesFoot sources={claim.sources} />
    </div>
  );
}

export function NewsCard({
  item,
  now,
  noStatus = false,
  underTeam = false,
}: {
  item: NewsItem;
  now?: number | undefined;
  /** Inicio says the status beside the match's title, so its card does not say it twice. */
  noStatus?: boolean;
  /** Under the heading of its team, with its crest (UX-496): the title does not name the team again. */
  underTeam?: boolean;
}) {
  const id = useId();
  const { title, body } = told(item, underTeam);
  const contradiction = item.claims.length > 1;
  const claim = item.claims[0];
  const kind = kindBeside(item);
  const Title = underTeam ? "h4" : "h3";
  return (
    <article
      aria-labelledby={id}
      data-testid="news-card"
      data-item={item.id}
      data-status={item.status}
      data-kind={item.kind}
      className={cn(
        "min-w-0 space-y-1.5 rounded-xl border border-border bg-card p-3.5",
        item.status === "OUTDATED" && "bg-card/70",
      )}
    >
      <Title
        id={id}
        className="break-words text-sm font-semibold leading-snug"
        data-testid="news-headline"
      >
        {whole(title)}
      </Title>
      {body && claim ? (
        <p
          className="text-sm leading-relaxed text-foreground/90"
          data-testid="news-summary"
          lang={summaryLang(claim)}
        >
          {whole(body)}
          <InSpanish claim={claim} />
        </p>
      ) : null}
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
        {noStatus ? null : <ItemLevel item={item} />}
        {kind ? <span data-testid="news-kind">{kind}</span> : null}
        <time
          dateTime={item.published_at ?? item.seen_at}
          {...hintProps(whenTitle(item))}
          data-testid="news-time"
          className="text-subtle-foreground"
        >
          {whenBrief(item, now)}
        </time>
      </p>
      {contradiction ? (
        <div className="mt-2.5 space-y-3 border-l-2 border-warning/40 pl-3">
          {item.claims.map((c, i) => (
            <ClaimView key={i} item={item} claim={c} />
          ))}
        </div>
      ) : claim ? (
        <SourcesFoot sources={claim.sources} />
      ) : null}
    </article>
  );
}
