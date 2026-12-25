/**
 * Láminas C02 «Comparar casas» and C04 «Movimiento» as their own page (auditoría correctiva, 5-dic-2026): the match on top, the
 * market and the view, then every bookmaker's price with its margin, what taking the best of each would cost, or the best
 * price over time. It reuses the explorer's own panels and data; the quick panel inside each row of Cuotas stays.
 */
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { fmtPct } from "@/lib/i18n/format";
import { formatKickoff } from "@/lib/time";
import { Segmented } from "@/components/ui/segmented";
import { CompetitionName, TeamName } from "@/components/football/Logos";
import { Card, EmptyState, ErrorState, LoadingBlock } from "@/product/shared/States";
import { API_EXPLORER_DATA } from "../explorer/apiData";
import { bookLine, bookMarket, compareGrid } from "../explorer/compare";
import type { RowEnv } from "../explorer/env";
import type { OddsBoardRow, OddsMarketInfo } from "../explorer/model";
import { ComparePanel, MovementPanel } from "../explorer/Panels";
import { bestMargin } from "./bestMargin";
import { PAGE_MARKETS } from "./pageMarkets";
import { t } from "./oddsPageText";

export type OddsView = "compare" | "movement";

function useMarketInfos() {
  const families = API_EXPLORER_DATA.useFamilies(
    { hours: 72, day: null, country: null, competition: null },
    { paused: false, enabled: true },
  );
  const infos = new Map<string, { info: OddsMarketInfo; family: string }>();
  const list = Array.isArray(families.data?.families) ? families.data.families : [];
  for (const f of list)
    for (const m of f.markets) if (!infos.has(m.key)) infos.set(m.key, { info: m, family: f.key });
  return { infos: families.data ? infos : null, families };
}

function BestOfEach({ env, row }: { env: RowEnv; row: OddsBoardRow }) {
  const book = env.data.useMatchBook(row.fixture_id, env.family, true);
  const line = bookLine(bookMarket(book.data, env.info.key, env.period), row.line);
  const grid = line ? compareGrid(env.info, line, book.data?.bookmakers ?? []) : null;
  const best = grid ? bestMargin(grid) : null;
  if (!best) return null;
  return (
    <section
      className="card-surface space-y-3 rounded-xl p-4 sm:p-5"
      data-testid="odds-best-of-each"
    >
      <h2 className="font-display text-lg font-semibold">{t("oddspage.bestTitle")}</h2>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-overline text-muted-foreground">{t("oddspage.bestLabel")}</p>
          <p className="numeric font-display text-3xl font-extrabold">{fmtPct(best.combined)}</p>
        </div>
        <p className="max-w-[16rem] text-right text-caption text-muted-foreground">
          {t("oddspage.bestVs", { from: fmtPct(best.from), to: fmtPct(best.to) })}
        </p>
      </div>
      <p className="text-caption text-subtle-foreground">{t("oddspage.bestHint")}</p>
    </section>
  );
}

export function MatchOddsPage({ fixtureId }: { fixtureId: number }) {
  const search = useSearch({ strict: false }) as { v?: OddsView; m?: string };
  const navigate = useNavigate();
  const view: OddsView = search.v === "movement" ? "movement" : "compare";
  const market = PAGE_MARKETS.find((p) => p.key === search.m) ?? PAGE_MARKETS[0]!;
  const match = useQuery(live.matchView(String(fixtureId)));
  const { infos, families } = useMarketInfos();
  const m = match.data?.data.match;
  // what could not be asked is said, and asked again; it is not «este partido no tiene cuotas» (UX-443)
  const failed = !m && match.isError ? match : !infos && families.isError ? families : null;
  const found = infos?.get(market.key);
  const set = (next: { v?: OddsView; m?: string }) =>
    void navigate({
      to: ".",
      search: { v: next.v ?? view, m: next.m ?? market.key } as never,
      replace: true,
    });

  const row: OddsBoardRow | null = m
    ? {
        fixture_id: fixtureId,
        kickoff_at: m.kickoff_at,
        competition_id: m.competition.id,
        home: { id: m.home.id, name: m.home.name, logo_url: m.home.logo_url ?? null },
        away: { id: m.away.id, name: m.away.name, logo_url: m.away.logo_url ?? null },
        line: market.line,
        lines: market.line ? [market.line] : [],
        selections: [],
        captured_at: m.kickoff_at,
        provider_update_at: null,
        state: "current",
      }
    : null;
  const env: RowEnv | null =
    found && row
      ? {
          data: API_EXPLORER_DATA,
          info: found.info,
          period: "FT",
          family: found.family,
          bookmakers: new Map(),
          competitions: new Map(),
          now: Date.now(),
          moves: new Map(),
          version: 0,
          withDay: false,
        }
      : null;
  const sides = m ? { home: m.home.name, away: m.away.name } : { home: "", away: "" };

  return (
    <div
      className="mx-auto w-full max-w-3xl space-y-5"
      data-testid="match-odds-page"
      data-view={view}
    >
      <Link
        to="/odds"
        className="tap-y relative inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-foreground"
      >
        <ChevronLeft aria-hidden className="h-4 w-4" />
        {t("oddspage.back")}
      </Link>
      {/* the page's title for a screen reader: on the screen, the card below says it with its crests (UX-438) */}
      {m ? (
        <h1 className="sr-only">
          {m.home.name} – {m.away.name}
        </h1>
      ) : null}
      {m ? (
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(fixtureId) }}
          className="card-surface flex flex-wrap items-center gap-3 rounded-xl p-4 hover:border-border-strong"
          data-testid="match-odds-header"
        >
          <span className="min-w-0 flex-1 basis-36 space-y-1">
            <TeamName name={m.home.name} logo={m.home.logo_url} size={22} strong wrap />
            <TeamName name={m.away.name} logo={m.away.logo_url} size={22} strong wrap />
            <span className="block text-caption text-muted-foreground">
              <CompetitionName competition={m.competition} /> · {formatKickoff(m.kickoff_at)}
            </span>
          </span>
          <span className="inline-flex shrink-0 items-center gap-0.5 text-xs font-semibold text-primary">
            {t("oddspage.openMatch")}
            <ChevronRight aria-hidden className="h-4 w-4" />
          </span>
        </Link>
      ) : match.isError ? null : (
        <LoadingBlock className="h-24 rounded-xl" />
      )}
      <Segmented
        label={t("oddspage.views")}
        value={view}
        onChange={(v) => set({ v })}
        size="lg"
        full
        options={[
          { value: "compare" as const, label: t("oddspage.compare") },
          { value: "movement" as const, label: t("oddspage.movement") },
        ]}
        testId="match-odds-view"
      />
      <Segmented
        label={t("oddspage.markets")}
        value={market.key}
        onChange={(k) => set({ m: k })}
        full
        // lámina C02's own words: the full names («Resultado final (1X2)») ran out of their segment on a phone (UX-346)
        options={PAGE_MARKETS.map((p) => ({ value: p.key, label: t(`oddspage.market.${p.word}`) }))}
        testId="match-odds-market"
      />
      {failed ? (
        <Card>
          <ErrorState page={!m} error={failed.error} onRetry={() => void failed.refetch()} />
        </Card>
      ) : !infos || !m ? (
        <LoadingBlock className="h-56 rounded-xl" />
      ) : !env || !row ? (
        <EmptyState title={t("oddspage.noMarket")} />
      ) : view === "compare" ? (
        <>
          <ComparePanel id="match-odds-compare" row={row} env={env} sides={sides} />
          <BestOfEach env={env} row={row} />
        </>
      ) : (
        <MovementPanel id="match-odds-movement" row={row} env={env} sides={sides} />
      )}
    </div>
  );
}
