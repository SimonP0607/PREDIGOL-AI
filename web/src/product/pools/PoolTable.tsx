/** The table of a «polla» (UX-563): who goes ahead by the matches that ended, how the reader did in the last round, and their place to share. */
import { useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { PoolRow, PoolTable as Table } from "@/lib/api/v1/types_pools";
import { fmtInt } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { ordinal } from "@/product/shared/ordinal";
import { Card, ErrorState, SkeletonCards } from "@/product/shared/States";
import { inside, invitePath, poolName, roundName, rowName, shareText } from "./model";
import { NOTE, ShareButton } from "./pieces";
import { t } from "./text";

function Move({ move }: { move: PoolRow["move"] }) {
  if (move !== "up" && move !== "down") return null;
  const Icon = move === "up" ? ArrowUp : ArrowDown;
  return (
    <span className={move === "up" ? "text-primary" : "text-negative"}>
      <Icon aria-hidden className="h-4 w-4" strokeWidth={2.5} />
      <span className="sr-only">{t(`pools.table.${move}`)}</span>
    </span>
  );
}

function Row({ r, started }: { r: PoolRow; started: boolean }) {
  return (
    <tr
      className={cn("border-t border-border first:border-t-0", r.me && "bg-primary-soft")}
      data-testid="pool-row"
      data-who={r.me ? "me" : r.predigol ? "predigol" : "reader"}
    >
      <td className="numeric py-2.5 pl-4 align-middle text-sm text-muted-foreground">
        {started ? fmtInt(r.place) : ""}
      </td>
      <th scope="row" className="min-w-0 py-2.5 pr-2 text-left align-middle font-normal">
        <span
          className={cn(
            "block break-words text-sm font-semibold leading-snug [overflow-wrap:anywhere]",
            r.predigol && "text-gold-strong",
          )}
        >
          {rowName(r)}
        </span>
        {started ? (
          <span className={cn(NOTE, "block")}>{t("pools.table.exact", { count: r.exact })}</span>
        ) : null}
      </th>
      <td className="align-middle">
        <Move move={r.move} />
      </td>
      <td className="numeric py-2.5 pr-4 text-right align-middle font-display text-lg font-bold">
        {fmtInt(r.points)}
      </td>
    </tr>
  );
}

function Figure({ value, label }: { value: string; label: string }) {
  return (
    <div className="flex min-w-0 flex-col-reverse">
      <dt className={NOTE}>{label}</dt>
      <dd className="numeric font-display text-2xl font-bold">{value}</dd>
    </div>
  );
}

export function PoolTableView({ table }: { table: Table }) {
  const { pool, last } = table;
  const started = table.rounds > 0;
  const mine = table.me ?? table.rows.find((r) => r.me) ?? null;
  return (
    <div className="grid gap-3 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start lg:gap-x-6">
      <div className="min-w-0 space-y-3">
        {pool.state === "ended" && mine ? (
          <p className="text-sm font-semibold" data-testid="pool-ended">
            {mine.place === 1
              ? t("pools.ended.won")
              : t("pools.ended.place", { place: ordinal(mine.place), count: table.players })}
          </p>
        ) : started ? null : (
          <p className="text-sm text-muted-foreground" data-testid="pool-table-none">
            {t("pools.table.none")}
          </p>
        )}
        <Card as="div" className="overflow-hidden" data-testid="pool-table">
          <table className="w-full table-fixed border-collapse">
            <caption className="sr-only">
              {t("pools.table.label", { name: poolName(pool) })}
            </caption>
            <colgroup>
              <col className={!started ? "w-4" : table.players > 99 ? "w-16" : "w-12"} />
              <col />
              <col className="w-7" />
              <col className="w-16" />
            </colgroup>
            <thead className="sr-only">
              <tr>
                <th scope="col">{t("pools.table.place")}</th>
                <th scope="col">{t("pools.table.who")}</th>
                <th scope="col">{t("pools.table.up")}</th>
                <th scope="col">{t("pools.table.pointsHead")}</th>
              </tr>
            </thead>
            <tbody>
              {table.rows.map((r, i) => (
                <Row key={i} r={r} started={started} />
              ))}
              {table.me ? (
                <>
                  <tr aria-hidden>
                    <td colSpan={4} className="py-0.5 text-center text-muted-foreground">
                      ⋯
                    </td>
                  </tr>
                  <Row r={table.me} started={started} />
                </>
              ) : null}
            </tbody>
          </table>
        </Card>
      </div>
      <div className="min-w-0 space-y-3">
        {last ? (
          <Card as="section" className="px-4 py-3.5" data-testid="pool-last">
            <h2 className={NOTE}>
              {t("pools.table.last", { round: inside(roundName(last, pool)) })}
            </h2>
            <dl className="mt-1 grid grid-cols-3 gap-2 text-center">
              <Figure
                value={fmtInt(last.points)}
                label={t("pools.table.points", { count: last.points })}
              />
              <Figure
                value={fmtInt(last.exact)}
                label={t("pools.table.exacts", { count: last.exact })}
              />
              <Figure value={ordinal(last.place)} label={t("pools.table.ofRound")} />
            </dl>
          </Card>
        ) : null}
        {started && mine ? (
          <ShareButton
            text={shareText(pool, mine.place, table.players)}
            path={invitePath(table.code)}
            label={t("pools.table.share")}
            className="w-full"
          />
        ) : null}
        <p className={NOTE}>{t("pools.table.how")}</p>
      </div>
    </div>
  );
}

export function PoolTableTab({ id }: { id: string }) {
  const query = useQuery(live.poolTable(id));
  const table = query.data?.data;
  if (table) return <PoolTableView table={table} />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  return <SkeletonCards count={4} />;
}
