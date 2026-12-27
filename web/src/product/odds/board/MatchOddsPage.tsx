/**
 * Every price of one match at its own address (/odds/{id}; láminas C02 and C04, UX-514): the same as the sheet over the list - the markets,
 * what each bookmaker pays and how the prices have moved -, for a link and for the way in from the match.
 */
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { formatKickoff } from "@/lib/time";
import { CompetitionName, TeamName } from "@/components/football/Logos";
import { Card, ErrorState, LoadingBlock } from "@/product/shared/States";
import { t } from "../oddsText";
import { MatchOdds, type MatchTab, type OddsMatch } from "./MatchOdds";

export function MatchOddsPage({ fixtureId }: { fixtureId: number }) {
  const search = useSearch({ strict: false }) as { v?: string; m?: string };
  const navigate = useNavigate();
  const tab: MatchTab = search.v === "movement" ? "moves" : "odds";
  const market = search.m ?? null;
  const query = useQuery(live.matchView(String(fixtureId)));
  const m = query.data?.data.match;
  const set = (next: { tab?: MatchTab; market?: string | null }) => {
    const at = next.tab ?? tab;
    const on = next.market === undefined ? market : next.market;
    void navigate({
      to: "/odds/$fixtureId",
      params: { fixtureId: String(fixtureId) },
      search: { ...(at === "moves" ? { v: "movement" as const } : {}), ...(on ? { m: on } : {}) },
      replace: true,
      resetScroll: false,
      viewTransition: false,
    });
  };
  const match: OddsMatch | null = m
    ? {
        id: fixtureId,
        kickoff_at: m.kickoff_at,
        home: { id: m.home.id, name: m.home.name, logo_url: m.home.logo_url ?? null },
        away: { id: m.away.id, name: m.away.name, logo_url: m.away.logo_url ?? null },
      }
    : null;
  return (
    <div className="mx-auto w-full max-w-3xl space-y-5" data-testid="match-odds-page">
      <Link
        to="/odds"
        className="tap-y relative inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-foreground"
      >
        <ChevronLeft aria-hidden className="h-4 w-4" />
        {t("nav.odds")}
      </Link>
      {m && match ? (
        <>
          {/* the page's title for a screen reader: on the screen, the card below says it with its crests (UX-438) */}
          <h1 className="sr-only">
            {t("oddspage.sheet.title", { home: m.home.name, away: m.away.name })}
          </h1>
          <Link
            to="/matches/$fixtureId"
            params={{ fixtureId: String(fixtureId) }}
            className="card-surface flex flex-wrap items-center gap-3 rounded-card p-4 hover:border-border-strong"
            data-testid="match-odds-header"
          >
            <span className="min-w-0 flex-1 basis-36 space-y-1">
              <TeamName name={m.home.name} logo={m.home.logo_url} size={22} strong wrap />
              <TeamName name={m.away.name} logo={m.away.logo_url} size={22} strong wrap />
              <span className="block text-caption text-muted-foreground">
                <CompetitionName competition={m.competition} /> · {formatKickoff(m.kickoff_at)}
              </span>
            </span>
            <span className="inline-flex shrink-0 items-center gap-0.5 text-sm font-semibold text-primary">
              {t("oddspage.seeMatch")}
              <ChevronRight aria-hidden className="h-4 w-4" />
            </span>
          </Link>
          <MatchOdds
            match={match}
            market={market}
            tab={tab}
            onTab={(next) => set({ tab: next })}
            onMarket={(next) => set({ market: next })}
          />
        </>
      ) : query.isError ? (
        <Card>
          <ErrorState page error={query.error} onRetry={() => void query.refetch()} />
        </Card>
      ) : (
        <>
          <LoadingBlock className="h-24 rounded-card" />
          <LoadingBlock className="h-56 rounded-card" />
        </>
      )}
    </div>
  );
}
