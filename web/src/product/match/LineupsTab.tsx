/** Formations on a pitch, then each side's starting XI and substitutes. */
import { useState } from "react";
import { Shirt } from "lucide-react";
import { cn } from "@/lib/utils";
import { t, translateOr } from "@/lib/i18n";
import { toNumber } from "@/lib/i18n/format";
import type { LineupPlayer, PlayerLine, Side, TeamLineup } from "@/lib/api/v1/types_center";
import type { TeamRef } from "@/lib/api/v1/types";
import { PlayerPhoto, TeamName } from "@/components/football/Logos";
import { sectionCodeText } from "@/components/system/sectionCode";
import { Card, EmptyState } from "@/product/shared/States";
import type { MatchCtx } from "./context";
import { AbsencesBlock } from "./ContextBlocks";
import { PressAbsences } from "@/product/news/PressAbsences";
import { marksByPlayer, type PlayerMarks } from "./marks";
import { bench, inPlay, pitchSpots, starters } from "./model";
import { momentsByPlayer } from "./playerCard";
import { useMatchVizSwitches } from "@/lib/auth/AuthProvider";
import { LineupLayers } from "./LineupLayers";
import { layerFigures, layersReady } from "./layers";
import { Pitch, type CardOf } from "./Pitch";
import { blockAllows, useMatchBlocks } from "./stats/coverage";
import { PlayerSummary, type PlayerCardProps } from "./PlayerSummary";
import { Segmented } from "@/components/ui/segmented";
import { BallIcon, Block, CardIcon, CenterSection, Fold, RatingBadge } from "./ui";
import { plainName } from "@/lib/plainName";

function position(code: string | null): string {
  return code ? translateOr(`match.lineups.position.${code}`, code) : "—";
}

// ── Lists ───────────────────────────────────────────────────────────────────

function Marks({ m }: { m: PlayerMarks | undefined }) {
  if (!m) return null;
  return (
    <span className="flex shrink-0 items-center gap-1 text-caption">
      {Array.from({ length: m.goals }, (_, i) => (
        <BallIcon key={`g${i}`} className="h-3.5 w-3.5 text-primary" />
      ))}
      {Array.from({ length: m.ownGoals }, (_, i) => (
        <BallIcon key={`o${i}`} className="h-3.5 w-3.5 text-negative" />
      ))}
      {m.yellow && !m.red ? <CardIcon tone="yellow" className="h-3 w-2" /> : null}
      {m.red ? (
        <CardIcon tone={m.yellow ? "second" : "red"} className={m.yellow ? "" : "h-3 w-2"} />
      ) : null}
      {m.subIn ? (
        <span className="numeric text-positive" title={t("match.events.subIn")}>
          ↑{m.subIn}
        </span>
      ) : null}
      {m.subOut ? (
        <span className="numeric text-negative" title={t("match.events.subOut")}>
          ↓{m.subOut}
        </span>
      ) : null}
      {m.goals || m.ownGoals || m.yellow || m.red || m.subIn || m.subOut ? (
        <span className="sr-only">
          {[
            m.goals ? t("match.players.goals", { count: m.goals }) : "",
            m.ownGoals ? t("match.events.ownGoal") : "",
            m.yellow && !m.red ? t("match.events.yellow") : "",
            m.red ? t("match.events.red") : "",
            m.subIn ? `${t("match.events.subIn")} ${m.subIn}` : "",
            m.subOut ? `${t("match.events.subOut")} ${m.subOut}` : "",
          ]
            .filter(Boolean)
            .join(", ")}
        </span>
      ) : null}
    </span>
  );
}

function PlayerRows({
  players,
  marks,
  ratings,
  card,
}: {
  players: LineupPlayer[];
  marks: Map<number, PlayerMarks>;
  ratings: Map<number, number>;
  card: (p: LineupPlayer) => PlayerCardProps;
}) {
  return (
    <ul className="divide-y divide-border/50">
      {players.map((p) => {
        const rating = ratings.get(p.provider_player_id) ?? null;
        return (
          <li
            key={p.provider_player_id}
            className="flex min-h-9 items-center gap-2.5 py-1.5 text-sm max-[339px]:gap-1.5 pointer-coarse:min-h-[2.8125rem] pointer-coarse:py-0"
          >
            <span className="numeric w-6 shrink-0 text-right text-xs text-subtle-foreground">
              {p.number ?? "—"}
            </span>
            {/* under 340 px the name needs the face's room, as in the squad (UX-430) */}
            <PlayerPhoto
              src={p.photo_url}
              name={plainName(p.name) ?? "?"}
              size={22}
              className="max-[339px]:hidden"
            />
            <PlayerSummary
              {...card(p)}
              // Touch: the whole row's height answers (44 px); the name wraps inside, never cut.
              className="flex min-w-0 flex-1 items-center self-stretch pointer-coarse:min-w-11"
            >
              <span className="block min-w-0 break-words leading-snug">
                {plainName(p.name) ?? t("match.events.unknownPlayer")}
              </span>
            </PlayerSummary>
            <Marks m={p.player_id !== null ? marks.get(p.player_id) : undefined} />
            {rating !== null ? (
              <RatingBadge value={rating} className="min-w-[2.2rem] text-micro" />
            ) : null}
            <span className="w-9 shrink-0 text-right text-caption font-medium text-muted-foreground">
              {position(p.position)}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function TeamSheet({
  lineup,
  team,
  side,
  marks,
  ratings,
  card,
}: {
  lineup: TeamLineup | undefined;
  team: TeamRef;
  side: Side;
  marks: Map<number, PlayerMarks>;
  ratings: Map<number, number>;
  card: (p: LineupPlayer) => PlayerCardProps;
}) {
  const xi = lineup ? starters(lineup) : [];
  const subs = lineup ? bench(lineup) : [];
  return (
    <Block
      title={<TeamName name={team.name} logo={team.logo_url} size={22} strong wrap />}
      right={
        lineup?.formation ? (
          <span
            className={cn(
              "numeric rounded-md border px-1.5 py-0.5 text-xs font-semibold",
              side === "home"
                ? "border-primary/40 bg-primary/10 text-primary"
                : "border-info/40 bg-info-soft text-info",
            )}
          >
            {lineup.formation}
          </span>
        ) : null
      }
    >
      {!lineup ? (
        <p className="text-sm text-muted-foreground">{t("match.lineups.unavailable")}</p>
      ) : (
        <div className="space-y-3">
          {lineup.coach ? (
            <p
              className="flex items-center gap-2 text-caption text-muted-foreground"
              data-testid="lineup-coach"
            >
              <PlayerPhoto src={lineup.coach_photo_url} name={lineup.coach} size={22} />
              {t("match.lineups.coach", { name: lineup.coach })}
            </p>
          ) : null}
          <div>
            <h3 className="mb-0.5 text-label text-subtle-foreground">
              {t("match.lineups.starters", { count: xi.length })}
            </h3>
            <PlayerRows players={xi} marks={marks} ratings={ratings} card={card} />
          </div>
          <div>
            <h3 className="mb-0.5 text-label text-subtle-foreground">
              {t("match.lineups.bench", { count: subs.length })}
            </h3>
            {subs.length ? (
              <PlayerRows players={subs} marks={marks} ratings={ratings} card={card} />
            ) : (
              <p className="py-1.5 text-xs text-muted-foreground">{t("match.lineups.noBench")}</p>
            )}
          </div>
        </div>
      )}
    </Block>
  );
}

function ratingMap(players: PlayerLine[]): Map<number, number> {
  const out = new Map<number, number>();
  for (const p of players) {
    const r = toNumber(p.rating);
    if (r !== null && r > 0 && (p.minutes ?? 0) > 0) out.set(p.provider_player_id, r);
  }
  return out;
}

export function LineupsTab({ ctx }: { ctx: MatchCtx }) {
  const { match: m, center } = ctx;
  // on a phone, one team's list at a time: the two, one under the other, were forty lines (UX-505)
  const [side, setSide] = useState<Side>("home");
  const c = center.data;
  // a kick of the shoot-out is no goal of the match (UX-398): a player took it, he did not score in the game
  const events = c?.events.status === "ok" ? inPlay(c.events.data) : [];
  const players = c?.players.status === "ok" ? c.players.data : [];
  const hasAbsences = c?.absences.status === "ok" && c.absences.data.length > 0;
  // plan PM, PM-10-04 (lámina I02): the data layers, behind FBI_LINEUP_LAYERS and player statistics of level B or better
  const { lineupLayers } = useMatchVizSwitches();
  const blocks = useMatchBlocks(ctx.fixtureId);
  const layersAllowed = lineupLayers && blockAllows(blocks, "player_stats") !== false;

  return (
    <div className="space-y-4">
      {/* the two pieces a line of the Resumen leads to have their name, as in Estadísticas (`goTo`) */}
      <div data-block="lineups" className="min-w-0 scroll-mt-32">
        <CenterSection
          center={center}
          pick={(x) => x.lineups}
          skeleton={<div className="h-96 animate-pulse rounded-xl bg-muted/70" aria-hidden />}
          empty={(_, code) => (
            <Card>
              <EmptyState
                icon={<Shirt aria-hidden className="h-6 w-6" />}
                title={t("match.lineups.unavailable")}
                // The API says why for this moment: "about an hour before" is wrong 13 minutes before (REVIEW pt 7).
                body={sectionCodeText(code) ?? undefined}
              />
            </Card>
          )}
        >
          {(lineups) => {
            const home = lineups.find((l) => l.side === "home");
            const away = lineups.find((l) => l.side === "away");
            const marks = marksByPlayer(events);
            const ratings = ratingMap(players);
            const lines = new Map(players.map((pl) => [pl.provider_player_id, pl]));
            const moments = momentsByPlayer(events);
            const teamOf = { home: m.home, away: m.away };
            // lámina J05: the same card from his name in the list and from his marker on the pitch
            const cardFor = (p: LineupPlayer, side: Side): PlayerCardProps => ({
              name: p.name,
              photo: p.photo_url,
              position: p.position,
              number: p.number,
              team: teamOf[side].name,
              season: p.season,
              competition: m.competition.name,
              line: lines.get(p.provider_player_id),
              moments: p.player_id !== null ? moments.get(p.player_id) : undefined,
              finished: m.status_group === "finished",
              playerId: p.player_id,
              admin: ctx.showAdmin,
            });
            const cardOf: CardOf = (p, side, marker) => (
              <PlayerSummary
                {...cardFor(p, side)}
                onPitch
                className="block w-full rounded-lg text-center data-[shown=true]:[&>span>span:first-child]:ring-[3px] data-[shown=true]:[&>span>span:first-child]:ring-primary-strong"
              >
                {marker}
              </PlayerSummary>
            );
            const sheet = (side: Side) => (
              <TeamSheet
                lineup={side === "home" ? home : away}
                team={teamOf[side]}
                side={side}
                marks={marks}
                ratings={ratings}
                card={(p) => cardFor(p, side)}
              />
            );
            const chooser = (
              <Segmented<Side>
                value={side}
                onChange={setSide}
                label={t("match.lineups.chooseTeam")}
                full
                className="md:hidden"
                testId="lineup-team"
                options={(["home", "away"] as const).map((s) => ({
                  value: s,
                  label: <span className="truncate">{teamOf[s].name}</span>,
                }))}
              />
            );
            const only = (s: Side) => (s === side ? undefined : "max-md:hidden");
            const canDraw =
              home !== undefined &&
              away !== undefined &&
              pitchSpots(home, "bottom") !== null &&
              pitchSpots(away, "top") !== null;
            if (!canDraw || !home || !away) {
              return (
                <div className="grid items-start gap-4 md:grid-cols-2">
                  {chooser}
                  <div className={cn("min-w-0", only("home"))}>{sheet("home")}</div>
                  <div className={cn("min-w-0", only("away"))}>{sheet("away")}</div>
                </div>
              );
            }
            return (
              <div className="grid items-start gap-4 md:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)_minmax(0,1fr)] xl:grid-cols-[minmax(0,1fr)_minmax(0,25rem)_minmax(0,1fr)]">
                <div className="min-w-0 md:col-span-2 lg:order-2 lg:col-span-1">
                  {layersAllowed && layersReady(lineups, layerFigures(lineups, players, events)) ? (
                    <LineupLayers
                      home={home}
                      away={away}
                      teams={teamOf}
                      players={players}
                      events={c?.events.status === "ok" ? events : null}
                      ratings={ratings}
                      cardOf={cardOf}
                    />
                  ) : (
                    <Pitch
                      home={home}
                      away={away}
                      teams={teamOf}
                      ratings={ratings}
                      cardOf={cardOf}
                    />
                  )}
                </div>
                {chooser}
                <div className={cn("min-w-0 lg:order-1", only("home"))}>{sheet("home")}</div>
                <div className={cn("min-w-0 lg:order-3", only("away"))}>{sheet("away")}</div>
              </div>
            );
          }}
        </CenterSection>
      </div>
      {/* over, who was missing is one tap away; before it, it is what the tab is for */}
      {!hasAbsences ? null : ctx.phase === "finished" ? (
        <Fold title={t("match.absences.after")} testId="absences-after">
          <AbsencesBlock ctx={ctx} />
        </Fold>
      ) : (
        <div data-block="absences" className="min-w-0 scroll-mt-32">
          <AbsencesBlock ctx={ctx} />
        </div>
      )}
      {ctx.phase === "scheduled" ? <PressAbsences ctx={ctx} /> : null}
    </div>
  );
}
