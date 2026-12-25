/**
 * The pieces of Noticias' front page (maqueta 08): the monogram where a picture would be, the search, the section chips, the
 * banner, the lead with its own graphic, the rows of «Tus equipos» and of the timelines, the blocks of the front, the reading
 * of the confirmation levels and where the front page comes from. Presentation only: they draw what GET /news gave, never an
 * article's words, title or picture - a news item has no picture of a third party; where a picture would go, there is the
 * monogram of its teams or a graphic of PrediGol.
 */
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { whole } from "@/product/shared/whole";
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronRight, ExternalLink, Search, X } from "lucide-react";
import { formatDay, formatKickoff, formatRelative, formatTime, relativeDay } from "@/lib/time";
import { t as tg } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { TeamLogo } from "@/components/football/Logos";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import type { NewsStatus, TodayNewsMatch } from "@/lib/api/v1/types_news";
import { StatusChip } from "./NewsCard";
import { type Entry, competitionOf, hueOf, monogram, officialSources, sourceNames } from "./front";
import { t } from "./frontText";
import { headline, statusHelp, summary, whenText } from "./news";

/** Two letters on a colour that depends only on the name: where a team's crest would be. */
export function Monogram({ name, className }: { name: string; className?: string }) {
  const hue = hueOf(name);
  return (
    <span
      aria-hidden
      data-testid="news-monogram"
      style={{ backgroundColor: `hsl(${hue} 38% 26%)`, borderColor: `hsl(${hue} 45% 42%)` }}
      className={cn(
        "inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border text-[0.6875rem] font-bold tracking-wide text-white",
        className,
      )}
    >
      {monogram(name)}
    </span>
  );
}

/**
 * A team's own crest, the one the server stored for it (UX-274): where the news has none the app's own shield with the team's
 * initials stands (the one every other page uses), never a picture borrowed from another team and never a guess from a name.
 */
export function Crest({
  name,
  logo,
  size,
  className,
}: {
  name: string;
  logo: string | null | undefined;
  size: number;
  className?: string | undefined;
}) {
  return (
    <span
      data-testid="news-crest"
      data-has-logo={logo ? "true" : "false"}
      className={cn("inline-flex shrink-0 items-center justify-center", className)}
      style={{ width: size, height: size }}
    >
      <TeamLogo src={logo} name={name} size={size} />
    </span>
  );
}

/** The crest of one side of a match; a side the item does not name is the home one. */
export function sideLogo(match: TodayNewsMatch, side: "home" | "away"): string | null {
  return (side === "away" ? match.away_logo : match.home_logo) ?? null;
}

/** «Home – Away» with a small crest before each name, for the lines that only mention a match. */
export function MatchLine({ match, size = 16 }: { match: TodayNewsMatch; size?: number }) {
  return (
    <span
      data-testid="news-match-line"
      className="inline-flex min-w-0 flex-wrap items-center gap-x-1"
    >
      <span className="inline-flex min-w-0 items-center gap-1">
        <Crest name={match.home} logo={sideLogo(match, "home")} size={size} />
        <span className="min-w-0 break-words">{match.home}</span>
      </span>
      <span aria-hidden>–</span>
      <span className="inline-flex min-w-0 items-center gap-1">
        <Crest name={match.away} logo={sideLogo(match, "away")} size={size} />
        <span className="min-w-0 break-words">{match.away}</span>
      </span>
    </span>
  );
}

/** The outlet that gave an item: the first source of its first claim; PrediGol's own search when it gave none. */
export function outletOf(e: Entry): string | null {
  return e.item.claims[0]?.sources[0]?.name ?? null;
}

/** «12:40» today, «19 nov» another day: on one line in its narrow column. */
export function clockOf(e: Entry, now: number = Date.now()): string {
  const at = e.item.published_at ?? e.item.seen_at;
  return relativeDay(at, undefined, now) === "today" ? formatTime(at) : formatDay(at);
}

const matchLink = (e: Entry) =>
  ({
    to: "/matches/$fixtureId",
    params: { fixtureId: String(e.match.fixture_id) },
    hash: "news",
  }) as const;

/** An item's own page (maqueta 09). */
const itemLink = (e: Entry) =>
  ({
    to: "/news/item/$fixtureId/$itemId",
    params: { fixtureId: String(e.match.fixture_id), itemId: e.item.id },
  }) as const;

export function FrontHeader({
  today,
  updatedAt,
  now,
}: {
  today: string;
  updatedAt: number;
  now: number;
}) {
  return (
    <div className="space-y-1" data-testid="news-front-header">
      <p className="text-overline uppercase text-muted-foreground">{today}</p>
      {updatedAt > 0 ? (
        <p className="numeric text-caption text-muted-foreground" data-testid="news-updated">
          {t("newsfront.updated", {
            when: formatRelative(updatedAt, now),
            time: formatTime(updatedAt),
          })}
        </p>
      ) : null}
    </div>
  );
}

export function SearchBox({
  value,
  onChange,
}: {
  value: string;
  onChange: (next: string) => void;
}) {
  return (
    <div role="search" className="relative">
      <label className="sr-only" htmlFor="news-search">
        {t("newsfront.search.label")}
      </label>
      <Search
        aria-hidden
        className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
      />
      <input
        id="news-search"
        type="search"
        value={value}
        onChange={(ev) => onChange(ev.target.value)}
        placeholder={t("newsfront.search.placeholder")}
        autoComplete="off"
        data-testid="news-search"
        className="h-11 w-full rounded-control border border-border bg-card pl-10 pr-10 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-search-cancel-button]:hidden"
      />
      {value ? (
        <button
          type="button"
          onClick={() => onChange("")}
          aria-label={t("newsfront.search.clear")}
          data-testid="news-search-clear"
          className="tap-y absolute right-1.5 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-full text-muted-foreground hover:text-foreground"
        >
          <X aria-hidden className="h-4 w-4" />
        </button>
      ) : null}
    </div>
  );
}

export function SectionChips({
  options,
  value,
  onChange,
}: {
  options: ReadonlyArray<{ key: string; label: string }>;
  value: string;
  onChange: (key: string) => void;
}) {
  return (
    <ScrollStrip
      role="radiogroup"
      aria-label={t("newsfront.sections.label")}
      className="flex gap-2 py-1"
      data-testid="news-sections"
    >
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          role="radio"
          aria-checked={value === o.key}
          onClick={() => onChange(o.key)}
          data-testid={`news-section-${o.key}`}
          className={cn(
            "tap-y relative inline-flex h-10 shrink-0 items-center whitespace-nowrap rounded-full border px-4 text-[0.8125rem] font-semibold leading-none transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
            value === o.key
              ? "border-primary/40 bg-primary-soft text-primary"
              : "border-transparent bg-elevated text-foreground-soft hover:text-foreground",
          )}
        >
          {o.label}
        </button>
      ))}
    </ScrollStrip>
  );
}

/** «Última hora · …»: the newest news, one line, above the lead. */
export function Banner({ entry, now }: { entry: Entry; now: number }) {
  const outlet = outletOf(entry);
  return (
    <Link
      {...itemLink(entry)}
      data-testid="news-banner"
      className="flex items-start gap-3 rounded-card border border-primary/30 bg-primary-soft px-4 py-3 hover:bg-primary-soft/80"
    >
      <div className="min-w-0 flex-1 space-y-0.5">
        <p className="text-sm font-semibold leading-snug">
          <span className="text-primary">{t("newsfront.breaking.label")}</span> ·{" "}
          {whole(headline(entry.item))}
        </p>
        <p className="text-caption text-muted-foreground">
          {formatRelative(entry.item.published_at ?? entry.item.seen_at, now)}
          {outlet ? ` · ${outlet}` : ""}
        </p>
      </div>
      <ChevronRight aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
    </Link>
  );
}

/** The lead: a graphic of PrediGol's own where a photograph would be (its teams' monograms), then the item. */
export function LeadCard({ entry, now }: { entry: Entry; now: number }) {
  const { match, item } = entry;
  const claim = item.claims[0];
  const source = claim?.sources.find((s) => s.url);
  const outlet = outletOf(entry);
  return (
    <article
      data-testid="news-lead"
      data-status={item.status}
      className="card-surface overflow-hidden rounded-card"
    >
      <div
        aria-hidden
        data-testid="news-lead-graphic"
        className="relative flex h-32 items-center justify-center gap-4 bg-[repeating-linear-gradient(135deg,var(--elevated)_0_14px,var(--card)_14px_28px)] sm:h-40"
      >
        <Crest name={match.home} logo={sideLogo(match, "home")} size={64} />
        <span className="text-caption font-semibold text-muted-foreground">
          {formatKickoff(match.kickoff_at, undefined, now)}
        </span>
        <Crest name={match.away} logo={sideLogo(match, "away")} size={64} />
        <span className="absolute bottom-2 right-3 text-micro uppercase tracking-[0.08em] text-subtle-foreground">
          {t("newsfront.lead.graphic")}
        </span>
      </div>
      <div className="space-y-2 p-4">
        <div className="flex flex-wrap items-center gap-2 text-caption text-muted-foreground">
          <span>{competitionOf(match)}</span>
          <StatusChip status={item.status} />
        </div>
        <h2 className="text-balance text-title leading-snug">
          <Link
            {...itemLink(entry)}
            className="hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            {whole(headline(item))}
          </Link>
        </h2>
        {claim ? (
          <p className="text-sm leading-relaxed text-foreground/90" lang="es">
            {whole(summary(item, claim))}
          </p>
        ) : null}
        <p className="text-caption text-muted-foreground">
          {outlet ? `${outlet} · ` : ""}
          {whenText(item, now)}
        </p>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1">
          <Link
            {...matchLink(entry)}
            className="tap-y relative inline-flex items-center gap-2 text-caption font-semibold text-primary hover:underline"
          >
            <Crest name={match.home} logo={sideLogo(match, "home")} size={24} />
            <Crest name={match.away} logo={sideLogo(match, "away")} size={24} />
            {match.home} – {match.away}
          </Link>
          {source?.url ? (
            <a
              href={source.url}
              target="_blank"
              rel="noopener noreferrer"
              className="tap-y relative inline-flex items-center gap-1 text-caption font-semibold text-primary hover:underline"
            >
              {/* the same words as the card's link to the original */}
              {tg("match.news.read")}
              <span className="sr-only">
                {tg("match.news.readDetail", { source: source.name })}
              </span>
              <ExternalLink aria-hidden className="h-3 w-3 shrink-0" />
            </a>
          ) : null}
        </div>
      </div>
    </article>
  );
}

/** A card of the front: a title, an optional link on the right and the content. */
export function Block({
  title,
  action,
  testId,
  note,
  children,
}: {
  title: string;
  action?: ReactNode;
  testId: string;
  note?: string;
  children: ReactNode;
}) {
  return (
    <section aria-label={title} data-testid={testId} className="space-y-2">
      <div className="flex items-baseline justify-between gap-3 px-1">
        <h2 className={SECTION_TITLE}>{title}</h2>
        {action}
      </div>
      <div className="card-surface rounded-card p-4">{children}</div>
      {note ? <p className="px-1 text-caption text-muted-foreground">{note}</p> : null}
    </section>
  );
}

export function SeeAll({ onClick, label }: { onClick: () => void; label: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="tap-y relative inline-flex items-center gap-0.5 text-caption font-semibold text-primary hover:underline"
    >
      {label}
      <ChevronRight aria-hidden className="h-3.5 w-3.5" />
    </button>
  );
}

/** One line of a timeline: the hour, the headline, how confirmed it is and who says it. */
export function TimelineRow({ entry, now }: { entry: Entry; now: number }) {
  const outlet = outletOf(entry);
  return (
    <li data-testid="news-row" data-status={entry.item.status}>
      <Link {...itemLink(entry)} className="flex gap-3 rounded-control py-2.5 hover:bg-elevated/60">
        <time
          dateTime={entry.item.published_at ?? entry.item.seen_at}
          className="numeric w-14 shrink-0 pt-0.5 text-caption text-muted-foreground"
        >
          {clockOf(entry, now)}
        </time>
        <span className="min-w-0 flex-1 space-y-1">
          <span className="block text-sm font-semibold leading-snug">
            {whole(headline(entry.item))}
          </span>
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
            <StatusChip status={entry.item.status} bare />
            {/* the crests part the outlet from the match: a dot stayed alone at the end of its line on a phone (UX-477) */}
            <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5">
              {outlet ? <span className="min-w-0 break-words">{outlet}</span> : null}
              <MatchLine match={entry.match} />
            </span>
          </span>
        </span>
      </Link>
    </li>
  );
}

export function Timeline({ entries, now }: { entries: readonly Entry[]; now: number }) {
  return (
    <ul className="divide-y divide-border" data-testid="news-timeline">
      {entries.map((e) => (
        <TimelineRow key={`${e.match.fixture_id}-${e.item.id}`} entry={e} now={now} />
      ))}
    </ul>
  );
}

/** One line of «Tus equipos»: the monogram of the team, who it plays, the headline and its level. */
export function TeamRow({ entry, now }: { entry: Entry; now: number }) {
  const { match, item } = entry;
  const team = item.team?.name ?? match.home;
  const rival = team === match.home ? match.away : match.home;
  const teamSide = item.team?.side ?? "home";
  const line =
    item.team?.side === "home"
      ? t("newsfront.mine.hosts", { team, rival })
      : item.team?.side === "away"
        ? t("newsfront.mine.visits", { team, rival })
        : t("newsfront.mine.plays", { home: match.home, away: match.away });
  const outlet = outletOf(entry);
  return (
    <li data-testid="news-team-row" data-status={item.status}>
      <Link {...itemLink(entry)} className="flex gap-3 rounded-control py-3 hover:bg-elevated/60">
        <Crest name={team} logo={sideLogo(match, teamSide)} size={36} className="mt-0.5" />
        <span className="min-w-0 flex-1 space-y-1">
          {/* whole, on two lines where it must: cut, it lost the rival or the hour */}
          <span className="block text-pretty text-caption text-muted-foreground">
            {line} · {formatKickoff(match.kickoff_at, undefined, now)}
          </span>
          <span className="block text-sm font-semibold leading-snug">{whole(headline(item))}</span>
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
            <StatusChip status={item.status} bare />
            <span>
              {outlet ? `${outlet} · ` : ""}
              {whenText(item, now)}
            </span>
          </span>
        </span>
      </Link>
    </li>
  );
}

const LEGEND: readonly NewsStatus[] = ["CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR"];

/** «Cómo leer el nivel de confirmación»: the four levels the feed uses, each with its own explanation. */
export function Legend() {
  return (
    <Block title={t("newsfront.legend.title")} testId="news-legend">
      <dl className="space-y-2.5">
        {LEGEND.map((s) => (
          <div key={s} className="flex flex-wrap items-start gap-x-3 gap-y-1">
            {/* over its explanation on a phone, beside it from 640 px */}
            <dt className="shrink-0 max-sm:basis-full sm:w-36">
              <StatusChip status={s} bare />
            </dt>
            <dd className="min-w-0 flex-1 text-sm text-muted-foreground">
              {statusHelp(s)}
              {/* with its own: under the whole list «No es un nivel, es un aviso» said it of nobody (UX-480) */}
              {s === "CONTRADICTORY" ? (
                <span className="mt-0.5 block text-caption text-subtle-foreground">
                  {t("newsfront.legend.note")}
                </span>
              ) : null}
            </dd>
          </div>
        ))}
      </dl>
    </Block>
  );
}

/** «De dónde sale la portada de hoy»: how many news items there are and how many outlets say them. */
export function Origin({ total, entries }: { total: number; entries: readonly Entry[] }) {
  const sources = sourceNames(entries).length;
  const official = officialSources(entries);
  return (
    <Block
      title={t("newsfront.origin.title")}
      testId="news-origin"
      note={t("newsfront.origin.note")}
    >
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded-control border border-border bg-elevated/50 p-3">
          <p className="text-caption text-muted-foreground">{t("newsfront.origin.news")}</p>
          <p className="numeric text-display">{total}</p>
          <p className="text-caption text-muted-foreground">{t("newsfront.origin.newsSub")}</p>
        </div>
        <div className="rounded-control border border-border bg-elevated/50 p-3">
          <p className="text-caption text-muted-foreground">{t("newsfront.origin.sources")}</p>
          <p className="numeric text-display">{sources}</p>
          <p className="text-caption text-muted-foreground">
            {t("newsfront.origin.sourcesSub", { count: official })}
          </p>
        </div>
      </div>
    </Block>
  );
}
