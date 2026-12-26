/**
 * «Estadísticas del partido» once it is under way: the figures of the two sides, the eight a reader looks for first and the rest one tap
 * away; and, once it is over and where the competition brings them, those of each half (plan PM, PM-10-03; FE-010) with one choice at
 * the top. They were two cards with the same eight bars, one under the other (UX-505).
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3 } from "lucide-react";
import { Segmented } from "@/components/ui/segmented";
import { live } from "@/lib/api/v1/queries";
import type { PeriodKey } from "@/lib/api/v1/types_period_stats";
import { useMatchVizSwitches } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import type { MatchCtx } from "../context";
import { ageLevel, KEY_STATS, statRows } from "../model";
import { Block, CenterSection, FreshnessLabel, MoreButton, StatBars, TeamsLegend } from "../ui";
import { blockAllows, useMatchBlocks } from "./coverage";
import { halvesAddUp, periodRows, periodsWithRows } from "./periods";

const FIRST: ReadonlySet<string> = new Set([...KEY_STATS, "fouls", "redCards"]);

export function MatchStats({ ctx }: { ctx: MatchCtx }) {
  const { halves } = useMatchVizSwitches();
  const blocks = useMatchBlocks(ctx.fixtureId);
  const [all, setAll] = useState(false);
  const [picked, setPicked] = useState<PeriodKey>("total");
  const over = ctx.phase !== "live" && blockAllows(blocks, "team_stats") !== false;
  const q = useQuery({
    ...live.matchPeriodStats(ctx.fixtureId),
    retry: false,
    enabled: halves && over,
  });
  const parts = halves && over && q.data?.status === "ok" ? q.data.data : null;
  const periods = parts ? periodsWithRows(parts) : [];
  const chooses = periods.includes("1h") && periods.includes("2h");
  const period = chooses ? picked : "total";
  const { home, away } = ctx.match;
  const lines = ctx.center.data?.statistics.status === "ok" ? ctx.center.data.statistics.data : [];
  const at = lines[0]?.fetched_at ?? null;
  return (
    <Block
      title={t("match.stats.title")}
      icon={<BarChart3 />}
      right={
        at && ctx.phase === "live" ? <FreshnessLabel at={at} level={ageLevel(at, 3, 10)} /> : null
      }
    >
      <CenterSection center={ctx.center} pick={(c) => c.statistics}>
        {(data) => {
          const whole = statRows(data);
          const rows =
            period !== "total" && parts
              ? periodRows(parts, period)
              : all
                ? whole
                : whole.filter((r) => FIRST.has(r.key));
          return (
            <div className="space-y-4" data-testid="match-stats" data-period={period}>
              {chooses ? (
                <Segmented<PeriodKey>
                  value={period}
                  onChange={setPicked}
                  label={t("match.stats.title")}
                  testId="match-periods-switch"
                  full
                  className="max-w-md"
                  options={(["total", "1h", "2h"] as const).map((p) => ({
                    value: p,
                    label: t(`match.stats.period.${p}`),
                  }))}
                />
              ) : null}
              <TeamsLegend home={home} away={away} />
              <StatBars rows={rows} />
              {period !== "total" && parts && !halvesAddUp(parts) ? (
                <p
                  className="text-caption text-muted-foreground"
                  data-testid="match-periods-no-match"
                >
                  {t("match.stats.period.noMatch")}
                </p>
              ) : null}
              {period === "total" && whole.some((r) => !FIRST.has(r.key)) ? (
                <MoreButton
                  expanded={all}
                  onClick={() => setAll((v) => !v)}
                  testId="match-stats-all"
                >
                  {all ? t("match.stats.fewer") : t("match.stats.allOf", { count: whole.length })}
                </MoreButton>
              ) : null}
            </div>
          );
        }}
      </CenterSection>
    </Block>
  );
}
