/**
 * Goals, cards, substitutions and VAR as one list, the newest first (láminas P14 «Minuto a minuto» y P15 «Cómo fue el partido»,
 * D2 del dueño, 5-dic-2026): the minute, what happened in words with the score after a goal, and the side's crest. Half-time,
 * extra time, the final whistle and the kick-off are rows of their own. It replaces the two-sided timeline: one list, no
 * duplicate of the same events.
 *
 * The shoot-out is a stretch of its own (UX-398): its mark with the result, and each kick with who took it and the count after it -
 * never a «Gol de penalti» at 120+3'.
 */
import { ArrowLeftRight, CircleDot, Flag, MonitorPlay, Timer } from "lucide-react";
import { cn } from "@/lib/utils";
import { t, translateOr } from "@/lib/i18n";
import type { MatchEvent, TeamLineup } from "@/lib/api/v1/types_center";
import { TeamLogo } from "@/components/football/Logos";
import type { MatchCtx } from "./context";
import {
  eventKind,
  halfTimeFromStates,
  minuteText,
  playedExtraTime,
  reachedHalfTime,
  subDirection,
  timeline,
  type EventKind,
  type Goals,
  type TimelineItem,
} from "./model";
import { BallIcon, Block, CardIcon, CenterSection } from "./ui";

function slug(s: string): string {
  return s
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");
}

function Glyph({ kind }: { kind: EventKind }) {
  switch (kind) {
    case "goal":
    case "penalty":
      return <BallIcon className="text-primary" />;
    case "ownGoal":
      return <BallIcon className="text-negative" />;
    case "missedPenalty":
      return <BallIcon className="text-subtle-foreground opacity-70" />;
    case "yellow":
      return <CardIcon tone="yellow" />;
    case "red":
      return <CardIcon tone="red" />;
    case "secondYellow":
      return <CardIcon tone="second" />;
    case "sub":
      return <ArrowLeftRight aria-hidden className="h-4 w-4 shrink-0 text-info" />;
    case "var":
      return <MonitorPlay aria-hidden className="h-4 w-4 shrink-0 text-info" />;
    default:
      return <CircleDot aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />;
  }
}

/** A card's reason, only when we know how to say it in the reader's language. */
function cardReason(e: MatchEvent): string {
  return e.comments ? translateOr(`match.events.comment.${slug(e.comments)}`, "") : "";
}

function varDetail(e: MatchEvent): string {
  return e.detail
    ? translateOr(`match.events.varDetail.${slug(e.detail)}`, t("match.events.varReview"))
    : t("match.events.varReview");
}

/** What happened, in one line of the reader's words: «Gol de N. Castaño», «Amarilla a C. Mosquera», «Cambio en Altiplano: entra S. Barragán». */
function eventText(
  e: MatchEvent,
  team: string,
  lineups: TeamLineup[] | null,
): { main: string; sub: string } {
  const kind = eventKind(e);
  const who = e.player ?? t("match.events.unknownPlayer");
  switch (kind) {
    case "goal":
      return {
        main: t("match.events.list.goal", { name: who }),
        sub: e.assist ? t("match.events.assist", { name: e.assist }) : "",
      };
    case "penalty":
      return { main: t("match.events.list.penalty", { name: who }), sub: "" };
    case "ownGoal":
      return { main: t("match.events.list.ownGoal", { name: who }), sub: "" };
    case "missedPenalty":
      return { main: t("match.events.list.missedPenalty", { name: who }), sub: "" };
    case "yellow":
    case "red":
    case "secondYellow":
      return { main: t(`match.events.list.${kind}`, { name: who }), sub: cardReason(e) };
    case "var":
      return {
        main: e.player ? `${t("match.events.var")} · ${who}` : t("match.events.var"),
        sub: varDetail(e),
      };
    case "sub": {
      const dir = subDirection(e, lineups);
      const inName = dir === "playerOut" ? e.assist : e.player;
      const outName = dir === "playerOut" ? e.player : e.assist;
      return {
        main: t("match.events.list.subIn", {
          team,
          name: inName ?? t("match.events.unknownPlayer"),
        }),
        sub: outName ? t("match.events.list.subOut", { name: outName }) : "",
      };
    }
    default:
      return { main: e.player ? `${e.type} · ${who}` : e.type, sub: e.detail ?? "" };
  }
}

/** The minute each mark is filed at: the shoot-out has none, and the final whistle is at 120' once extra time was played. */
function markMinute(label: "ht" | "et" | "pens" | "ft", extraTime: boolean): string {
  if (label === "ht") return "45'";
  if (label === "pens") return "";
  return label === "ft" && extraTime ? "120'" : "90'";
}

function EventList({ ctx, events }: { ctx: MatchCtx; events: MatchEvent[] }) {
  const { match: m, phase, center } = ctx;
  const c = center.data;
  const lineups = c?.lineups.status === "ok" ? c.lineups.data : null;
  const states = c?.live_states.status === "ok" ? c.live_states.data : [];
  const status = ctx.live?.status ?? m.status_short;
  const halfTime: Goals | null =
    m.score && m.score.ht_home !== null && m.score.ht_away !== null
      ? { home: m.score.ht_home, away: m.score.ht_away }
      : halfTimeFromStates(states);
  const items = timeline(events, {
    score: ctx.score,
    halfTime,
    shootout:
      m.score && m.score.pen_home !== null && m.score.pen_away !== null
        ? { home: m.score.pen_home, away: m.score.pen_away }
        : null,
    reachedHalfTime: reachedHalfTime(phase, status),
    reachedExtraTime: playedExtraTime(m, status),
    finished: phase === "finished",
    newestFirst: true,
  });
  const extraTime = items.some((it) => it.kind === "divider" && it.label === "et");
  const sideTeam = { home: m.home, away: m.away };

  return (
    <ol
      className="divide-y divide-border/70"
      aria-label={t("match.events.title")}
      data-testid="events-list"
    >
      {items.map((it) => {
        if (it.kind === "divider") {
          const score = it.score ? ` · ${it.score.home}–${it.score.away}` : "";
          return (
            <li
              key={`div-${it.label}`}
              className="grid grid-cols-[2.75rem_1.25rem_minmax(0,1fr)] items-center gap-2 py-2.5 text-sm text-muted-foreground"
              data-testid="events-mark"
            >
              <span className="numeric text-caption font-semibold">
                {markMinute(it.label, extraTime)}
              </span>
              <Flag aria-hidden className="h-3.5 w-3.5 text-subtle-foreground" />
              <span className="numeric">
                {t(`match.events.divider.${it.label}`)}
                {score}
              </span>
            </li>
          );
        }
        const e = it.event;
        const team = e.side ? sideTeam[e.side] : null;
        if (it.kind === "kick") {
          const name = e.player ?? t("match.events.unknownPlayer");
          return (
            <li
              key={e.seq}
              className="grid grid-cols-[2.75rem_1.25rem_minmax(0,1fr)_auto] items-center gap-2 py-2.5"
              data-testid="events-kick"
              data-scored={it.scored ? "true" : "false"}
            >
              <span />
              <Glyph kind={it.scored ? "penalty" : "missedPenalty"} />
              <span
                className={cn(
                  "min-w-0 break-words text-sm leading-snug",
                  it.scored ? "font-semibold" : "text-muted-foreground",
                )}
              >
                {t(it.scored ? "match.events.list.kickScored" : "match.events.list.kickMissed", {
                  name,
                })}
                <span className="numeric font-normal">
                  {" "}
                  · {it.running.home}–{it.running.away}
                </span>
              </span>
              {team ? <TeamLogo src={team.logo_url} name={team.name} size={20} /> : <span />}
            </li>
          );
        }
        const text = eventText(e, team?.name ?? "", lineups);
        const scoring = it.running !== null;
        return (
          <li
            key={e.seq}
            className="grid grid-cols-[2.75rem_1.25rem_minmax(0,1fr)_auto] items-center gap-2 py-2.5"
            data-testid="events-row"
            data-kind={eventKind(e)}
          >
            <span className="numeric text-caption font-semibold text-muted-foreground">
              {minuteText(e.minute, e.extra_minute)}
            </span>
            <Glyph kind={eventKind(e)} />
            <span className="min-w-0">
              <span className={cn("break-words text-sm leading-snug", scoring && "font-semibold")}>
                {text.main}
                {it.running ? (
                  <span className="numeric font-normal">
                    {" "}
                    · {it.running.home}–{it.running.away}
                  </span>
                ) : null}
              </span>
              {text.sub ? (
                <span className="mt-0.5 block break-words text-caption text-muted-foreground">
                  {text.sub}
                </span>
              ) : null}
            </span>
            {team ? <TeamLogo src={team.logo_url} name={team.name} size={20} /> : <span />}
          </li>
        );
      })}
      {events.length > 0 ? (
        <li
          className="grid grid-cols-[2.75rem_1.25rem_minmax(0,1fr)] items-center gap-2 py-2.5 text-sm text-muted-foreground"
          data-testid="events-kickoff"
        >
          <span className="numeric text-caption font-semibold">1'</span>
          <span />
          <span>{t("match.events.list.kickoff")}</span>
        </li>
      ) : null}
    </ol>
  );
}

export function EventsBlock({ ctx }: { ctx: MatchCtx }) {
  const live = ctx.phase !== "finished";
  return (
    <Block
      title={live ? t("match.events.list.titleLive") : t("match.events.list.titleAfter")}
      icon={<Timer />}
      right={
        <span className="text-caption text-subtle-foreground">
          {live ? t("match.events.newestFirst") : t("match.events.list.finished")}
        </span>
      }
    >
      <CenterSection center={ctx.center} pick={(c) => c.events}>
        {(events) => <EventList ctx={ctx} events={events} />}
      </CenterSection>
    </Block>
  );
}
