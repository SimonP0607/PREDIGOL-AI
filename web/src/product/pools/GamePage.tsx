/** A match of a «polla» that started (UX-563), one by one: what each one said, what it was worth and what the group said the most. */
import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "@tanstack/react-router";
import { buttonVariants } from "@/components/ui/button";
import { live } from "@/lib/api/v1/queries";
import type { PoolGame, PoolSaid } from "@/lib/api/v1/types_pools";
import { fmtInt } from "@/lib/i18n/format";
import { useNamedTab } from "@/lib/useNamedTab";
import { cn } from "@/lib/utils";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { isCode, poolName, rowName, scoreText, splitOf } from "./model";
import { Head, NOTE } from "./pieces";
import { t } from "./text";

function Row({ r }: { r: PoolSaid }) {
  return (
    <tr
      className={cn("border-t border-border first:border-t-0", r.me && "bg-primary-soft")}
      data-testid="pool-said"
    >
      <th
        scope="row"
        className={cn(
          "min-w-0 break-words py-3 pl-4 pr-2 text-left text-sm font-semibold [overflow-wrap:anywhere]",
          r.predigol && "text-gold-strong",
        )}
      >
        {rowName(r)}
      </th>
      <td
        className={cn(
          "whitespace-nowrap py-3 text-center",
          r.said ? "numeric font-display text-base font-bold" : NOTE,
        )}
      >
        {r.said ? scoreText(r.said) : t("pools.game.none")}
      </td>
      <td
        className={cn(
          "numeric py-3 pr-4 text-right font-display text-base font-bold",
          r.points === null || r.points === 0
            ? "text-muted-foreground"
            : r.points > 1 && "text-primary",
        )}
      >
        {r.points === null ? "" : r.points > 0 ? t("pools.score.points", { count: r.points }) : "0"}
      </td>
    </tr>
  );
}

export function GameView({ game }: { game: PoolGame }) {
  const split = splitOf(game);
  const total = split?.reduce((sum, x) => sum + x.count, 0) ?? 0;
  return (
    <div className="grid gap-3 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start lg:gap-x-6">
      <Card as="div" className="overflow-hidden" data-testid="pool-game">
        <table className="w-full table-fixed border-collapse">
          <colgroup>
            <col />
            <col className="w-24" />
            <col className="w-16" />
          </colgroup>
          <thead className="sr-only">
            <tr>
              <th scope="col">{t("pools.table.who")}</th>
              <th scope="col">{t("pools.tabs.scores")}</th>
              <th scope="col">{t("pools.table.pointsHead")}</th>
            </tr>
          </thead>
          <tbody>
            {game.rows.map((r, i) => (
              <Row key={i} r={r} />
            ))}
          </tbody>
        </table>
      </Card>
      <div className="min-w-0 space-y-3">
        {split ? (
          <Card as="section" className="px-4 py-3.5" data-testid="pool-split">
            <h2 className={NOTE}>{t("pools.game.split")}</h2>
            <ul className="mt-2 space-y-2">
              {split.map((x) => (
                <li key={x.key} className="grid grid-cols-[1fr_auto] gap-x-3 text-sm">
                  <span className="min-w-0 break-words font-semibold">{x.label}</span>
                  <span className="numeric font-display font-bold">{fmtInt(x.count)}</span>
                  <span
                    aria-hidden
                    className="col-span-2 mt-1 h-1.5 overflow-hidden rounded-full bg-border"
                  >
                    <span
                      className={cn(
                        "block h-full rounded-full",
                        x.count === Math.max(...split.map((s) => s.count))
                          ? "bg-primary"
                          : "bg-border-strong",
                      )}
                      style={{ width: `${Math.round((100 * x.count) / total)}%` }}
                    />
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        ) : null}
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(game.match.fixture_id) }}
          className={cn(buttonVariants({ variant: "secondary" }), "w-full")}
        >
          {t("pools.game.page")}
        </Link>
      </div>
    </div>
  );
}

function title(g: PoolGame): string {
  const { home, away, score } = g.match;
  return score
    ? `${home.name} ${score.home} – ${score.away} ${away.name}`
    : `${home.name} – ${away.name}`;
}

export function GamePage() {
  const { id, fixtureId } = useParams({ strict: false }) as { id: string; fixtureId: string };
  const query = useQuery(live.poolGame(id, fixtureId));
  const game = query.data?.data;
  useNamedTab(game ? `${game.match.home.name} – ${game.match.away.name}` : null);
  return (
    <div className="space-y-4" data-testid="pool-game-page">
      <Head
        title={game ? title(game) : t("pools.title")}
        line={
          game
            ? t(game.match.state === "finished" ? "pools.game.finished" : "pools.game.live")
            : undefined
        }
        back={game ? poolName(game.pool) : t("pools.back")}
        to={`/polla/${id}`}
      />
      {game ? (
        <GameView game={game} />
      ) : isCode(query.error, "match_not_started") ? (
        <Card as="div">
          <EmptyState title={t("pools.game.notYet.title")} body={t("pools.game.notYet.text")} />
        </Card>
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <SkeletonCards count={4} />
      )}
    </div>
  );
}
