/**
 * «De dónde salen las cuotas» (/odds/status; plan maestro UX/UI 2026, decision 4; UX-514): when the prices were last read, which bookmakers
 * are compared, what the clock beside a match means and what to do before betting, and the matches still without prices. It reads GET
 * /odds/status and exists only while FBI_ODDS_STATUS is on (the API says so in /auth/me).
 *
 * How the reading is scheduled - at how many hours of the match, by how far away it is - is the owner's («Salud de cuotas», in the
 * console): a reader has no use for it, and the page was mostly that.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import {
  ChevronDown,
  ChevronLeft,
  CircleCheck,
  Clock,
  Info,
  RefreshCw,
  TriangleAlert,
} from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { OddsStatus } from "@/lib/api/v1/types_odds_explorer";
import { useAuth } from "@/lib/auth/AuthProvider";
import { formatKickoff, formatRelative, formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { CompetitionName } from "@/components/football/Logos";
import { PAGE_TITLE } from "@/product/shared/pageTitle";
import { EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { t } from "./oddsText";

export function totals(data: OddsStatus): { fixtures: number; priced: number; late: number } {
  return data.by_horizon.reduce(
    (sum, h) => ({
      fixtures: sum.fixtures + h.fixtures,
      priced: sum.priced + h.with_price,
      late: sum.late + h.stale,
    }),
    { fixtures: 0, priced: 0, late: 0 },
  );
}

/** The bookmakers compared, the ones with the most matches first; late ones say it in words. */
export function Bookmakers({ books }: { books: NonNullable<OddsStatus["by_book"]> }) {
  return (
    <section aria-labelledby="os-books" data-testid="odds-status-books">
      <h2 id="os-books" className="text-title">
        {t("oddspage.sources.books")}
      </h2>
      <ul className="card-surface mt-2 divide-y divide-border/60 rounded-card">
        {books.map((b) => (
          <li
            key={b.id}
            className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-0.5 px-4 py-2.5 text-sm"
            data-testid="odds-status-book"
          >
            <span className="font-semibold">{b.name}</span>
            <span className="numeric text-caption text-muted-foreground">
              {t("oddspage.sources.matches", { count: b.matches })}
              {b.stale > 0 ? (
                <span className="text-warning">
                  {" · "}
                  {t("oddspage.sources.bookLate", { count: b.stale })}
                </span>
              ) : null}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

const KNOW = [
  { key: "clock", icon: Clock },
  { key: "change", icon: RefreshCw },
  { key: "own", icon: Info },
] as const;

function Body({ data }: { data: OddsStatus }) {
  const sum = totals(data);
  const late = sum.late > 0;
  const none = sum.priced === 0;
  const Icon = none ? Clock : late ? TriangleAlert : CircleCheck;
  return (
    <>
      <section
        className="card-surface space-y-1.5 rounded-feature p-4"
        aria-labelledby="os-now"
        data-testid="odds-status-now"
        data-state={none ? "none" : late ? "late" : "ok"}
      >
        <h2 id="os-now" className="flex items-center gap-2 text-subheading">
          <Icon
            aria-hidden
            className={cn(
              "h-5 w-5 shrink-0",
              none ? "text-muted-foreground" : late ? "text-warning" : "text-positive",
            )}
          />
          {t(
            none
              ? "oddspage.sources.none"
              : late
                ? "oddspage.sources.someLate"
                : "oddspage.sources.upToDate",
          )}
        </h2>
        <p className="text-sm text-muted-foreground" data-testid="odds-status-read">
          {data.last_read_at
            ? t("oddspage.sources.lastRead", {
                when: formatRelative(data.last_read_at),
                exact: formatTime(data.last_read_at),
              })
            : t("oddspage.sources.neverRead")}
          {none ? null : (
            <>
              {" "}
              {t("oddspage.sources.priced", { n: sum.priced, total: sum.fixtures })}
              {late ? ` ${t("oddspage.sources.late", { count: sum.late })}` : null}
            </>
          )}
        </p>
      </section>

      {data.by_book && data.by_book.length > 0 ? <Bookmakers books={data.by_book} /> : null}

      <section aria-labelledby="os-know">
        <h2 id="os-know" className="text-title">
          {t("oddspage.sources.know")}
        </h2>
        <ul className="card-surface mt-2 space-y-3 rounded-card p-4 text-sm leading-relaxed">
          {KNOW.map(({ key, icon: KnowIcon }) => (
            <li key={key} className="flex gap-2.5">
              <KnowIcon aria-hidden className="mt-1 h-4 w-4 shrink-0 text-muted-foreground" />
              {t(`oddspage.sources.${key}`)}
            </li>
          ))}
        </ul>
      </section>

      {data.without_price.length > 0 ? (
        <details className="card-surface group/w rounded-card" data-testid="odds-status-bare">
          <summary className="flex min-h-12 cursor-pointer list-none items-center gap-3 px-4 py-2.5 text-sm font-semibold [&::-webkit-details-marker]:hidden">
            <span className="min-w-0 flex-1">
              {t("oddspage.sources.without", { count: data.without_price_total })}
            </span>
            <ChevronDown
              aria-hidden
              className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/w:rotate-180"
            />
          </summary>
          <ul className="divide-y divide-border/60 border-t border-border/60">
            {data.without_price.map((m) => (
              <li key={m.fixture_id}>
                <Link
                  to="/matches/$fixtureId"
                  params={{ fixtureId: String(m.fixture_id) }}
                  className="block px-4 py-2.5 hover:bg-elevated/60"
                >
                  <span className="block text-sm font-semibold">
                    {m.home} – {m.away}
                  </span>
                  <span className="mt-0.5 block text-caption text-muted-foreground">
                    <CompetitionName
                      competition={{ name: m.competition, country: m.competition_country }}
                    />{" "}
                    · {formatKickoff(m.kickoff_at)}
                  </span>
                </Link>
              </li>
            ))}
            {data.without_price_total > data.without_price.length ? (
              <li className="px-4 py-2.5 text-caption text-muted-foreground">
                {t("oddspage.sources.withoutMore", {
                  count: data.without_price_total - data.without_price.length,
                })}
              </li>
            ) : null}
          </ul>
        </details>
      ) : null}
    </>
  );
}

export function OddsStatusPage() {
  const open = useAuth().user?.odds_status === true;
  const q = useQuery({ ...live.oddsStatus, enabled: open, refetchInterval: 60_000 });
  return (
    <div className="mx-auto max-w-2xl space-y-5" data-testid="odds-status">
      <div>
        <Link
          to="/odds"
          className="tap-y relative inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-foreground"
        >
          <ChevronLeft aria-hidden className="h-4 w-4" />
          {t("nav.odds")}
        </Link>
        <h1 className={cn("mt-2", PAGE_TITLE)}>{t("odds.status.title")}</h1>
        <p className="mt-1.5 text-[0.9375rem] text-muted-foreground">
          {t("oddspage.sources.subtitle")}
        </p>
      </div>
      {!open ? (
        <EmptyState page title={t("oddspage.sources.closed")} />
      ) : q.isPending ? (
        <SkeletonCards count={3} />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      ) : q.data.data ? (
        <Body data={q.data.data} />
      ) : (
        <EmptyState title={t("oddspage.sources.none")} />
      )}
    </div>
  );
}
