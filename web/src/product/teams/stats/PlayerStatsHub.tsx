/**
 * The advanced statistics of a player by position (plan EA, EA-103; maqueta V2·2): the template of his position - rates per 90 on
 * the distribution of the league's players of that position, with his percentile - his last five appearances metric by metric and his
 * minutes of the last ten. History and rates, never a probability: the player engine stays out of a reader's page (UX-156).
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { LiveApiError } from "@/lib/api/v1/client";
import { present } from "@/lib/api/v1/types_intelligence";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import { READER_REVIEW } from "@/components/analytics/readerReview";
import { ChipChoice } from "@/components/analytics/stats/ChartCard";
import {
  lastFiveReading,
  minutesReading,
  playerReading,
} from "@/components/analytics/stats/howToRead";
import { t as r } from "@/components/analytics/stats/readText";
import { DistributionRow } from "@/components/analytics/stats/PositionDistribution";
import { LastFive, MinutesBars } from "@/components/analytics/stats/SmallCharts";
import { banded, figName } from "@/components/analytics/stats/format";
import { StatsFooter } from "./TeamStatsHub";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { PlayerExtras } from "./PlayerExtras";
import { useOfWomen } from "@/product/shared/Women";

export function PlayerStatsHub({
  playerId,
  view = "rank",
}: {
  playerId: string;
  /** The part on screen on a phone and a tablet, where they go one at a time (UX-511); at the desk, both. */
  view?: "rank" | "last" | null;
}) {
  const q = useQuery(live.playerStats(playerId));
  const her = useOfWomen();
  const { playerExtras } = usePmReaderSwitches();
  const [metric, setMetric] = useState<string | null>(null);
  if (q.isPending) return <SkeletonCards count={2} />;
  if (q.isError)
    return (
      <Card className="p-4">
        {q.error instanceof LiveApiError && q.error.status === 404 ? (
          <EmptyState title={her(t("stats.nonePlayer"))} />
        ) : (
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        )}
      </Card>
    );
  const entity = q.data.data.entities[0];
  const body = entity ? present(entity.player) : null;
  if (!entity || !body)
    return (
      <Card className="p-4">
        <EmptyState title={her(t("stats.nonePlayer"))} />
      </Card>
    );
  const position = present(body.position);
  const stripKeys = body.last5[0]?.values.map((v) => v.key) ?? [];
  const chosen = metric && stripKeys.includes(metric) ? metric : (stripKeys[0] ?? null);
  const posName = position ? her(t(`stats.position.${position}`)).toLowerCase() : "—";
  const name = body.player.name;
  const placed = banded(body.figures);
  const common = { evidence: "E1", review: READER_REVIEW } as const;
  return (
    <div
      className={cn("grid items-start gap-4 lg:grid-cols-2", view === null && "max-lg:hidden")}
      data-testid="player-stats-hub"
    >
      <EvidenceChart
        {...common}
        title={r("readchart.player.title")}
        axes={placed.length > 0 ? r("readchart.player.axis") : undefined}
        reading={playerReading(body, posName)}
        className={view === "rank" ? undefined : "max-lg:hidden"}
        testId="player-distribution"
      >
        {placed.length > 0 ? (
          <div className="space-y-3">
            {placed.map((f) => (
              <DistributionRow
                key={f.key}
                players={[{ name, figure: f, color: "var(--color-primary)" }]}
              />
            ))}
          </div>
        ) : null}
      </EvidenceChart>
      <div className={cn("flex min-w-0 flex-col gap-4", view !== "last" && "max-lg:hidden")}>
        {chosen ? (
          <EvidenceChart
            {...common}
            title={r("readchart.last5.title")}
            axes={r("readchart.last5.axis")}
            reading={lastFiveReading(name, body.last5, chosen)}
            testId="player-last5"
          >
            {/* the figures over the bars sat against the buttons of the last row (UX-642) */}
            <div className="space-y-4">
              <ChipChoice
                value={chosen}
                onChange={setMetric}
                label={t("stats.last5")}
                options={stripKeys.map((k) => ({ value: k, label: figName(k) }))}
              />
              <LastFive strip={body.last5} metric={chosen} />
            </div>
          </EvidenceChart>
        ) : null}
        {body.recent_minutes.length > 0 ? (
          <EvidenceChart
            {...common}
            title={r("readchart.minutes.title")}
            axes={r("readchart.minutes.axis")}
            reading={minutesReading(body)}
            testId="player-minutes"
          >
            <MinutesBars items={body.recent_minutes} />
          </EvidenceChart>
        ) : null}
        <StatsFooter entity={entity} />
      </div>
      {/* plan PM, PM-08-06 (UX-180): the goalkeeper's and every player's new data, behind FBI_PLAYER_PROFILE_EXTRAS */}
      {playerExtras ? (
        <div className={cn("lg:col-span-2", view !== "rank" && "max-lg:hidden")}>
          <PlayerExtras entity={entity} body={body} />
        </div>
      ) : null}
    </div>
  );
}
