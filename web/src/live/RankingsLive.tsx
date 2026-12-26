/**
 * Rankings, live: the Elo ratings the models actually read, from the stored
 * rating history. A rating built from fewer than ten matches is marked
 * provisional - it is still mostly the starting value every newcomer gets.
 */
import { t } from "./texts/research";
import { useState } from "react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Panel } from "@/components/primitives/Panel";
import { TableShell, THead, TH, TRow, TD, TableSkeleton } from "@/components/primitives/DataTable";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { Numeric } from "@/components/primitives/Indicators";
import { SelectFilter } from "@/components/system/Filters";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { FailedOrSkeleton, ApiErrorNotice, SectionView } from "@/components/system/LiveState";
import { live } from "@/lib/api/v1/queries";
import type { RatingPool } from "@/lib/api/v1/types";
import { int } from "@/lib/format";
import { countryLabel } from "@/product/matches/country";
import { utcDate, utcDateTime } from "./format";

export function RankingsLive() {
  const comps = useLiveQuery(live.competitions);
  const options = (comps.data?.data ?? []).filter((c) => c.fixtures > 0);
  // By id: several competitions share a name ("Premier League", "Super Cup").
  const choices = [
    { value: "all", label: t("research.rankings.allCompetitions") },
    ...[...options]
      .sort((a, b) => a.name.localeCompare(b.name))
      .map((c) => {
        const country = countryLabel(c.country, c.country_code);
        return { value: String(c.id), label: `${c.name}${country ? ` (${country})` : ""}` };
      }),
  ];
  const [scope, setScope] = useState("all");
  const [pool, setPool] = useState<RatingPool>("men");
  const selected = options.find((c) => String(c.id) === scope);
  const q = useLiveQuery(live.rankings(selected?.id, pool));
  // Senior men, women and youth sides never play each other: their ratings are not one list.
  const pools = (["men", "women", "youth", "all"] as const).map((p) => ({
    value: p,
    label: t(`research.rankings.pools.${p}`),
  }));
  const d = q.data;
  return (
    <div className="space-y-4">
      <PageHeader
        title={t("admin.pages.rankings.title")}
        description={t("admin.pages.rankings.description")}
      />
      {q.isError && d ? (
        <ApiErrorNotice error={q.error} onRetry={() => void q.refetch()} retrying={q.isFetching} />
      ) : null}
      <div className="flex max-w-2xl flex-wrap gap-3">
        <div className="min-w-[12rem]">
          <SelectFilter
            label={t("research.rankings.pool")}
            value={pool}
            options={pools}
            onChange={(v) => setPool(v as RatingPool)}
          />
        </div>
        <div className="min-w-[16rem] flex-1">
          <SelectFilter
            label={t("research.common.competition")}
            value={scope}
            options={choices}
            onChange={setScope}
          />
        </div>
      </div>
      <p className="text-caption text-subtle-foreground">{t("research.rankings.poolNote")}</p>
      <Panel
        title="Elo"
        subtitle={
          d?.data
            ? t("research.rankings.subtitle", {
                parameters: d.data.parameters,
                version: d.data.elo_version,
                when: utcDateTime(d.data.computed_at),
              })
            : "World Football Elo"
        }
        bodyClassName=""
      >
        {!d ? (
          <FailedOrSkeleton
            isError={q.isError}
            error={q.error}
            onRetry={() => void q.refetch()}
            retrying={q.isFetching}
            skeleton={<TableSkeleton rows={8} cols={6} />}
          />
        ) : (
          <SectionView section={{ status: d.status, data: d.data, reason: d.reason }}>
            {(r) =>
              r ? (
                <TableShell>
                  <THead>
                    <TH align="right">#</TH>
                    <TH>{t("research.rankings.team")}</TH>
                    <TH align="right">{t("research.rankings.rating")}</TH>
                    <TH align="right">{t("research.rankings.last5")}</TH>
                    <TH align="right">{t("research.rankings.ratedMatches")}</TH>
                    <TH>{t("research.rankings.lastMatch")}</TH>
                  </THead>
                  <tbody>
                    {r.rows.map((row) => (
                      <TRow key={row.team_id}>
                        <TD align="right">
                          <Numeric muted>{row.rank}</Numeric>
                        </TD>
                        <TD>
                          <div className="flex items-center gap-2 text-sm">
                            {row.team}
                            {row.provisional ? (
                              <StatusBadge tone="warning">
                                {t("research.rankings.provisional")}
                              </StatusBadge>
                            ) : null}
                          </div>
                        </TD>
                        <TD align="right">
                          <Numeric>{row.rating.toFixed(0)}</Numeric>
                        </TD>
                        <TD align="right">
                          {row.change_last5 === null ? (
                            <span
                              className="text-subtle-foreground"
                              title={t("research.rankings.fewMatches")}
                            >
                              —
                            </span>
                          ) : (
                            <span
                              className={
                                row.change_last5 >= 0
                                  ? "numeric text-positive"
                                  : "numeric text-negative"
                              }
                            >
                              {row.change_last5 >= 0 ? "+" : "−"}
                              {Math.abs(row.change_last5).toFixed(0)}
                            </span>
                          )}
                        </TD>
                        <TD align="right">
                          <Numeric muted>{int(row.matches)}</Numeric>
                        </TD>
                        <TD>
                          <span className="numeric text-xs">{utcDate(row.last_match_at)}</span>
                          <div className="text-caption text-subtle-foreground">
                            {row.last_competition}
                          </div>
                        </TD>
                      </TRow>
                    ))}
                  </tbody>
                </TableShell>
              ) : null
            }
          </SectionView>
        )}
      </Panel>
    </div>
  );
}
