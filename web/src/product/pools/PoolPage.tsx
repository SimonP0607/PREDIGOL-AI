/**
 * One «polla» (UX-563): the round to fill in, the table and the group. The reader's scores are the first thing: the page opens at the round
 * that asks for something, and the arrows go to the others.
 */
import { useState } from "react";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { toast } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PoolHead, PoolRound, PoolSheet } from "@/lib/api/v1/types_pools";
import { formatDate } from "@/lib/time";
import { useNamedTab } from "@/lib/useNamedTab";
import { useUrlTab } from "@/lib/useUrlTab";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { followed, inside, POOL_TABS, poolName, roundName, type PoolTab } from "./model";
import { Head, NOTE } from "./pieces";
import { PoolGroupTab } from "./PoolGroup";
import { PoolTableTab } from "./PoolTable";
import { ScoreCard } from "./ScoreCard";
import { t } from "./text";

/** «vie 5 feb – lun 8 feb», or the one day it has. */
function days(r: PoolRound): string {
  const [from, to] = [formatDate(r.starts_at), formatDate(r.ends_at)];
  return from === to ? from : `${from} – ${to}`;
}

function Rounds({ sheet, onGo }: { sheet: PoolSheet; onGo: (round: string) => void }) {
  const at = sheet.rounds.findIndex((r) => r.round === sheet.round);
  const now = sheet.rounds[at];
  if (!now) return null;
  const [before, after] = [sheet.rounds[at - 1], sheet.rounds[at + 1]];
  return (
    <div className="flex max-w-xl items-center justify-between gap-2" data-testid="pool-rounds">
      <Button
        variant="secondary"
        size="sm"
        className="w-11 px-0"
        aria-label={t("pools.rounds.previous")}
        disabled={!before}
        onClick={() => before && onGo(before.round)}
      >
        <ChevronLeft aria-hidden />
      </Button>
      <p className="min-w-0 text-center" aria-live="polite">
        <span className="block break-words text-sm font-semibold leading-snug">
          {roundName(now, sheet.pool)}
        </span>
        <span className={NOTE}>{days(now)}</span>
      </p>
      <Button
        variant="secondary"
        size="sm"
        className="w-11 px-0"
        aria-label={t("pools.rounds.next")}
        disabled={!after}
        onClick={() => after && onGo(after.round)}
      >
        <ChevronRight aria-hidden />
      </Button>
    </div>
  );
}

/** That it is over, on the parts that do not say where the reader ended (the table does). */
export function Over({ pool, tab }: { pool: PoolHead; tab: PoolTab }) {
  if (pool.state === "open" || (pool.state === "ended" && tab === "tabla")) return null;
  return (
    <p className="text-sm text-muted-foreground" data-testid="pool-over">
      {t(pool.state === "closed" ? "pools.ended.closed" : "pools.ended.over")}
    </p>
  );
}

export function PoolScores({
  sheet,
  onGo,
  onLate,
}: {
  sheet: PoolSheet;
  onGo: (round: string) => void;
  onLate: () => void;
}) {
  const { pool } = sheet;
  if (sheet.matches.length === 0)
    return (
      <Card as="div">
        <EmptyState title={t("pools.rounds.none.title")} body={t("pools.rounds.none.text")} />
      </Card>
    );
  const asks = sheet.matches.some((m) => m.state === "ahead");
  return (
    <div className="space-y-3">
      <Rounds sheet={sheet} onGo={onGo} />
      <div className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-3">
        {sheet.matches.map((m) => (
          <ScoreCard key={m.fixture_id} m={m} poolId={pool.id} onLate={onLate} />
        ))}
      </div>
      {asks ? (
        <>
          <Card
            as="div"
            className={pool.predigol ? "border-gold/40 px-4 py-3" : "px-4 py-3"}
            data-testid="pool-others"
          >
            {pool.predigol ? (
              <p className="text-sm font-semibold text-gold-strong">{t("pools.others.title")}</p>
            ) : null}
            <p className="text-sm text-foreground-soft">
              {t(pool.predigol ? "pools.others.with" : "pools.others.text")}
            </p>
          </Card>
          <p className={NOTE}>{t("pools.closes")}</p>
        </>
      ) : null}
    </div>
  );
}

export function PoolPage() {
  const { id } = useParams({ strict: false }) as { id: string };
  const [tab, setTab] = useUrlTab<PoolTab>(POOL_TABS, "marcadores");
  const [round, setRound] = useState<string | undefined>(undefined);
  const client = useQueryClient();
  const query = useQuery({ ...live.pool(id, round), placeholderData: keepPreviousData });
  const sheet = query.data?.data;
  const table = useQuery({ ...live.poolTable(id), enabled: tab === "tabla" }).data?.data;
  useNamedTab(sheet ? poolName(sheet.pool) : null);

  if (!sheet) {
    const gone = query.error instanceof LiveApiError && query.error.status === 404;
    return (
      <div className="space-y-4">
        <Head title={t("pools.title")} back={t("pools.back")} />
        {gone ? (
          <Card as="div">
            <EmptyState title={t("pools.invited.gone.title")} body={t("pools.invited.gone.text")} />
          </Card>
        ) : query.isError ? (
          <ErrorState error={query.error} onRetry={() => void query.refetch()} />
        ) : (
          <SkeletonCards count={4} />
        )}
      </div>
    );
  }
  const { pool } = sheet;
  const played = tab === "tabla" && !pool.round ? (table?.rounds ?? 0) : 0;
  const line = played
    ? `${followed(pool)} · ${inside(t("pools.rounds.played", { count: played }))}`
    : followed(pool);
  return (
    <div className="space-y-4" data-testid="pool-page">
      <Head title={poolName(pool)} line={line} back={t("pools.back")} />
      <Over pool={pool} tab={tab} />
      <Segmented
        value={tab}
        onChange={setTab}
        options={[
          { value: "marcadores", label: t("pools.tabs.scores") },
          { value: "tabla", label: t("pools.tabs.table") },
          { value: "grupo", label: t("pools.tabs.group") },
        ]}
        label={t("pools.tabs.label")}
        size="lg"
        full
        className="max-w-xl"
        testId="pool-tabs"
      />
      {tab === "tabla" ? (
        <PoolTableTab id={id} />
      ) : tab === "grupo" ? (
        <PoolGroupTab id={id} />
      ) : (
        <PoolScores
          sheet={sheet}
          onGo={setRound}
          onLate={() => {
            toast(t("pools.errors.match_started"));
            void client.invalidateQueries({ queryKey: ["v1", "pools", id] });
          }}
        />
      )}
    </div>
  );
}
