/** Every team figure we have for the match side by side, and the best-rated players. */
import { useState } from "react";
import { Star, Trophy } from "lucide-react";
import { t, translateOr } from "@/lib/i18n";
import { toNumber } from "@/lib/i18n/format";
import type { PlayerLine } from "@/lib/api/v1/types_center";
import { PlayerPhoto, TeamLogo } from "@/components/football/Logos";
import { NOT_BEGUN } from "@/product/shared/leagueTable";
import { tableLabel } from "@/product/shared/rounds";
import type { MatchCtx } from "./context";
import { notPlayed, ratedPlayers, seasonRows } from "./model";
import { CalendarBlock } from "./CalendarBlock";
import { FormBlock, H2HBlock, StandingsBlock } from "./ContextBlocks";
import { OrderedColumns } from "./layouts";
import { ProfileBlock } from "./ProfileBlock";
import { RefereeBlock } from "./RefereeBlock";
import { PreviewStats } from "./stats/PreviewStats";
import { RecentResults } from "./stats/RecentResults";
import { MatchStats } from "./stats/MatchStats";
import { MatchVizSection } from "./stats/MatchVizSection";
import { useMatchVizSwitches, useStatsSwitches } from "@/lib/auth/AuthProvider";
import { blockAllows, broughtBy, useMatchBlocks } from "./stats/coverage";
import { CoverageStats } from "./stats/CoverageStats";
import { captionLabels } from "./tableLabel";
import {
  Block,
  CenterSection,
  MoreButton,
  PlayerName,
  RatingBadge,
  SectionNote,
  StatBars,
  TeamsLegend,
} from "./ui";

function PlayerFacts({ p }: { p: PlayerLine }) {
  const facts = [
    p.position_played
      ? translateOr(`match.lineups.position.${p.position_played}`, p.position_played)
      : null,
    p.minutes !== null ? t("match.players.minutes", { count: p.minutes }) : null,
    p.goals ? t("match.players.goals", { count: p.goals }) : null,
    p.assists ? t("match.players.assists", { count: p.assists }) : null,
    p.saves ? t("match.players.saves", { count: p.saves }) : null,
    p.key_passes ? t("match.players.keyPasses", { count: p.key_passes }) : null,
  ].filter((x): x is string => x !== null);
  return <span>{facts.join(" · ")}</span>;
}

function TopPlayers({ ctx, players }: { ctx: MatchCtx; players: PlayerLine[] }) {
  const [all, setAll] = useState(false);
  const rated = ratedPlayers(players);
  if (rated.length === 0) return <SectionNote>{t("match.players.none")}</SectionNote>;
  const shown = all ? rated : rated.slice(0, 5);
  return (
    <div>
      <ol className="divide-y divide-border/60">
        {shown.map((p, i) => {
          const team = p.side === "home" ? ctx.match.home : ctx.match.away;
          const rating = toNumber(p.rating) ?? 0;
          return (
            <li key={p.provider_player_id} className="flex items-center gap-3 py-2">
              <span className="numeric w-4 shrink-0 text-right text-caption text-subtle-foreground">
                {i + 1}
              </span>
              <span className="relative shrink-0">
                <PlayerPhoto src={p.photo_url} name={p.name ?? "?"} size={30} />
                <TeamLogo
                  src={team.logo_url}
                  name={team.name}
                  size={14}
                  className="absolute -bottom-1 -right-1"
                />
              </span>
              <div className="min-w-0 flex-1">
                <PlayerName
                  name={p.name}
                  id={p.player_id}
                  admin={ctx.showAdmin}
                  className="tap-y relative block break-words text-sm font-medium leading-snug"
                />
                <div className="text-caption leading-snug text-muted-foreground">
                  <PlayerFacts p={p} />
                </div>
              </div>
              {i === 0 ? <span className="sr-only">{t("match.players.best")}</span> : null}
              <RatingBadge value={rating} top={i === 0} />
            </li>
          );
        })}
      </ol>
      {rated.length > 5 ? (
        <MoreButton expanded={all} onClick={() => setAll((v) => !v)} className="mt-1">
          {all ? t("match.players.showLess") : t("match.players.showAll", { count: rated.length })}
        </MoreButton>
      ) : null}
    </div>
  );
}

function TopPlayersBlock({ ctx }: { ctx: MatchCtx }) {
  return (
    <Block title={t("match.players.title")} icon={<Star />}>
      <CenterSection center={ctx.center} pick={(c) => c.players}>
        {(players) => <TopPlayers ctx={ctx} players={players} />}
      </CenterSection>
    </Block>
  );
}

/**
 * Before kick-off (REVIEW PREDIGOL, point 5; plan UX, AP-P05; sheet P05; UX-505), in the order a reader reads them: how the two teams come
 * in, their last results one by line, how they did against each other, the season from the league table, how long they rested and what
 * they play next, the referee, and last the cross of the two in charts (FBI_STATS_V2). At the desk, in two columns. A block without data
 * is not drawn by its own component, and each one has its name (`data-block`), so that a line of the Resumen can bring it into sight.
 */
function PreMatchStats({ ctx }: { ctx: MatchCtx }) {
  const { home, away } = ctx.match;
  const { stats: statsV2 } = useStatsSwitches();
  const begun = ctx.center.data?.standings.code !== NOT_BEGUN;
  const season = begun ? (
    <Block title={t("match.stats.season")} icon={<Trophy />}>
      <CenterSection center={ctx.center} pick={(c) => c.standings}>
        {(rows) => {
          const h = rows.find((r) => r.side === "home");
          const a = rows.find((r) => r.side === "away");
          const bars = seasonRows(h, a);
          if (bars.length === 0) return <SectionNote />;
          return (
            <div className="space-y-4">
              <TeamsLegend home={home} away={away} />
              {h?.table || a?.table ? (
                <p className="-mt-2 text-caption text-subtle-foreground">
                  {t("match.standings.tableOf", {
                    table: captionLabels(rows, ctx.match.competition.name)
                      .map(tableLabel)
                      .join(" · "),
                  })}
                </p>
              ) : null}
              <p className="numeric -mt-2 flex justify-between text-caption text-muted-foreground">
                <span>{h ? t("match.stats.position", { rank: h.rank }) : ""}</span>
                <span>{a ? t("match.stats.position", { rank: a.rank }) : ""}</span>
              </p>
              <StatBars rows={bars} />
            </div>
          );
        }}
      </CenterSection>
    </Block>
  ) : null;
  return (
    <div className="space-y-4" data-testid="stats-prematch">
      <OrderedColumns
        testId="stats-columns"
        main={[
          { key: "profile", node: <ProfileBlock ctx={ctx} />, order: 1 },
          { key: "season", node: season, order: 4 },
          { key: "rest", node: <CalendarBlock ctx={ctx} />, order: 5 },
        ]}
        side={[
          { key: "results", node: <RecentResults ctx={ctx} />, order: 2 },
          { key: "h2h", node: <H2HBlock ctx={ctx} />, order: 3 },
          { key: "referee", node: <RefereeBlock ctx={ctx} />, order: 6 },
        ]}
      />
      {statsV2 ? <PreviewStats fixtureId={ctx.fixtureId} /> : null}
    </div>
  );
}

export function StatsTab({ ctx }: { ctx: MatchCtx }) {
  // plan PM, PM-14-02 (lámina I04): with FBI_MATCH_COVERAGE on and C-16 answering, a competition without team statistics at B gets
  // what it does deliver instead of an empty card, and the best players only where the player statistics are at B - less in a match that
  // did bring them: what is there is shown, whatever its competition grades (UX-646)
  const { coverage } = useMatchVizSwitches();
  const blocks = useMatchBlocks(ctx.fixtureId);
  if (ctx.phase === "scheduled" || notPlayed(ctx.phase)) {
    return <PreMatchStats ctx={ctx} />;
  }
  const brought = broughtBy(ctx.center.data);
  if (
    coverage &&
    blocks &&
    blockAllows(blocks, "team_stats") === false &&
    !brought.has("team_stats")
  ) {
    return (
      <div className="space-y-4">
        <MatchVizSection ctx={ctx} />
        <CoverageStats ctx={ctx} blocks={blocks} />
      </div>
    );
  }
  const players =
    brought.has("player_stats") || !(coverage && blockAllows(blocks, "player_stats") === false);
  return (
    <div className="space-y-4">
      {/* what a reader comes for first (UX-505): the match's figures and who was the best; the charts of the shots, after */}
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <MatchStats ctx={ctx} />
        {/* where nobody rates the players, how the two teams come and the table: what the tab of such a competition has always had */}
        {players ? (
          <TopPlayersBlock ctx={ctx} />
        ) : (
          <div className="space-y-4">
            <FormBlock ctx={ctx} />
            <StandingsBlock ctx={ctx} />
          </div>
        )}
      </div>
      {/* plan PM, block 10 (lámina I01): behind its own switch - off, nothing is drawn here */}
      <MatchVizSection ctx={ctx} />
    </div>
  );
}
