/**
 * One news item (maqueta 09), from the match's news the API already gives - no News v2 needed: its headline and how confirmed it
 * is, PrediGol's own summary with its dates, the four levels and why this one, who it is about, how it bears on the match, every
 * source with its time and its link, how it came to be known and the match's other news. Never an article's text, title or
 * picture. Behind FBI_NEWS_FEED.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ArrowLeft, ChevronRight, ExternalLink, Newspaper } from "lucide-react";
import { CompetitionName } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import { t as tg } from "@/lib/i18n";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { NewsItem, NewsSource, NewsStatus } from "@/lib/api/v1/types_news";
import { useAuth } from "@/lib/auth/AuthProvider";
import { formatDateTime, formatKickoff, getTimeZone } from "@/lib/time";
import { cn } from "@/lib/utils";
import { EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";
import { StatusChip } from "./NewsCard";
import { Crest, Monogram } from "./FrontParts";
import {
  distinctSources,
  firstLink,
  isOfficial,
  itemOf,
  itemPath,
  confirmedByList,
  officialCount,
  relatedOf,
  timelineOf,
} from "./item";
import { t } from "./itemText";
import {
  headline,
  kindLabel,
  relation,
  sourceLine,
  statusHelp,
  statusLabel,
  summary,
  summaryLang,
  whenText,
  whenTitle,
} from "./news";
import { useNews } from "./useNews";

const LEVELS: readonly NewsStatus[] = ["CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR"];

function Section({
  title,
  testId,
  side,
  note,
  children,
}: {
  title: string;
  testId: string;
  side?: string | undefined;
  note?: string | undefined;
  children: React.ReactNode;
}) {
  return (
    <section aria-label={title} data-testid={testId} className="space-y-2">
      <div className="flex items-baseline justify-between gap-3 px-1">
        <h2 className="text-subheading">{title}</h2>
        {side ? <span className="text-caption text-muted-foreground">{side}</span> : null}
      </div>
      {note ? <p className="px-1 text-caption text-muted-foreground">{note}</p> : null}
      <div className="card-surface rounded-card p-4">{children}</div>
    </section>
  );
}

function SourceLink({ source }: { source: NewsSource }) {
  if (!source.url)
    return (
      <span className="text-caption text-muted-foreground">{t("newsitem.sources.noLink")}</span>
    );
  return (
    <a
      href={source.url}
      target="_blank"
      rel="noopener noreferrer"
      className="tap-y relative inline-flex items-center gap-1 text-caption font-semibold text-primary hover:underline"
    >
      {t("newsitem.sources.read")}
      <span className="sr-only">{tg("match.news.readDetail", { source: source.name })}</span>
      <ExternalLink aria-hidden className="h-3 w-3 shrink-0" />
    </a>
  );
}

function SourceRow({ source, now }: { source: NewsSource; now: number }) {
  return (
    <li data-testid="item-source" className="space-y-1 py-3 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-semibold">{source.name}</span>
        {isOfficial(source.tier) ? (
          <span className="rounded-full border border-positive/40 bg-positive-soft px-2 py-0.5 text-micro font-semibold text-positive">
            {tg(`match.news.tier.${source.tier}`)}
          </span>
        ) : null}
      </div>
      <p className="text-caption text-muted-foreground" title={whenTitle(source)}>
        {sourceLine(source)} · {whenText(source, now)}
      </p>
      <SourceLink source={source} />
    </li>
  );
}

function Levels({ item }: { item: NewsItem }) {
  const shown: readonly NewsStatus[] = LEVELS.includes(item.status)
    ? LEVELS
    : [...LEVELS, item.status];
  const count = distinctSources(item).length;
  const official = officialCount(item);
  return (
    <Section title={t("newsitem.level.title")} testId="item-levels">
      <ul className="space-y-1.5">
        {shown.map((s) => {
          const current = s === item.status;
          return (
            <li
              key={s}
              data-testid="item-level"
              data-current={current}
              aria-current={current ? "true" : undefined}
              className={cn(
                "rounded-control border px-3 py-2",
                current ? "border-primary/50 bg-primary-soft" : "border-transparent",
              )}
            >
              <p className={cn("text-sm font-semibold", current && "text-primary")}>
                {statusLabel(s)}{" "}
                {current ? (
                  <span className="ml-1 text-caption font-normal text-muted-foreground">
                    · {t("newsitem.level.current")}
                  </span>
                ) : null}
              </p>
              <p className="text-caption text-muted-foreground">{statusHelp(s)}</p>
            </li>
          );
        })}
      </ul>
      <div className="mt-3 border-t border-border pt-3 text-caption text-muted-foreground">
        <p className="font-semibold text-foreground">
          {t("newsitem.level.why", { level: statusLabel(item.status) })}
        </p>
        <p>
          {t("newsitem.level.basis", { count })}{" "}
          {official > 0
            ? t("newsitem.level.official", { count: official })
            : confirmedByList(item)
              ? null
              : t("newsitem.level.noOfficial")}{" "}
          {t("newsitem.level.rule")}
        </p>
      </div>
    </Section>
  );
}

function Sources({ item, now }: { item: NewsItem; now: number }) {
  const many = item.claims.length > 1;
  const all = distinctSources(item);
  return (
    <Section
      title={t("newsitem.sources.title")}
      testId="item-sources"
      side={t("newsitem.sources.count", { count: all.length })}
      note={many ? t("newsitem.sources.versions") : undefined}
    >
      {many ? (
        <div className="space-y-4">
          {item.claims.map((c, i) => (
            <div key={i} data-testid="item-version" className="space-y-2">
              <p className="text-sm font-semibold">{t("newsitem.sources.version", { n: i + 1 })}</p>
              <p className="text-sm text-foreground/90" lang={summaryLang(c)}>
                {whole(summary(item, c))}
              </p>
              <ul className="divide-y divide-border">
                {c.sources.map((s) => (
                  <SourceRow key={s.name} source={s} now={now} />
                ))}
              </ul>
            </div>
          ))}
        </div>
      ) : (
        <ul className="divide-y divide-border">
          {all.map((s) => (
            <SourceRow key={s.name} source={s} now={now} />
          ))}
        </ul>
      )}
    </Section>
  );
}

function Affects({ match, item, now }: { match: MatchSummary; item: NewsItem; now: number }) {
  return (
    <Section
      title={t("newsitem.affects.title")}
      testId="item-affects"
      note={t("newsitem.affects.note")}
    >
      <p className="mb-2 text-caption text-muted-foreground">{relation(item)}</p>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(match.id) }}
        className="flex items-center gap-3 rounded-control border border-border px-3 py-2.5 hover:bg-elevated/60"
      >
        <Crest name={match.home.name} logo={match.home.logo_url} size={32} />
        <Crest name={match.away.name} logo={match.away.logo_url} size={32} />
        <span className="min-w-0 flex-1">
          <span className="block break-words text-sm font-semibold">
            {match.home.name} – {match.away.name}
          </span>
          <span className="block break-words text-caption text-muted-foreground">
            <CompetitionName competition={match.competition} /> ·{" "}
            {formatKickoff(match.kickoff_at, undefined, now)}
          </span>
        </span>
        <span className="sr-only">{t("newsitem.affects.open")}</span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
      </Link>
    </Section>
  );
}

function About({ match, item }: { match: MatchSummary; item: NewsItem }) {
  const team = item.team;
  return (
    <Section title={t("newsitem.about.title")} testId="item-about">
      <ul className="divide-y divide-border">
        {item.player ? (
          <li className="flex items-center gap-3 py-2.5 first:pt-0">
            <Monogram name={item.player} className="h-9 w-9 rounded-full" />
            <span className="min-w-0 flex-1 break-words text-sm font-semibold">{item.player}</span>
            <span className="text-caption text-muted-foreground">{t("newsitem.about.player")}</span>
          </li>
        ) : null}
        {team ? (
          <li className="flex items-center gap-3 py-2.5 first:pt-0">
            {/* the team's own crest, found by its id among the match's two - never by its name */}
            <Crest
              name={team.name}
              logo={[match.home, match.away].find((side) => side.id === team.id)?.logo_url}
              size={36}
            />
            <Link
              to="/teams/$teamId"
              params={{ teamId: String(team.id) }}
              className="min-w-0 flex-1 break-words text-sm font-semibold text-primary hover:underline"
            >
              {team.name}
            </Link>
            <span className="text-caption text-muted-foreground">{t("newsitem.about.team")}</span>
          </li>
        ) : null}
        <li className="flex items-center gap-3 py-2.5 last:pb-0">
          <Link
            to="/matches/$fixtureId"
            params={{ fixtureId: String(match.id) }}
            className="min-w-0 flex-1 break-words text-sm font-semibold text-primary hover:underline"
          >
            {match.home.name} – {match.away.name}
          </Link>
          <span className="text-caption text-muted-foreground">{t("newsitem.about.match")}</span>
        </li>
      </ul>
    </Section>
  );
}

function Timeline({ item, now }: { item: NewsItem; now: number }) {
  const events = timelineOf(item);
  if (events.length < 2) return null;
  return (
    <Section
      title={t("newsitem.timeline.title")}
      testId="item-timeline"
      note={t("newsitem.timeline.note")}
    >
      <ol className="space-y-3 border-l border-border pl-4">
        {events.map((s) => (
          <li key={s.name} className="relative" data-testid="item-event">
            <span
              aria-hidden
              className={cn(
                "absolute -left-[1.3125rem] top-1.5 h-2 w-2 rounded-full",
                isOfficial(s.tier) ? "bg-primary" : "bg-muted-foreground",
              )}
            />
            <p className="text-sm font-semibold">{s.name}</p>
            <p className="text-caption text-muted-foreground">
              {sourceLine(s)} · {whenText(s, now)}
            </p>
          </li>
        ))}
      </ol>
    </Section>
  );
}

function Related({ items, fixtureId, now }: { items: NewsItem[]; fixtureId: string; now: number }) {
  if (items.length === 0) return null;
  return (
    <Section
      title={t("newsitem.related.title")}
      testId="item-related"
      side={t("newsitem.related.match")}
    >
      <ul className="divide-y divide-border">
        {items.map((i) => (
          <li key={i.id} data-testid="item-related-row">
            <Link
              to="/news/item/$fixtureId/$itemId"
              params={{ fixtureId, itemId: i.id }}
              className="block space-y-1 py-2.5 first:pt-0 last:pb-0 hover:text-primary"
            >
              <span className="block text-sm font-semibold leading-snug">{whole(headline(i))}</span>
              <span className="flex flex-wrap items-center gap-2 text-caption text-muted-foreground">
                <StatusChip status={i.status} bare />
                {whenText(i, now)}
              </span>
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
  const by = distinctSources(item)[0];
  return (
    <article className="flex flex-col gap-5" data-testid="item-view" data-status={item.status}>
      <header className="space-y-2">
        <div className="flex flex-wrap items-center gap-2 text-caption text-muted-foreground">
          {match ? (
            <span>
              <CompetitionName competition={match.competition} />
            </span>
          ) : null}
          <span>{kindLabel(item.kind, claim?.assertion ?? "info")}</span>
          <StatusChip status={item.status} />
        </div>
        {/* lámina 09: the headline is the page's title, in display size */}
        <h1 className="text-pretty font-display text-[1.5rem] font-semibold leading-tight tracking-[-0.01em] md:text-[1.75rem]">
          {whole(headline(item))}
        </h1>
        <p className="text-caption text-muted-foreground" title={whenTitle(item)}>
          {by ? `${by.name} · ` : ""}
          {whenText(item, now)}
        </p>
        <div className="flex flex-wrap gap-3 pt-1">
          {link?.url ? (
            <a
              href={link.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 flex-1 items-center justify-center gap-2 rounded-control border border-border-strong px-4 text-sm font-semibold hover:bg-elevated/60"
              data-testid="item-read"
            >
              {t("newsitem.actions.read")}
              <span className="sr-only">{tg("match.news.readDetail", { source: link.name })}</span>
              <ExternalLink aria-hidden className="h-4 w-4" />
            </a>
          ) : null}
          {match ? (
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId }}
              hash="news"
              className="inline-flex min-h-11 flex-1 items-center justify-center gap-2 rounded-control border border-border-strong px-4 text-sm font-semibold hover:bg-elevated/60"
            >
              {t("newsitem.actions.match")}
            </Link>
          ) : null}
        </div>
      </header>

      <Section
        title={t("newsitem.essential.title")}
        testId="item-essential"
        side={t("newsitem.essential.by")}
      >
        {item.claims.length === 1 && claim ? (
          <p className="text-sm leading-relaxed" lang={summaryLang(claim)}>
            {whole(summary(item, claim))}
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">{t("newsitem.sources.versions")}</p>
        )}
        <dl className="mt-3 divide-y divide-border text-sm">
          <div className="flex justify-between gap-3 py-2">
            <dt className="text-muted-foreground">{t("newsitem.essential.published")}</dt>
            <dd className="numeric font-semibold">
              {item.published_at
                ? item.published_day_only
                  ? whenText(item, now)
                  : formatDateTime(item.published_at, getTimeZone())
                : "—"}
            </dd>
          </div>
          <div className="flex justify-between gap-3 py-2">
            <dt className="text-muted-foreground">{t("newsitem.essential.seen")}</dt>
            <dd className="numeric font-semibold">{formatDateTime(item.seen_at, getTimeZone())}</dd>
          </div>
        </dl>
        <p className="mt-2 text-caption text-muted-foreground">{t("newsitem.essential.note")}</p>
      </Section>

      <Levels item={item} />
      <Sources item={item} now={now} />
      {match ? <Affects match={match} item={item} now={now} /> : null}
      {match ? <About match={match} item={item} /> : null}
      <Timeline item={item} now={now} />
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
