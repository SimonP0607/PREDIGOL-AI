/**
 * The directory of competitions (lámina I08; UX-511): a search by name or country, the ones the reader follows, the ones that play today
 * and every one by region and country, folded. A row opens the competition's page when it is open, its matches otherwise, and its star
 * follows it without leaving the list. What data each competition brings is not said here: that is for the console.
 *
 * Shown only while `FBI_COMPETITION_DIRECTORY` is on.
 */
import { useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight, Search } from "lucide-react";
import { CompetitionLogo, CountryFlag } from "@/components/football/Logos";
import { fieldVariants } from "@/components/ui/field";
import { live } from "@/lib/api/v1/queries";
import { useAuth, usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { useDebounced } from "@/lib/useDebounced";
import { cn } from "@/lib/utils";
import { LeagueStar } from "@/product/favorites/LeagueStar";
import { countryLabel } from "@/product/matches/country";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import {
  byRegion,
  directoryEntries,
  firstBlocks,
  searchEntries,
  type DirectoryEntry,
  type RegionGroup,
} from "./directory";
import { t } from "./text";

/** How many of the ones that play today are seen before asking for the rest. */
export const TODAY_SHOWN = 8;
/** How many a search shows. */
const FOUND_SHOWN = 40;

function countryOf(e: DirectoryEntry): string {
  return countryLabel(e.country, e.countryCode) ?? t("competitions.world");
}

function Row({
  e,
  page,
  country = true,
  todayWord = false,
}: {
  e: DirectoryEntry;
  page: boolean;
  /** Under its country's name in a region, it is not said again. */
  country?: boolean;
  /** «3 partidos hoy» where the block does not say that it is of today. */
  todayWord?: boolean;
}) {
  const under = [
    country ? countryOf(e) : null,
    e.kind === "league" ? null : t(`competitions.type.${e.kind}`),
  ].filter(Boolean);
  const matches =
    e.today > 0
      ? t(todayWord ? "competitions.directory.matchesToday" : "competitions.directory.matches", {
          count: e.today,
        })
      : null;
  const body = (
    <>
      <CompetitionLogo src={e.logo} name={e.name} size={28} />
      {/* the whole name, on as many lines as it needs: «AFC Champions League Elite» and «… Two» are not the same (UX-323) */}
      <span className="min-w-0 flex-1">
        <span className="block break-words text-sm font-semibold leading-snug">{e.name}</span>
        {under.length > 0 ? (
          <span className="block break-words text-caption text-muted-foreground">
            {under.join(" · ")}
          </span>
        ) : null}
        {/* under 300 px, below the name: beside it «Championship» was cut in two */}
        {matches ? (
          <span className="numeric hidden text-caption text-muted-foreground max-[299px]:block">
            {matches}
          </span>
        ) : null}
      </span>
      {matches ? (
        <span className="numeric shrink-0 text-right text-caption text-muted-foreground max-[299px]:hidden">
          {matches}
        </span>
      ) : null}
    </>
  );
  const cls =
    "flex min-h-14 min-w-0 flex-1 items-center gap-3 py-2 pl-4 pr-1 hover:bg-elevated focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring max-[339px]:gap-2 max-[339px]:pl-3";
  return (
    <li className="flex items-stretch" data-testid="directory-row" data-id={e.id}>
      {page ? (
        <Link
          to="/competitions/$competitionId"
          params={{ competitionId: String(e.id) }}
          className={cls}
        >
          {body}
        </Link>
      ) : (
        <Link to="/matches" search={{ competition: e.id }} className={cls}>
          {body}
        </Link>
      )}
      <LeagueStar
        league={{
          id: e.id,
          name: e.name,
          country: e.country,
          logo_url: e.logo,
          flag_url: e.flag,
        }}
      />
    </li>
  );
}

const LIST = "card-surface divide-y divide-border overflow-hidden rounded-card";

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="space-y-2" data-testid={id}>
      <h2 id={id} className={SECTION_TITLE}>
        {title}
      </h2>
      {children}
    </section>
  );
}

function RegionRow({ group, page }: { group: RegionGroup; page: boolean }) {
  // its rows are drawn once it opens: two hundred stars and badges are not asked for on every visit
  const [open, setOpen] = useState(false);
  const countries = group.countries.filter((c) => c.label !== "").length;
  return (
    <details
      className="group/r card-surface overflow-hidden rounded-card"
      data-testid="directory-region"
      data-region={group.region}
      onToggle={(ev) => setOpen((ev.currentTarget as HTMLDetailsElement).open)}
    >
      <summary className="flex min-h-14 cursor-pointer list-none items-center gap-3 px-4 py-2 hover:bg-elevated focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold">
            {t(`competitions.directory.region.${group.region}`)}
          </span>
          <span className="numeric block text-caption text-muted-foreground">
            {[
              countries > 0 ? t("competitions.directory.countries", { count: countries }) : null,
              t("competitions.directory.count", { count: group.count }),
            ]
              .filter(Boolean)
              .join(" · ")}
          </span>
        </span>
        <ChevronRight
          aria-hidden
          className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/r:rotate-90"
        />
      </summary>
      {open
        ? group.countries.map((c) => (
            <section key={c.label} aria-label={c.label || undefined}>
              {c.label ? (
                <h3 className="flex items-center gap-2 border-t border-border bg-elevated/50 px-4 py-1.5 text-label text-muted-foreground">
                  <CountryFlag src={c.flag} name={c.label} height={11} />
                  {c.label}
                </h3>
              ) : null}
              <ul className="divide-y divide-border border-t border-border">
                {c.entries.map((e) => (
                  <Row key={e.id} e={e} page={page} country={false} todayWord />
                ))}
              </ul>
            </section>
          ))
        : null}
    </details>
  );
}

export function DirectoryView({
  entries,
  mine,
  page,
  initialQuery = "",
}: {
  entries: readonly DirectoryEntry[];
  /** The ones the reader follows, in his order. */
  mine: readonly number[];
  page: boolean;
  /** What is searched from the start (the tests draw it). */
  initialQuery?: string;
}) {
  const [query, setQuery] = useState(initialQuery);
  const [allToday, setAllToday] = useState(false);
  const term = useDebounced(query.trim());
  const first = useMemo(() => firstBlocks(entries, mine), [entries, mine]);
  const regions = useMemo(() => byRegion(entries, countryOf), [entries]);
  const found = useMemo(() => searchEntries(entries, term, countryOf), [entries, term]);
  const today = allToday ? first.today : first.today.slice(0, TODAY_SHOWN);
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-5" data-testid="directory-page">
      <PageTitle
        quiet
        title={t("competitions.directory.title")}
        subtitle={t("competitions.directory.subtitle")}
      />
      <label className="relative block">
        <span className="sr-only">{t("competitions.directory.search")}</span>
        <Search
          aria-hidden
          className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-subtle-foreground"
        />
        <input
          type="search"
          value={query}
          maxLength={60}
          autoComplete="off"
          enterKeyHint="search"
          onChange={(ev) => setQuery(ev.target.value)}
          placeholder={t("competitions.directory.searchHint")}
          className={cn(fieldVariants(), "pl-11")}
          data-testid="directory-search"
        />
      </label>
      {term ? (
        <section aria-label={t("competitions.directory.results")} className="space-y-2">
          <p role="status" className="text-caption text-muted-foreground">
            {found.length > 0
              ? t("competitions.directory.count", { count: found.length })
              : t("competitions.directory.none", { q: term })}
          </p>
          {found.length > 0 ? (
            <ul className={LIST} data-testid="directory-results">
              {found.slice(0, FOUND_SHOWN).map((e) => (
                <Row key={e.id} e={e} page={page} todayWord />
              ))}
            </ul>
          ) : null}
        </section>
      ) : (
        <>
          {first.mine.length > 0 ? (
            <Section id="directory-mine" title={t("competitions.directory.mine")}>
              <ul className={LIST}>
                {first.mine.map((e) => (
                  <Row key={e.id} e={e} page={page} todayWord />
                ))}
              </ul>
            </Section>
          ) : null}
          {today.length > 0 ? (
            <Section id="directory-today" title={t("competitions.directory.today")}>
              <ul className={LIST}>
                {today.map((e) => (
                  <Row key={e.id} e={e} page={page} />
                ))}
              </ul>
              {first.today.length > today.length ? (
                <button
                  type="button"
                  onClick={() => setAllToday(true)}
                  data-testid="directory-today-all"
                  className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                >
                  {t("competitions.directory.todayAll", { n: first.today.length })}
                  <ChevronRight aria-hidden className="h-4 w-4" />
                </button>
              ) : null}
            </Section>
          ) : null}
          <Section id="directory-all" title={t("competitions.directory.all")}>
            {regions.map((g) => (
              <RegionRow key={g.region} group={g} page={page} />
            ))}
          </Section>
        </>
      )}
    </div>
  );
}

const NONE: readonly number[] = [];

export function DirectoryPage() {
  const auth = useAuth();
  const { directory: on, competitionPage } = usePmReaderSwitches();
  const reader = auth.user?.role === "USER";
  const catalogue = useQuery({ ...live.competitions, enabled: on });
  const favorites = useQuery({ ...live.favorites, enabled: on && reader });
  const entries = useMemo(() => directoryEntries(catalogue.data?.data ?? []), [catalogue.data]);
  const mine = useMemo(
    () =>
      favorites.data && !favorites.data.suggested ? favorites.data.leagues.map((l) => l.id) : NONE,
    [favorites.data],
  );
  if (!on)
    return (
      <Card className="p-4">
        <EmptyState page title={t("competitions.directory.closed")} />
      </Card>
    );
  // his own go first: until his favourites answer, nothing is drawn that they would push down
  if (catalogue.isPending || catalogue.isError || favorites.isLoading)
    return (
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-5">
        <PageTitle quiet title={t("competitions.directory.title")} />
        {catalogue.isError ? (
          <Card>
            <ErrorState error={catalogue.error} onRetry={() => void catalogue.refetch()} />
          </Card>
        ) : (
          <SkeletonCards count={3} />
        )}
      </div>
    );
  return <DirectoryView entries={entries} mine={mine} page={competitionPage} />;
}
