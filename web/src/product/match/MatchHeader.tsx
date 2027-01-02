/** The match at a glance: competition, crests, score or kick-off, state and venue. */
import type { ReactNode } from "react";
import { CalendarDays, MapPin, UserRound } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatDate, formatDateLong, formatRelative, formatTime, relativeDay } from "@/lib/time";
import { useHold } from "@/lib/useHold";
import type { MatchSummary, TeamRef } from "@/lib/api/v1/types";
import { CompetitionTag, TeamLogo } from "@/components/football/Logos";
import { Freshness, LiveMinute } from "@/product/shared/Bits";
import { Card, SkeletonBlock } from "@/product/shared/States";
import { FollowStar } from "@/product/favorites/FollowStar";
import { MatchBell, type BellMatch } from "@/product/push/MatchBell";
import { rivalryLine } from "@/product/shared/rivalry";
import { venueFacts, venuePlace } from "@/product/shared/venue";
import type { MatchCtx } from "./context";
import { decidesText, tieView, UNDER_SCORE } from "./tie";
import { TieLines } from "./TieLines";
import {
  ageLevel,
  capitalize,
  FINISHED_CODES,
  matchRound,
  namesSize,
  notPlayed,
  refereeText,
  scorerName,
  scorers,
  headerForm,
  type EventKind,
  type FormChip,
  type Goals,
} from "./model";
import { ChannelLine } from "@/product/tv/Channels";
import { whereToWatch } from "@/product/tv/rights";
import { FormChips } from "./ui";
import { useOfWomen } from "@/product/shared/Women";

type Tone = "neutral" | "warning" | "negative";

const PILL_TONE: Record<Tone, string> = {
  neutral: "border-border-strong bg-elevated text-muted-foreground",
  warning: "border-warning/40 bg-warning-soft text-warning",
  negative: "border-negative/40 bg-negative-soft text-negative",
};

/** What the bell of a match needs of it. */
const bellMatch = (m: MatchSummary, playing: boolean): BellMatch => ({
  fixtureId: m.id,
  kickoffAt: m.kickoff_at,
  home: { id: m.home.id, name: m.home.name },
  away: { id: m.away.id, name: m.away.name },
  playing,
});

function StatePill({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-micro font-semibold max-[389px]:max-w-28",
        PILL_TONE[tone],
      )}
    >
      {children}
    </span>
  );
}

function ScoreLine({ score, home, away }: { score: Goals | null; home: string; away: string }) {
  if (!score) {
    return (
      <p className="numeric text-4xl font-extrabold leading-none text-subtle-foreground sm:text-5xl">
        <span className="sr-only">{t("match.header.noScore")}</span>
        <span aria-hidden>–:–</span>
      </p>
    );
  }
  return (
    <p className="numeric flex items-center gap-2 text-4xl font-extrabold leading-none tabular-nums sm:gap-3 sm:text-5xl">
      <span className="sr-only">
        {t("match.header.scoreAria", { home, away, homeGoals: score.home, awayGoals: score.away })}
      </span>
      <span aria-hidden>{score.home}</span>
      <span aria-hidden className="text-subtle-foreground">
        –
      </span>
      <span aria-hidden>{score.away}</span>
    </p>
  );
}

function Center({ ctx }: { ctx: MatchCtx }) {
  const { match: m, phase, live, score } = ctx;
  const names = { home: m.home.name, away: m.away.name };

  if (phase === "scheduled") {
    const rel = relativeDay(m.kickoff_at);
    const day = rel ? t(`common.day.${rel}`) : formatDate(m.kickoff_at);
    // no hour said yet: the day is what is known, and nothing can ring before it (UX-582)
    if (m.hour_unsaid)
      return (
        <div className="flex flex-col items-center gap-2 pt-1 text-center">
          <span className="font-display text-lg font-bold leading-tight sm:text-2xl">{day}</span>
          <StatePill>{t("match.header.timeTbd")}</StatePill>
        </div>
      );
    const time = formatTime(m.kickoff_at);
    const ms = Date.parse(m.kickoff_at) - Date.now();
    return (
      <div className="flex flex-col items-center gap-1.5 pt-1 text-center">
        <span className="text-label text-muted-foreground">{day}</span>
        {/* On a narrow phone the middle leaves the names their room: «10:30 pm» is half as wide again as «22:30». */}
        <span
          className={cn(
            "numeric text-3xl font-extrabold leading-none max-[339px]:text-2xl sm:text-[2.6rem]",
            time.length > 5 && "max-[389px]:text-2xl",
          )}
        >
          {time}
        </span>
        {ms > 0 && ms < 48 * 3_600_000 ? (
          <StatePill>
            {t("match.header.startsIn", { when: formatRelative(m.kickoff_at) })}
          </StatePill>
        ) : null}
        {/* Plan UX, B7: «avísame antes de que empiece» - the bell asks for a notice; the star only follows a team. */}
        <MatchBell match={bellMatch(m, false)} />
      </div>
    );
  }

  if (notPlayed(phase)) {
    return (
      <div className="flex flex-col items-center gap-2 pt-1 text-center">
        <ScoreLine score={null} {...names} />
        <StatePill tone={phase === "postponed" ? "warning" : "negative"}>
          {t(`common.status.${phase}`)}
        </StatePill>
      </div>
    );
  }

  if (phase === "live") {
    const status = live?.status ?? m.status_short;
    return (
      <div className="flex flex-col items-center gap-2 pt-1 text-center">
        <ScoreLine score={score} {...names} />
        {FINISHED_CODES.has(status) ? (
          <StatePill>{t("common.status.finished")}</StatePill>
        ) : (
          <LiveMinute
            status={status}
            elapsed={live?.elapsed ?? null}
            extra={live?.extra ?? null}
            className="text-[0.8rem]"
          />
        )}
        {/* the same bell, for what is left to tell: its goals and its end (UX-594) */}
        {FINISHED_CODES.has(status) ? null : <MatchBell match={bellMatch(m, true)} />}
      </div>
    );
  }

  if (phase === "awaiting") {
    // Who we are waiting for, in words a user can act on; the admin tab names the owner (REVIEW pt 1/8).
    const wait = m.result_wait ?? null;
    return (
      <div className="flex flex-col items-center gap-2 pt-1 text-center">
        <ScoreLine score={score} {...names} />
        <StatePill tone="warning">{t("common.status.awaiting")}</StatePill>
        {wait ? (
          <span className={UNDER_SCORE} data-testid="result-wait" data-code={wait}>
            {t(`match.header.wait.${wait}`)}
          </span>
        ) : null}
      </div>
    );
  }

  // Finished.
  const s = m.score;
  const ht = s && s.ht_home !== null && s.ht_away !== null ? `${s.ht_home}–${s.ht_away}` : null;
  const pens =
    s && s.pen_home !== null && s.pen_away !== null ? `${s.pen_home}–${s.pen_away}` : null;
  const label =
    m.status_short === "PEN" || pens
      ? t("match.header.afterPenalties")
      : m.status_short === "AET"
        ? t("match.header.afterExtraTime")
        : t("common.status.finished");
  return (
    <div className="flex flex-col items-center gap-1.5 pt-1 text-center">
      <ScoreLine score={score} {...names} />
      <StatePill>{label}</StatePill>
      {pens ? (
        <span className="numeric text-caption text-foreground">
          {t("match.header.penalties", { score: pens })}
        </span>
      ) : null}
      {ht ? (
        <span className="numeric text-caption text-muted-foreground">
          {t("match.header.halfTime", { score: ht })}
        </span>
      ) : null}
    </div>
  );
}

function scorerSuffix(kind: EventKind): string {
  if (kind === "penalty") return ` ${t("match.events.penaltyShort")}`;
  if (kind === "ownGoal") return ` ${t("match.events.ownGoalShort")}`;
  return "";
}

/** The lines under a team's crest with who scored. */
const SCORERS = "w-full space-y-0.5 text-micro leading-snug text-muted-foreground sm:text-xs";

function TeamSide({
  team,
  goals,
  dim,
  size,
  form = [],
  waiting = null,
  next = null,
}: {
  team: TeamRef;
  /** This match, while it is still to be played: what who follows the team here will be told of next. */
  next?: string | null;
  goals: ReturnType<typeof scorers>["home"];
  dim: boolean;
  /** `namesSize`: of both teams, so that they look alike. */
  size: string;
  /**
   * Last five results, newest on the right (sheets P03/P11): before kick-off only; nothing is drawn when empty. On a phone they go in
   * `FormRow`: five chips are wider than a team's column there, and the card cut the outer ones (UX-436).
   */
  form?: readonly FormChip[];
  /**
   * What is still to come under the team, whose place is kept so that the match does not move when it does (UX-488): its last results
   * before kick-off, or a line for each goal the score already counts.
   */
  waiting?: { form: boolean; goals: number } | null;
}) {
  return (
    <div className="flex min-w-0 flex-col items-center gap-2 text-center">
      {/* A phone - and any phone held sideways - gets the smaller crest: the header must leave room for the
          tabs and the first lines of the match on the first screen. */}
      <span className="flex sm:hidden short:flex">
        <TeamLogo src={team.logo_url} name={team.name} size={44} />
      </span>
      <span className="hidden sm:flex short:hidden">
        <TeamLogo src={team.logo_url} name={team.name} size={64} />
      </span>
      {/* Three lines at most, never "New England…": a 320 px phone gives a side about 76 px. The box is as wide as its longest word, so a
          word needs no breaking: with `break-words` a rounding cut «Mancheste-r» in two (UX-462). */}
      <span
        className={cn(
          "line-clamp-3 font-display font-bold leading-tight [font-stretch:92%] sm:text-lg short:text-base",
          size,
          dim && "text-muted-foreground",
        )}
        data-testid="team-name"
      >
        {team.name}
      </span>
      {form.length > 0 ? (
        <span data-testid="header-form" className="hidden sm:flex">
          <FormChips chips={form} />
        </span>
      ) : waiting?.form ? (
        <SkeletonBlock className="hidden h-5 w-28 sm:block" />
      ) : null}
      {/* Plan UX, A13: follow the team from its match - Inicio shows its matches first. */}
      <FollowStar
        team={{ id: team.id, name: team.name, logo_url: team.logo_url ?? null }}
        playsNext={next}
      />
      {goals.length > 0 ? (
        <ul aria-label={t("match.header.scorers", { team: team.name })} className={SCORERS}>
          {goals.map((g) => (
            <li key={g.seq} className="break-words" title={g.name}>
              <span className="sm:hidden">{scorerName(g.name)}</span>
              <span className="hidden sm:inline">{g.name}</span>{" "}
              <span className="numeric">{g.minute}</span>
              {scorerSuffix(g.kind)}
            </li>
          ))}
        </ul>
      ) : waiting && waiting.goals > 0 ? (
        <div aria-hidden className={SCORERS}>
          {Array.from({ length: waiting.goals }, (_, i) => (
            <div key={i}>{"\u00a0"}</div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

const FORM_ROW = "relative flex justify-between px-4 pb-4 max-[339px]:px-3 sm:hidden";

/** Both teams' last five on a phone, each at its side of the card; a reader who cannot see the side hears the team. */
function FormRow({
  home,
  away,
  form,
  waiting,
}: {
  home: TeamRef;
  away: TeamRef;
  form: Record<"home" | "away", readonly FormChip[]>;
  /** Still asked for: their place is kept (UX-488). */
  waiting: boolean;
}) {
  if (form.home.length + form.away.length === 0)
    return waiting ? (
      <div className={FORM_ROW}>
        <SkeletonBlock className="h-5 w-28" />
        <SkeletonBlock className="h-5 w-28" />
      </div>
    ) : null;
  return (
    <div className={FORM_ROW} data-testid="header-form-row">
      <span role="group" aria-label={home.name}>
        {form.home.length > 0 ? <FormChips chips={form.home} /> : null}
      </span>
      <span role="group" aria-label={away.name}>
        {form.away.length > 0 ? <FormChips chips={form.away} /> : null}
      </span>
    </div>
  );
}

/** « · », at the end of its line when the next word goes to another. */
function Dot() {
  return (
    <span aria-hidden className="px-0.5 text-subtle-foreground">
      {"\u00a0· "}
    </span>
  );
}

/**
 * «Premier League · Playoff por una plaza en la Premier League rusa · Vuelta»: a line of text, not a row of boxes, where a phone broke the
 * last word in two (UX-407).
 */
export function RoundLine({
  competition,
  round,
  place,
}: {
  competition: MatchSummary["competition"];
  round: string | null;
  place: string | null;
}) {
  return (
    <div className="relative break-words px-4 pt-3.5 text-caption text-muted-foreground sm:px-5">
      <CompetitionTag
        name={competition.name}
        logo={competition.logo_url}
        flag={competition.flag_url}
        country={competition.country}
        className="inline-flex max-w-full align-middle"
      />
      {round ? (
        <>
          <Dot />
          <span>{round}</span>
        </>
      ) : null}
      {place ? (
        <>
          <Dot />
          <span data-testid="tie-place">{place}</span>
        </>
      ) : null}
    </div>
  );
}

/** A line of its own under the round: the match's name (UX-412), what its tie decides (UX-397). */
export function UnderRound({ testId, children }: { testId: string; children: string }) {
  return (
    <p
      className="relative break-words px-4 pt-1 text-caption font-medium text-foreground sm:px-5"
      data-testid={testId}
    >
      {children}
    </p>
  );
}

export function MatchHeader({ ctx }: { ctx: MatchCtx }) {
  const { match: m, venue, phase, live, score } = ctx;
  const round = matchRound(m, m.competition.name);
  const center = ctx.center.data;
  const tie = tieView(
    center?.tie,
    phase,
    score,
    { home: m.home.name, away: m.away.name },
    m.round_name,
  );
  // UX-397: what the tie decides, under its round, when the competition's rules say it. A finished match waits for its tie: until
  // then nobody knows whether it still decides.
  const decides =
    phase === "finished" && ctx.center.loading ? null : decidesText(m, phase, center?.tie);
  // UX-412: «El derbi sevillano», for a match that has a name of its own, whatever its competition and its state.
  const rivalry = rivalryLine(m);
  const played = phase === "live" || phase === "finished" || phase === "awaiting";
  const events = played && center?.events.status === "ok" ? center.events.data : [];
  const her = useOfWomen();
  const goals = scorers(events, score, her(t("match.events.unknownPlayer")));
  // Sheets P03/P11: the last five results under each team before kick-off, from the same form the context block reads.
  const form = { home: headerForm(phase, center, "home"), away: headerForm(phase, center, "away") };
  const size = namesSize(m.home.name, m.away.name);
  const next = phase === "scheduled" && !m.hour_unsaid ? m.kickoff_at : null;
  // UX-534: the channel, while the match can still be watched
  const where =
    phase === "scheduled" || phase === "live"
      ? whereToWatch(m.competition.provider_league_id, m.kickoff_at)
      : null;
  // the match itself comes first and this a moment later: its place is kept, two seconds at most (UX-488)
  const asking = useHold(ctx.center.loading, ctx.fixtureId);
  const waiting = (side: "home" | "away") =>
    asking
      ? { form: phase === "scheduled", goals: played && score ? Math.min(score[side], 6) : 0 }
      : null;
  const winner =
    phase === "finished" && score && score.home !== score.away
      ? score.home > score.away
        ? "home"
        : "away"
      : null;

  return (
    // «Noche de partido» (the system's sheet 4): the scoreboard sits on the pitch - the centre circle and the halfway
    // line in chalk under the floodlight, drawn with CSS behind the teams (decoration: no figure depends on it)
    <Card className="surface-pitch relative overflow-hidden" data-guide="match-header">
      <span aria-hidden className="scene scene-kickoff" style={{ height: "100%" }} />
      <h1 className="sr-only">{t("match.title", { home: m.home.name, away: m.away.name })}</h1>
      <RoundLine competition={m.competition} round={round} place={tie?.place ?? null} />

      {rivalry ? <UnderRound testId="match-rivalry">{rivalry}</UnderRound> : null}
      {decides ? <UnderRound testId="match-decides">{decides}</UnderRound> : null}

      <div className="relative mx-auto grid max-w-3xl grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-start gap-2 px-3 pb-4 pt-3 max-[339px]:gap-1 max-[339px]:px-2 sm:gap-6 sm:px-6 sm:pb-6 sm:pt-4 short:pb-3 short:pt-2">
        <TeamSide
          team={m.home}
          goals={goals.home}
          dim={winner === "away"}
          size={size}
          form={form.home}
          waiting={waiting("home")}
          next={next}
        />
        <div className="min-w-[6.25rem] sm:min-w-[9rem]">
          <Center ctx={ctx} />
          {tie ? <TieLines view={tie} /> : null}
        </div>
        <TeamSide
          team={m.away}
          goals={goals.away}
          dim={winner === "home"}
          size={size}
          form={form.away}
          waiting={waiting("away")}
          next={next}
        />
      </div>
      <FormRow home={m.home} away={m.away} form={form} waiting={asking && phase === "scheduled"} />

      <div className="relative flex flex-wrap items-center justify-center gap-x-4 gap-y-1 border-t border-foreground/[0.08] bg-background-deep/40 px-4 py-2 text-caption text-muted-foreground sm:py-2.5">
        <span className="inline-flex items-center gap-1.5">
          <CalendarDays aria-hidden className="h-3.5 w-3.5 text-subtle-foreground" />
          {capitalize(formatDateLong(m.kickoff_at))}
          {/* before the kick-off the hour is the big figure above: once is enough (UX-505) */}
          {m.hour_unsaid || phase === "scheduled" ? null : (
            <span className="numeric">· {formatTime(m.kickoff_at)}</span>
          )}
        </span>
        {venue ? (
          <span
            className="inline-flex min-w-0 items-center gap-1.5"
            data-testid="match-venue"
            title={[venuePlace(venue), ...venueFacts(venue)].join(" · ")}
          >
            <MapPin aria-hidden className="h-3.5 w-3.5 shrink-0 text-subtle-foreground" />
            <span className="min-w-0 break-words">
              {venuePlace(venue)}
              {venue.capacity ? ` · ${venueFacts(venue)[0]}` : ""}
            </span>
          </span>
        ) : null}
        {where ? <ChannelLine where={where} /> : null}
        {center?.facts?.referee ? (
          <span className="inline-flex min-w-0 items-center gap-1.5" data-testid="match-referee">
            <UserRound aria-hidden className="h-3.5 w-3.5 shrink-0 text-subtle-foreground" />
            <span className="min-w-0 break-words">
              {refereeText(center.facts.referee, center.facts.referee_country)}
            </span>
          </span>
        ) : null}
        {phase === "live" && live ? (
          <Freshness at={live.at} level={ageLevel(live.at, 3, 10)} />
        ) : null}
      </div>
    </Card>
  );
}
