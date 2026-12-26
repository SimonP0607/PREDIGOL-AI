/**
 * The pieces of Noticias (maqueta 08; UX-509): the search with its filters, what opens the page, the news of each match together, the
 * lines of a topic and how to read the confirmation levels. Presentation only: they draw what GET /news gave, never an article's words,
 * title or picture - a news item has no picture of a third party; where a picture would go, there are the crests of its teams.
 */
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { whole } from "@/product/shared/whole";
import { useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronDown, ChevronRight, ListFilter, Search, X } from "lucide-react";
import { formatKickoff } from "@/lib/time";
import { getLocale, intlTag } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { plainName } from "@/lib/plainName";
import { TeamLogo } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import type { NewsStatus, TodayNewsMatch } from "@/lib/api/v1/types_news";
import { InSpanish, SourcesFoot, StatusChip } from "./NewsCard";
import { type Entry, type MatchGroup, type Missing, competitionOf, hueOf, monogram } from "./front";
import { t } from "./frontText";
import { headline, kindBeside, statusHelp, summaryLang, told, whenBrief } from "./news";

/** Two letters on a colour that depends only on the name: where a player's face would be. */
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

/** The match on its Noticias, where all its news and their sources are. */
const matchLink = (match: TodayNewsMatch) =>
  ({
    to: "/matches/$fixtureId",
    params: { fixtureId: String(match.fixture_id) },
    hash: "news",
  }) as const;

/** An item's own page (maqueta 09). */
const itemLink = (e: Entry) =>
  ({
    to: "/news/item/$fixtureId/$itemId",
    params: { fixtureId: String(e.match.fixture_id), itemId: e.item.id },
  }) as const;

/** The search and, beside it, the way to its filters: they were three rows of the page before the first news (UX-509). */
export function SearchBox({
  value,
  onChange,
  filters,
  filtersOpen,
  onFilters,
}: {
  value: string;
  onChange: (next: string) => void;
  /** How many filters are on. */
  filters: number;
  filtersOpen: boolean;
  onFilters: () => void;
}) {
  return (
    <div className="flex items-center gap-2">
      <div role="search" className="relative min-w-0 flex-1">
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
          className="h-11 w-full rounded-control border border-border bg-card pl-10 pr-11 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-search-cancel-button]:hidden"
        />
        {value ? (
          <button
            type="button"
            onClick={() => onChange("")}
            aria-label={t("newsfront.search.clear")}
            data-testid="news-search-clear"
            className="absolute right-0 top-0 inline-flex h-11 w-11 items-center justify-center rounded-control text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            <X aria-hidden className="h-4 w-4" />
          </button>
        ) : null}
      </div>
      <button
        type="button"
        onClick={onFilters}
        aria-expanded={filtersOpen}
        aria-controls="news-filters"
        data-testid="news-filters-toggle"
        className={cn(
          "inline-flex h-11 min-w-11 shrink-0 items-center justify-center gap-1.5 rounded-control border px-3 text-[0.8125rem] font-semibold focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
          filters > 0
            ? "border-primary/40 bg-primary-soft text-primary"
            : "border-border text-foreground-soft hover:text-foreground",
        )}
      >
        <ListFilter aria-hidden className="h-4 w-4 shrink-0" />
        <span className="max-[359px]:sr-only">
          {filters > 0
            ? t("newsfront.filters.buttonActive", { count: filters })
            : t("newsfront.filters.button")}
        </span>
      </button>
    </div>
  );
}

/** What opens the page: the crests of its match, the news as its title, what is left to say and who says it. */
export function LeadCard({ entry, now }: { entry: Entry; now: number }) {
  const { match, item } = entry;
  const claim = item.claims[0];
  const { title, body } = told(item);
  const kind = kindBeside(item);
  return (
    <article
      data-testid="news-lead"
      data-status={item.status}
      className="card-surface space-y-2.5 rounded-card border-primary/30 p-4 sm:p-5"
    >
      <Link
        {...matchLink(match)}
        className="tap-y relative flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5 text-caption text-muted-foreground hover:text-foreground"
        data-testid="news-lead-match"
      >
        <span className="font-semibold text-foreground">
          <MatchLine match={match} size={24} />
        </span>
        <span>
          {competitionOf(match)} · {formatKickoff(match.kickoff_at, undefined, now)}
        </span>
      </Link>
      <h2 className="text-pretty text-title leading-snug">
        <Link
          {...itemLink(entry)}
          className="hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          {whole(title)}
        </Link>
      </h2>
      {body && claim ? (
        <p className="text-sm leading-relaxed text-foreground/90" lang={summaryLang(claim)}>
          {whole(body)}
          <InSpanish claim={claim} />
        </p>
      ) : null}
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
        <StatusChip status={item.status} />
        {kind ? <span>{kind}</span> : null}
        <span className="text-subtle-foreground">{whenBrief(item, now)}</span>
      </p>
      {claim ? <SourcesFoot sources={claim.sources} /> : null}
    </article>
  );
}

/** A title of the page, an optional link on the right and what it holds. */
export function Block({
  title,
  action,
  testId,
  children,
}: {
  title: string;
  action?: ReactNode;
  testId: string;
  children: ReactNode;
}) {
  return (
    <section aria-label={title} data-testid={testId} className="space-y-2.5">
      <div className="flex items-baseline justify-between gap-3 px-1">
        <h2 className={SECTION_TITLE}>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

/** The absent named in a line; the rest are counted. */
const NAMED = 3;

/** «Viktor Lund, Adama Okoro, Lukas Gruber y 2 más»: one line of a phone. */
export function namesOf(entries: readonly Entry[]): string {
  const names = entries.map((e) => plainName(e.item.player) ?? "").filter(Boolean);
  const said = names.length > NAMED + 1 ? names.slice(0, NAMED) : names;
  const more = names.length - said.length;
  return new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(
    more > 0 ? [...said, t("newsfront.missing.more", { count: more })] : said,
  );
}

const LINE =
  "flex gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring";

/** Who is missing on a side: how many, by name, how many of them are still to be confirmed and how many more are only a rumour. */
function MissingLine({ match, side }: { match: TodayNewsMatch; side: Missing }) {
  const all = [...side.out, ...side.doubtful];
  const open = all.filter((e) => e.item.status !== "CONFIRMED").length;
  const title = [
    side.out.length ? t("newsfront.missing.out", { count: side.out.length }) : null,
    side.doubtful.length ? t("newsfront.missing.doubtful", { count: side.doubtful.length }) : null,
  ]
    .filter(Boolean)
    .join(getLocale() === "es" ? " y " : " and ");
  return (
    <li data-testid="news-missing" data-side={side.team.side}>
      <Link {...matchLink(match)} className={LINE}>
        <Crest
          name={side.team.name}
          logo={sideLogo(match, side.team.side)}
          size={28}
          className="mt-0.5"
        />
        <span className="min-w-0 flex-1 space-y-0.5">
          <span className="block text-sm font-semibold leading-snug">
            {whole(
              all.length
                ? t("newsfront.missing.in", { what: title, team: side.team.name })
                : t("newsfront.missing.nothing", { team: side.team.name }),
            )}
          </span>
          {side.out.length ? (
            <span className="block text-caption leading-snug text-muted-foreground">
              {namesOf(side.out)}
            </span>
          ) : null}
          {side.doubtful.length ? (
            <span className="block text-caption leading-snug text-muted-foreground">
              {side.out.length ? `${t("newsfront.missing.doubt")} ` : ""}
              {namesOf(side.doubtful)}
            </span>
          ) : null}
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1 pt-0.5 text-caption text-subtle-foreground">
            {all.length === 0 ? null : open === 0 || open === all.length ? (
              <StatusChip status={open === 0 ? "CONFIRMED" : "PROBABLE"} bare />
            ) : (
              <span>{t("newsfront.missing.open", { count: open })}</span>
            )}
            {side.rumours ? (
              <span data-testid="news-missing-rumours">
                {t(all.length ? "newsfront.missing.rumours" : "newsfront.missing.only", {
                  count: side.rumours,
                })}
              </span>
            ) : null}
          </span>
        </span>
      </Link>
    </li>
  );
}

/** A piece of news in a list: the crest of whom it is about, the news and, under it, how sure it is, what kind and when. */
export function NewsLine({
  entry,
  now,
  withMatch = false,
}: {
  entry: Entry;
  now: number;
  /** Away from its match's card, the line says which match it is of. */
  withMatch?: boolean;
}) {
  const { match, item } = entry;
  const side = item.team?.side ?? "home";
  const kind = kindBeside(item);
  return (
    <li data-testid="news-row" data-status={item.status}>
      <Link {...itemLink(entry)} className={LINE}>
        <Crest
          name={item.team?.name ?? match.home}
          logo={sideLogo(match, side)}
          size={28}
          className="mt-0.5"
        />
        <span className="min-w-0 flex-1 space-y-1">
          <span className="block break-words text-sm font-semibold leading-snug">
            {whole(headline(item))}
          </span>
          {withMatch ? (
            <span className="block break-words text-caption text-muted-foreground">
              {match.home} – {match.away} · {formatKickoff(match.kickoff_at, undefined, now)}
            </span>
          ) : null}
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
            <StatusChip status={item.status} bare />
            {kind ? <span>{kind}</span> : null}
            <span className="text-subtle-foreground">{whenBrief(item, now)}</span>
          </span>
        </span>
      </Link>
    </li>
  );
}

/** The pieces of news of a match told on the page, besides who is missing; the rest are on the match's own. */
const TOLD = 2;

/** The absent a side's line names: the ones counted («y 3 más») are not on the page. */
const namedOf = (m: Missing): number =>
  [m.out, m.doubtful].reduce((n, x) => n + (x.length > NAMED + 1 ? NAMED : x.length), 0);

/** The news of one match together, under its crests, its competition and when it is played (UX-509). */
export function MatchNewsCard({ group, now }: { group: MatchGroup; now: number }) {
  const { match, missing, others, count } = group;
  // a rumour is on the match's own page, with what it is worth; here only where there is nothing else to say of the match
  const known = others.filter((e) => e.item.status !== "RUMOR");
  const shown = (known.length > 0 || missing.length > 0 ? known : others).slice(0, TOLD);
  const hidden = count - shown.length - missing.reduce((n, m) => n + namedOf(m), 0);
  return (
    <article
      className="card-surface min-w-0 overflow-hidden rounded-card"
      data-testid="news-match"
      data-fixture={match.fixture_id}
      data-count={count}
    >
      <Link
        {...matchLink(match)}
        className="flex items-center gap-2 border-b border-border/70 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring"
        data-testid="news-match-open"
      >
        <span className="min-w-0 flex-1">
          <h3 className="text-sm font-semibold leading-snug">
            <MatchLine match={match} size={20} />
          </h3>
          <span className="mt-0.5 block break-words text-caption text-muted-foreground">
            {competitionOf(match)} · {formatKickoff(match.kickoff_at, undefined, now)}
          </span>
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
      </Link>
      <ul className="divide-y divide-border/60">
        {missing.map((side) => (
          <MissingLine key={side.team.side} match={match} side={side} />
        ))}
        {shown.map((e) => (
          <NewsLine key={e.item.id} entry={e} now={now} />
        ))}
      </ul>
      {hidden > 0 ? (
        <Link
          {...matchLink(match)}
          className="flex min-h-11 items-center gap-0.5 border-t border-border/60 px-4 text-caption font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring"
          data-testid="news-match-more"
        >
          {t("newsfront.match.more", { count })}
          <ChevronRight aria-hidden className="h-3.5 w-3.5" />
        </Link>
      ) : null}
    </article>
  );
}

/** The lines of a long list drawn at a time. */
const LINES = 40;

/** The news of one topic or of a search, one after the other, each with its match. */
export function Timeline({ entries, now }: { entries: readonly Entry[]; now: number }) {
  const [drawn, setDrawn] = useState(LINES);
  const left = entries.length - drawn;
  return (
    <>
      <ul
        className="card-surface divide-y divide-border/60 overflow-hidden rounded-card"
        data-testid="news-timeline"
      >
        {entries.slice(0, drawn).map((e) => (
          <NewsLine key={`${e.match.fixture_id}-${e.item.id}`} entry={e} now={now} withMatch />
        ))}
      </ul>
      {left > 0 ? (
        <button
          type="button"
          onClick={() => setDrawn((n) => n + LINES)}
          data-testid="news-timeline-more"
          className={buttonVariants({ variant: "secondary", block: true })}
        >
          {t("newsfront.find.more", { count: Math.min(left, LINES) })}
        </button>
      ) : null}
    </>
  );
}

const LEGEND: readonly NewsStatus[] = ["CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR"];

/** What each level means, folded: it was a screen of the page, every time (UX-509). */
export function Legend() {
  return (
    <details className="group card-surface rounded-card" data-testid="news-legend">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-card px-4 py-2.5 text-sm font-semibold focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        {t("newsfront.legend.title")}
        <ChevronDown
          aria-hidden
          className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open:rotate-180"
        />
      </summary>
      <dl className="space-y-2.5 px-4 pb-4 pt-1">
        {LEGEND.map((s) => (
          <div key={s} className="flex flex-wrap items-start gap-x-3 gap-y-1">
            {/* over its explanation on a phone, beside it from 640 px */}
            <dt className="shrink-0 max-sm:basis-full sm:w-36">
              <StatusChip status={s} bare />
            </dt>
            <dd className="min-w-0 flex-1 text-sm text-muted-foreground">{statusHelp(s)}</dd>
          </div>
        ))}
      </dl>
    </details>
  );
}
