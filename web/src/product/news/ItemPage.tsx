/**
 * One news item (maqueta 09; UX-509), from the match's news the API already gives - no News v2 needed: the news as its title and what is
 * left of PrediGol's own summary, how sure it is and why, every source in the order they told it with its time and its link, the match
 * and its team, and the match's other news. Never an article's text, title or picture. Behind FBI_NEWS_FEED.
 *
 * It said each source four times - under the title, in the list, in the four levels and in «Cómo se fue sabiendo» -, and the three levels
 * that were not its own.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ArrowLeft, ChevronRight, ExternalLink, Newspaper } from "lucide-react";
import { CompetitionName } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import { t as tg } from "@/lib/i18n";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { NewsClaim, NewsItem, NewsSource } from "@/lib/api/v1/types_news";
import { useAuth } from "@/lib/auth/AuthProvider";
import { formatDateTime, formatKickoff, getTimeZone } from "@/lib/time";
import { track } from "@/lib/track";
import { EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";
import { InSpanish, StatusChip } from "./NewsCard";
import { Crest } from "./FrontParts";
import {
  confirmedByList,
  distinctSources,
  firstLink,
  itemOf,
  officialCount,
  relatedOf,
  timelineOf,
} from "./item";
import { t } from "./itemText";
import {
  headline,
  kindBeside,
  kindLabel,
  levelHelp,
  summary,
  summaryLang,
  told,
  whenBrief,
  whenTitle,
} from "./news";
import { useNews } from "./useNews";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

export function Section({
  title,
  testId,
  children,
}: {
  title: string;
  testId: string;
  children: React.ReactNode;
}) {
  return (
    <section aria-label={title} data-testid={testId} className="space-y-2">
      <h2 className="px-1 text-subheading">{title}</h2>
      <div className="card-surface overflow-hidden rounded-card">{children}</div>
    </section>
  );
}

/** How sure it is, and what that rests on: its own level alone, in two sentences. */
function Level({ item }: { item: NewsItem }) {
  const count = distinctSources(item).length;
  const official = officialCount(item);
  return (
    <Section title={t("newsitem.level.title")} testId="item-level">
      <div className="space-y-2 p-4">
        <StatusChip status={item.status} bare />
        <p className="text-sm leading-relaxed text-foreground/90">{levelHelp(item)}</p>
        <p className="text-caption text-muted-foreground" data-testid="item-basis">
          {t("newsitem.level.basis", { count })}{" "}
          {official > 0
            ? t("newsitem.level.official", { count: official })
            : confirmedByList(item) || item.confirmed_by === "official"
              ? null
              : t("newsitem.level.noOfficial")}
        </p>
      </div>
    </Section>
  );
}

/** A source: who, its standing where it says something, when it told it and the way to it. */
export function SourceRow({ source }: { source: NewsSource }) {
  const body = (
    <>
      <span className="min-w-0 flex-1">
        <span className="block break-words text-sm font-semibold">{source.name}</span>
        <span className="block text-caption text-muted-foreground">
          {[
            source.tier === "media" ? null : tg(`match.news.tier.${source.tier}`),
            source.published_at ? whenTitle(source) : null,
            source.url ? null : t("newsitem.sources.noLink"),
          ]
            .filter(Boolean)
            .join(" · ")}
        </span>
      </span>
      {source.url ? (
        <span className="inline-flex shrink-0 items-center gap-1 text-caption font-semibold text-primary">
          {t("newsitem.sources.read")}
          <span className="sr-only">{tg("match.news.newTab")}</span>
          <ExternalLink aria-hidden className="h-3 w-3" />
        </span>
      ) : null}
    </>
  );
  const shape = "flex min-h-12 items-center gap-3 px-4 py-2.5";
  return (
    <li data-testid="item-source">
      {source.url ? (
        <a
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          onClick={() => track("news_link_clicked")}
          className={`${shape} transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring`}
        >
          {body}
        </a>
      ) : (
        <div className={shape}>{body}</div>
      )}
    </li>
  );
}

/** What each side of a contradiction says, with its own sources. */
function Version({ item, claim }: { item: NewsItem; claim: NewsClaim }) {
  return (
    <div data-testid="item-version" className="border-b border-border/70 last:border-0">
      <p className="px-4 pt-3 text-caption font-semibold text-muted-foreground">
        {ofWomen(kindLabel(item.kind, claim.assertion), womenSide(item.team?.name))}
      </p>
      <p
        className="px-4 pt-0.5 text-sm leading-relaxed text-foreground/90"
        lang={summaryLang(claim)}
      >
        {whole(summary(item, claim))}
        <InSpanish claim={claim} />
      </p>
      <ul className="divide-y divide-border/60">
        {claim.sources.map((s, i) => (
          <SourceRow key={`${s.name}-${i}`} source={s} />
        ))}
      </ul>
    </div>
  );
}

function Sources({ item }: { item: NewsItem }) {
  if (item.claims.length > 1)
    return (
      <Section title={t("newsitem.sources.versions")} testId="item-sources">
        {item.claims.map((c, i) => (
          <Version key={i} item={item} claim={c} />
        ))}
      </Section>
    );
  const sources = timelineOf(item);
  return (
    <Section title={t("newsitem.sources.title")} testId="item-sources">
      <ol className="divide-y divide-border/60">
        {sources.map((s) => (
          <SourceRow key={s.name} source={s} />
        ))}
      </ol>
    </Section>
  );
}

export const ROW =
  "flex min-h-12 items-center gap-3 px-4 py-2.5 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring";

/** The match it is about and the team it touches, each one tap away. */
function Match({ match, item, now }: { match: MatchSummary; item: NewsItem; now: number }) {
  const team = item.team;
  return (
    <Section title={t("newsitem.match.title")} testId="item-match">
      <ul className="divide-y divide-border/60">
        <li>
          <Link
            to="/matches/$fixtureId"
            params={{ fixtureId: String(match.id) }}
            hash="news"
            className={ROW}
          >
            <span className="flex shrink-0 -space-x-1.5">
              <Crest name={match.home.name} logo={match.home.logo_url} size={28} />
              <Crest name={match.away.name} logo={match.away.logo_url} size={28} />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block break-words text-sm font-semibold">
                {match.home.name} – {match.away.name}
              </span>
              <span className="block break-words text-caption text-muted-foreground">
                <CompetitionName competition={match.competition} /> ·{" "}
                {formatKickoff(match.kickoff_at, undefined, now)}
              </span>
            </span>
            <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
          </Link>
        </li>
        {team ? (
          <li>
            <Link to="/teams/$teamId" params={{ teamId: String(team.id) }} className={ROW}>
              {/* the team's own crest, found by its id among the match's two - never by its name */}
              <Crest
                name={team.name}
                logo={[match.home, match.away].find((side) => side.id === team.id)?.logo_url}
                size={28}
              />
              <span className="min-w-0 flex-1 break-words text-sm font-semibold">{team.name}</span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </Link>
          </li>
        ) : null}
      </ul>
    </Section>
  );
}

function Related({ items, fixtureId, now }: { items: NewsItem[]; fixtureId: string; now: number }) {
  if (items.length === 0) return null;
  return (
    <Section title={t("newsitem.related.title")} testId="item-related">
      <ul className="divide-y divide-border/60">
        {items.map((i) => (
          <li key={i.id} data-testid="item-related-row">
            <Link
              to="/news/item/$fixtureId/$itemId"
              params={{ fixtureId, itemId: i.id }}
              className={ROW}
            >
              <span className="min-w-0 flex-1 space-y-1">
                <span className="block break-words text-sm font-semibold leading-snug">
                  {whole(headline(i))}
                </span>
                <span className="flex flex-wrap items-center gap-2 text-caption text-muted-foreground">
                  <StatusChip status={i.status} bare />
                  {whenBrief(i, now)}
                </span>
              </span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </Link>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function ItemBody({
  item,
  match,
  related,
  fixtureId,
}: {
  item: NewsItem;
  match: MatchSummary | null;
  related: NewsItem[];
  fixtureId: string;
}) {
  const now = Date.now();
  const claim = item.claims[0];
  const link = firstLink(item);
  const { title, body } = told(item);
  const kind = kindBeside(item);
  return (
    <article className="flex flex-col gap-5" data-testid="item-view" data-status={item.status}>
      <header className="space-y-2.5">
        {/* lámina 09: the headline is the page's title, in display size */}
        <h1 className="text-pretty break-words font-display text-[1.5rem] font-semibold leading-tight tracking-[-0.01em] md:text-[1.75rem]">
          {whole(title)}
        </h1>
        {body && claim ? (
          <p className="leading-relaxed text-foreground/90" lang={summaryLang(claim)}>
            {whole(body)}
            <InSpanish claim={claim} />
          </p>
        ) : null}
        <p
          className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground"
          title={whenTitle(item)}
        >
          <StatusChip status={item.status} />
          {kind ? <span>{kind}</span> : null}
          <span>{whenBrief(item, now)}</span>
        </p>
        {link?.url ? (
          <a
            href={link.url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => track("news_link_clicked")}
            className="inline-flex min-h-11 max-w-full items-center justify-center gap-2 rounded-control border border-border-strong px-4 py-2 text-sm font-semibold hover:bg-elevated/60 max-sm:w-full"
            data-testid="item-read"
          >
            <span className="min-w-0 break-words">
              {tg("match.news.readAt", { source: link.name })}
              <span className="sr-only">{tg("match.news.newTab")}</span>
            </span>
            <ExternalLink aria-hidden className="h-4 w-4 shrink-0" />
          </a>
        ) : null}
      </header>

      <Level item={item} />
      <Sources item={item} />
      {match ? <Match match={match} item={item} now={now} /> : null}
      <Related items={related} fixtureId={fixtureId} now={now} />

      <p className="px-1 text-caption text-muted-foreground" data-testid="item-rights">
        {t("newsitem.rights")}
      </p>
    </article>
  );
}

export function ItemPage({ fixtureId, itemId }: { fixtureId: string; itemId: string }) {
  const open = useAuth().user?.news_feed === true;
  const load = useNews(fixtureId);
  const view = useQuery({ ...live.matchView(fixtureId), enabled: open });
  const back = (
    <Link
      to="/news"
      className="tap-y relative inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary"
      data-testid="item-back"
    >
      <ArrowLeft aria-hidden className="h-4 w-4" />
      {t("newsitem.back")}
    </Link>
  );
  const none = (
    <EmptyState
      page
      icon={<Newspaper aria-hidden className="h-6 w-6" />}
      title={t("newsitem.notFound.title")}
      body={t("newsitem.notFound.body")}
    />
  );
  let content: React.ReactNode;
  if (!open) {
    content = (
      <EmptyState
        icon={<Newspaper aria-hidden className="h-6 w-6" />}
        title={t("newsitem.closed")}
      />
    );
  } else if (load.status === "pending") {
    content = <SkeletonCards count={3} />;
  } else if (load.status === "error") {
    content = <ErrorState page error={load.error} onRetry={load.retry} />;
  } else {
    const items = load.envelope.data?.items ?? [];
    const item = itemOf(items, itemId);
    const match = view.data?.status === "ok" ? view.data.data.match : null;
    content = item ? (
      <ItemBody
        item={item}
        match={match}
        related={relatedOf(items, itemId)}
        fixtureId={fixtureId}
      />
    ) : (
      none
    );
  }
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4" data-testid="item-page">
      {back}
      {content}
    </div>
  );
}
