/**
 * What each team made of its shots, in Estadísticas once the match is under way (plan PM, block 10, lámina I01; PM-10-01; FE-005): how
 * many went on target and in, and from inside or outside the box. Behind `FBI_MATCH_SHOT_FUNNEL`, read in `/auth/me`; each piece is
 * drawn only when C-16 lets its block be (level B or better, when C-16 answers) and the match delivered every figure it needs: never an
 * empty card.
 *
 * UX-505: the balance of the match (PM-10-02) and the statistics by half (PM-10-03) were the same bars as «Estadísticas del partido» a
 * second and a third time, and are now in it (`MatchStats`); the strip of the score is in Análisis, «Cómo fue el partido».
 */
import { useMatchVizSwitches } from "@/lib/auth/AuthProvider";
import type { MatchCtx } from "../context";
import { blockAllows, useMatchBlocks } from "./coverage";
import { ShotFunnelCard, ShotZonesCard } from "./ShotFunnel";
import { shotFunnel, shotZones } from "./shots";

export function MatchVizSection({ ctx }: { ctx: MatchCtx }) {
  const switches = useMatchVizSwitches();
  const blocks = useMatchBlocks(ctx.fixtureId);
  const data = ctx.center.data;
  if (!switches.shotFunnel || !data) return null;
  if (data.statistics.status !== "ok" || blockAllows(blocks, "team_stats") === false) return null;
  const teams = { home: ctx.match.home, away: ctx.match.away };
  const lines = data.statistics.data;
  const events = data.events.status === "ok" ? data.events.data : null;
  const funnel = shotFunnel(lines, events, ctx.score);
  const zones = shotZones(lines);
  if (!funnel && !zones) return null;
  return (
    <div data-testid="match-viz" className="grid items-start gap-4 lg:grid-cols-2">
      {funnel ? <ShotFunnelCard funnel={funnel} teams={teams} /> : null}
      {zones ? (
        <ShotZonesCard
          zones={zones}
          teams={teams}
          shots={funnel ? { home: funnel.home.shots, away: funnel.away.shots } : undefined}
        />
      ) : null}
    </div>
  );
}
