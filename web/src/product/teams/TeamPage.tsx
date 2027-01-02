/**
 * The profile of a club or a national team (plan maestro unificado, UX-154 and UX-155; maquetas 11 and 12): the head (crest,
 * country, stadium, coach, foundation, follow), the next match and who may miss it, the last results, the league table around the team,
 * what comes next and how strong the rivals are, the record per competition, the squad, the statistics and its news (UX-511). The coach,
 * the foundation, the absences and the leagues won come with contract C-09 (UX-350).
 *
 * Shown only while FBI_PROFILES is on (`/auth/me`): the API behind it is already the product's.
 */
import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { CalendarDays, ChevronRight, ListOrdered, Users } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { bringAhead, onDemand } from "@/lib/onDemand";
import { LiveApiError } from "@/lib/api/v1/client";
import type { MatchSummary, TeamDetail, TeamRecord } from "@/lib/api/v1/types";
import { useAuth, useStatsSwitches } from "@/lib/auth/AuthProvider";
import { getLocale, t } from "@/lib/i18n";
import { fmtLine } from "@/lib/i18n/format";
import { groundName } from "@/product/shared/venue";
import { t as tt } from "./teamTableText";
import { untouched, useLeagueTable } from "@/product/shared/leagueTable";
import { formatDate, formatKickoff, formatRelative, formatTime, relativeDay } from "@/lib/time";
import { useNamedTab } from "@/lib/useNamedTab";
import { cn } from "@/lib/utils";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { TeamLogo, TeamName } from "@/components/football/Logos";
import { asPlayed, OwnScore } from "@/components/football/OwnScore";
import { FollowStar } from "@/product/favorites/FollowStar";
import { TeamBell } from "@/product/push/TeamNotices";
import { TeamServes } from "@/product/serves/blocks";
import { t as st } from "@/product/serves/text";
import { DifficultyLine } from "./DifficultyBlock";
import { TeamNewsTab } from "./TeamNewsTab";
import { useScheduleDifficulty } from "./useScheduleDifficulty";
import { OrderedColumns, type OrderedBlock } from "@/product/match/layouts";
import { SquadTable, type AbsenceState } from "@/product/players/SquadTable";
import { squadNote } from "@/product/players/squadNote";
import {
  Card,
  EmptyState,
  ErrorState,
  SkeletonBlock,
  SkeletonCards,
} from "@/product/shared/States";
import {
  formOf,
  countryName,
  isNation,
  PROFILE_TABS,
  tableCompetition,
  teamLabel,
  type FormItem,
  type ProfileTab,
} from "./model";
import { ClubAbsences, LeaguesWon } from "./ClubBlocks";
import { clubExtras, clubProfileApi, type ClubExtras } from "./clubProfile";
import { matchday, matchHead } from "./matchHead";
import { LiveMinute } from "@/product/shared/Bits";
import { PlayingNow } from "./PlayingNow";
import { usePlayingNow, type Playing } from "./playing";
import { phaseTable } from "./phaseTable";
import { stageLabel } from "@/product/shared/rounds";
import { DockedNote } from "@/product/shared/StandingsTable";
import { TableTeam } from "@/product/shared/TableTeam";
import { venuePlace } from "@/product/shared/venue";
import { MissingPage } from "@/product/shared/MissingPage";
import { MarksLegend, RowMark } from "@/product/shared/zoneMarks";
import { marksIn } from "@/product/shared/zoneMarkModel";
import { OfSide, useOfWomen } from "@/product/shared/Women";

/** «Estadísticas», with the charts' library, comes when it is opened (UX-364). */
const TeamStatsHub = onDemand(
  () => import("./stats/TeamStatsHub").then((m) => m.TeamStatsHub),
  <SkeletonCards count={3} />,
);

const RESULT_TONE: Record<FormItem["result"], string> = {
  W: "bg-positive-soft text-positive",
  D: "bg-elevated text-muted-foreground",
  L: "bg-negative-soft text-negative",
};

function Block({
  title,
  icon,
  children,
  testId,
  right,
}: {
  title: string;
  icon?: React.ReactNode;
  children: React.ReactNode;
  testId?: string;
  right?: React.ReactNode;
}) {
  return (
    <Card className="min-w-0 space-y-3 p-4 sm:p-5" data-testid={testId}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-subheading">
          {icon ? <span className="text-subtle-foreground">{icon}</span> : null}
          {title}
        </h2>
        {right}
      </div>
      {children}
    </Card>
  );
}

/**
 * Lámina 11: a section's title sits above its card, in the page's quiet heading, with what qualifies it on the right («Tras
 * 5 de 6 fechas», «Todos los partidos», the form's five results).
 */
function Section({
  title,
  right,
  children,
  testId,
}: {
  title: string;
  right?: React.ReactNode;
  children: React.ReactNode;
  testId?: string;
}) {
  return (
    <section className="min-w-0 space-y-3" data-testid={testId}>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <h2 className="font-display text-base font-medium">{title}</h2>
        {right}
      </div>
      {children}
    </section>
  );
}

/** The day and, under it, the hour, at every width: the ones that fitted in a line and the ones that did not made a ragged list. */
function When({ m: { kickoff_at: at, hour_unsaid } }: { m: MatchSummary }) {
  const rel = relativeDay(at);
  return (
    // under 340 px both go over the rival, whose name keeps its words whole (UX-346)
    <span className="numeric w-[4.5rem] shrink-0 text-caption text-muted-foreground max-[339px]:w-full sm:w-20">
      <span>{rel ? t(`common.day.${rel}`) : formatDate(at)}</span>{" "}
      <span className="block whitespace-nowrap max-[339px]:inline">
        {hour_unsaid ? t("matches.clock.TBD") : formatTime(at)}
      </span>
    </span>
  );
}

function MatchLine({
  m,
  teamId,
  playing = null,
}: {
  m: MatchSummary;
  teamId: number;
  /** The one the club is playing now: its line says the minute, and the score as it goes (UX-608). */
  playing?: Playing | null;
}) {
  const home = m.home.id === teamId;
  const rival = home ? m.away : m.home;
  const now = playing?.match.id === m.id ? playing : null;
  const score = now ? now.score : m.score;
  const [own, rivals] = score
    ? home
      ? [score.home, score.away]
      : [score.away, score.home]
    : [null, null];
  const result = own === null || now ? null : own > rivals ? "W" : own < rivals ? "L" : "D";
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(m.id) }}
      className="flex min-h-12 items-center gap-2 py-2 hover:text-primary max-[339px]:flex-wrap max-[339px]:gap-y-0.5 sm:gap-3"
      data-testid="profile-match"
    >
      <When m={m} />
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2 text-sm font-semibold">
          <span className="shrink-0 text-caption font-normal text-subtle-foreground">
            {home ? t("profiles.vsHome") : t("profiles.vsAway")}
          </span>
          <TeamName name={rival.name} logo={rival.logo_url} size={18} wrap />
        </span>
        <span className="block text-caption text-muted-foreground">{m.competition.name}</span>
      </span>
      {now ? (
        <LiveMinute
          status={now.seen.status}
          elapsed={now.seen.elapsed}
          extra={now.seen.extra}
          className="shrink-0"
        />
      ) : null}
      {own !== null ? (
        <span className="flex shrink-0 items-center gap-2">
          <span className="numeric text-sm">
            <OwnScore away={!home} own={own} rival={rivals} />
          </span>
          {result ? (
            // how it ended for the club, as in the rows of «Forma»: «en Barcelona 3–0» alone had to be worked out (UX-642)
            <span
              className={cn(
                "numeric inline-flex h-5 w-5 items-center justify-center rounded-md text-micro font-bold",
                RESULT_TONE[result],
              )}
            >
              <span aria-hidden>{t(`profiles.result.${result}`)}</span>
              <span className="sr-only">{t(`match.form.long.${result}`)}</span>
            </span>
          ) : null}
        </span>
      ) : null}
      <ChevronRight
        aria-hidden
        className={cn("h-4 w-4 shrink-0 text-subtle-foreground", score && "hidden sm:block")}
      />
    </Link>
  );
}

/**
 * The five results as small squares, oldest to newest, beside the section's title (lámina 11): a drawing, as in a match's header. The rows under
 * it are the way to each match; 24 px squares, 4 px apart, were not one for a finger (UX-438).
 */
function FormStrip({ items }: { items: FormItem[] }) {
  if (items.length === 0) return null;
  return (
    <ol className="flex gap-1" data-testid="profile-form">
      {items.map((f) => (
        <li
          key={f.match.id}
          className={cn(
            "numeric inline-flex h-6 w-6 items-center justify-center rounded-md text-micro font-bold",
            RESULT_TONE[f.result],
          )}
          title={`${f.match.home.name} ${f.match.score?.home}–${f.match.score?.away} ${f.match.away.name}`}
        >
          {t(`profiles.result.${f.result}`)}
          <span className="sr-only"> {asPlayed(!f.home, f.goalsFor, f.goalsAgainst)}</span>
        </li>
      ))}
    </ol>
  );
}

/**
 * The next match as lámina 11 draws it: a pitch-green card with the competition, its phase and «fecha N», the two sides with
 * their crests, the hour large in a circle on the right with the day above and how long to go below, and the stadium when the
 * club plays at home. The way to the analysis and to the match goes under it (inside «Qué se juega» once contract C-09 brings
 * it).
 */
function NextMatch({
  m,
  teamId,
  stadium,
}: {
  m: MatchSummary;
  teamId: number;
  /** The club's own ground, said only when it plays at home. */
  stadium: string | null;
}) {
  const started = Date.parse(m.kickoff_at) <= Date.now();
  const rel = relativeDay(m.kickoff_at);
  const day =
    rel === "today"
      ? tt("teamtable.today")
      : rel === "tomorrow"
        ? tt("teamtable.tomorrow")
        : formatDate(m.kickoff_at);
  const home = m.home.id === teamId;
  return (
    <div className="space-y-3" data-testid="profile-next-card">
      <div className="surface-pitch relative overflow-hidden rounded-feature p-4 sm:p-5">
        <div className="flex items-center justify-between gap-4 max-[339px]:flex-col max-[339px]:items-start max-[339px]:gap-3">
          <div className="min-w-0 space-y-2.5">
            <p className="text-caption text-muted-foreground">{matchHead(m)}</p>
            {[m.home, m.away].map((side) => (
              <div
                key={side.id}
                className={cn("text-base", side.id === teamId ? "font-semibold" : "font-medium")}
              >
                <TeamName name={side.name} logo={side.logo_url} size={24} wrap />
              </div>
            ))}
            {home && stadium ? (
              <p className="text-caption text-muted-foreground">
                {groundName(stadium, (name) => tt("teamtable.atStadium", { name }))}
              </p>
            ) : null}
          </div>
          {/* the hour fits its circle in either clock (production: «5:15 pm» ran out of a 128 px circle); under 340 px, a line under the
              two sides: beside the circle «Leeds» had 40 px */}
          <div className="flex h-32 w-32 shrink-0 flex-col items-center justify-center rounded-full border border-primary/30 text-center max-[339px]:h-auto max-[339px]:w-full max-[339px]:flex-row max-[339px]:flex-wrap max-[339px]:justify-start max-[339px]:gap-x-2 max-[339px]:gap-y-1 max-[339px]:rounded-none max-[339px]:border-0 sm:h-36 sm:w-36">
            <span className="text-label text-muted-foreground">{day}</span>
            {m.hour_unsaid ? (
              <span className="max-w-24 text-sm font-semibold leading-tight max-[339px]:max-w-none">
                {t("match.header.timeTbd")}
              </span>
            ) : (
              <span className="numeric whitespace-nowrap font-display text-[1.5rem] font-extrabold leading-none sm:text-[1.75rem]">
                {formatTime(m.kickoff_at)}
              </span>
            )}
            {started ? null : (
              <span
                className="mt-1 rounded-full bg-primary-soft px-2 py-0.5 text-micro font-semibold text-primary max-[339px]:mt-0"
                data-testid="profile-next-in"
              >
                {formatRelative(m.kickoff_at)}
              </span>
            )}
          </div>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(m.id) }}
          hash="analysis"
          data-testid="profile-next-analysis"
          className="inline-flex h-11 flex-1 basis-40 items-center justify-center rounded-xl bg-primary px-4 text-sm font-semibold text-primary-foreground hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t("profiles.readAnalysis")}
        </Link>
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(m.id) }}
          data-testid="profile-next-match"
          className="inline-flex h-11 flex-1 basis-40 items-center justify-center rounded-xl border border-border-strong bg-card px-4 text-sm font-semibold hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t("profiles.goToMatch")}
        </Link>
      </div>
    </div>
  );
}

/** The last results, one per line, the newest first (sheet E-11): the rival, where it was played, the day and the score. */
function FormRows({
  items,
  competition,
}: {
  items: FormItem[];
  /** The one whose table the page shows: the others are named, or «jornada 6» of the Champions would read as the league's. */
  competition: number | null;
}) {
  if (items.length === 0) return null;
  return (
    <ol className="divide-y divide-border" data-testid="profile-form-rows">
      {items.map((f) => {
        const rival = f.home ? f.match.away : f.match.home;
        return (
          <li key={f.match.id}>
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId: String(f.match.id) }}
              className="flex min-h-12 items-center gap-3 py-2 hover:text-primary"
            >
              <span
                aria-hidden
                className={cn(
                  "numeric inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-micro font-bold",
                  RESULT_TONE[f.result],
                )}
              >
                {t(`profiles.result.${f.result}`)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block break-words text-sm font-semibold leading-snug">
                  {rival.name}
                </span>
                <span className="block break-words text-caption text-muted-foreground">
                  {/* the dot stays with the word before it: on a phone a line began with it */}
                  {[
                    f.home ? t("profiles.formHome") : t("profiles.formAway"),
                    f.match.competition.id !== competition
                      ? f.match.competition.name
                      : matchday(f.match.round),
                    formatDate(f.match.kickoff_at).replace(/ /g, "\u00a0"),
                  ]
                    .filter(Boolean)
                    .join("\u00a0· ")}
                </span>
              </span>
              <span className="numeric shrink-0 text-sm">
                <OwnScore away={!f.home} own={f.goalsFor} rival={f.goalsAgainst} />
              </span>
            </Link>
          </li>
        );
      })}
    </ol>
  );
}

/** Lámina 11: under the club's name, where it stands now - the current phase's table, never the season's first one. */
function StandingLine({ detail }: { detail: TeamDetail }) {
  const competition = tableCompetition(detail);
  const q = useQuery({
    ...live.standings(String(competition ?? 0)),
    enabled: competition !== null,
  });
  const data = q.data?.data;
  // nobody has a place in a season that has not begun (UX-628)
  if (!data || untouched(data.rows)) return null;
  const matches = [...detail.recent, ...detail.upcoming];
  const phase = phaseTable(data, detail.team.id, matches);
  const own = phase.rows.find((r) => r.team_id === detail.team.id);
  const stage = phase.table?.stage ?? phase.table?.phase;
  const name = matches.find((m) => m.competition.id === competition)?.competition.name;
  if (!own || !stage || !name) return null;
  // «en Fase regular» only where the season has another phase to tell it from (UX-511)
  const only = (data.stages?.length ?? 0) < 2 && !phase.grouped;
  return (
    <p className="mt-0.5 text-sm text-muted-foreground" data-testid="profile-standing">
      {tt(
        only
          ? "teamtable.standingOnly"
          : phase.grouped
            ? "teamtable.standingGroup"
            : "teamtable.standing",
        { competition: name, rank: own.rank, stage: stageLabel(stage) },
      )}
    </p>
  );
}

/** Won, drawn and lost: where the card has room for them, whatever the window (UX-346). */
const WIDE_CARD = "hidden @[22rem]:table-cell";

export function TableExcerpt({
  competitionId,
  teamId,
  teamName,
  matches,
}: {
  competitionId: number;
  teamId: number;
  teamName: string;
  matches: readonly MatchSummary[];
}) {
  const { table: q, begun } = useLeagueTable(String(competitionId));
  const data = q.data?.data ?? null;
  if (q.isPending) return <SkeletonCards count={1} />;
  const phase = data ? phaseTable(data, teamId, matches) : null;
  if (phase?.unresolved)
    return (
      <Section title={tt("teamtable.tableTitle")}>
        <Card className="p-4 text-sm text-muted-foreground" data-testid="profile-table-unresolved">
          {tt("teamtable.unresolved", { team: teamName })}
        </Card>
      </Section>
    );
  // a club that was not in the league last season, before this one begins: there is no table of it to show
  if (!begun && !phase?.rows.length) return null;
  if (!phase || phase.rows.length === 0)
    return (
      <Section title={tt("teamtable.tableTitle")}>
        <Card className="p-4 text-sm text-muted-foreground">{t("profiles.tableNone")}</Card>
      </Section>
    );
  const own = phase.rows.find((r) => r.team_id === teamId);
  // UX-325 and UX-326: one mark per meaning, by the season's rules when the table's zones were reviewed (IA-391), else by the
  // provider's own description; the legend names only the marks the table has, and which of the two they come from
  const reviewed = phase.table?.zones_reviewed === true;
  const marks = marksIn(phase.rows, reviewed);
  const stage = phase.table?.stage ?? phase.table?.phase ?? null;
  const several = (data?.stages?.length ?? 0) > 1;
  const sub = [
    stage && several ? stageLabel(stage) : null,
    phase.grouped ? tt("teamtable.groupOf", { team: teamName }) : null,
  ].filter(Boolean);
  const all = phase.table !== null && phase.rows.length === phase.table.rows.length;
  return (
    <Section
      title={
        sub.length
          ? tt("teamtable.tableOf", { phase: sub.join(" · ") })
          : tt("teamtable.tableTitle")
      }
      right={
        own ? (
          <span className="text-caption text-muted-foreground">
            {begun || !data
              ? tt("teamtable.after", { count: own.played })
              : tt("teamtable.season", { season: data.season })}
          </span>
        ) : null
      }
      testId="profile-table-block"
    >
      <span className="sr-only" data-testid="profile-table-phase">
        {sub.join(" · ")}
      </span>
      <Card className="@container px-4 py-3 sm:px-5">
        <table className="w-full text-sm" data-testid="profile-table">
          {!all && !phase.grouped ? (
            <caption className="sr-only">{tt("teamtable.excerpt", { team: teamName })}</caption>
          ) : null}
          <thead>
            <tr className="text-left text-label text-subtle-foreground">
              <th scope="col" className="w-8 py-1 font-medium">
                #
              </th>
              <th scope="col" className="py-1 font-medium">
                {t("profiles.team")}
              </th>
              <th scope="col" className="py-1 pl-2.5 text-right font-medium">
                {t("profiles.played")}
              </th>
              <th scope="col" className={cn(WIDE_CARD, "py-1 pl-2.5 text-right font-medium")}>
                {tt("teamtable.won")}
              </th>
              <th scope="col" className={cn(WIDE_CARD, "py-1 pl-2.5 text-right font-medium")}>
                {tt("teamtable.drawn")}
              </th>
              <th scope="col" className={cn(WIDE_CARD, "py-1 pl-2.5 text-right font-medium")}>
                {tt("teamtable.lost")}
              </th>
              <th scope="col" className="py-1 pl-2.5 text-right font-medium">
                {tt("teamtable.diff")}
              </th>
              <th scope="col" className="py-1 pl-2.5 text-right font-medium">
                {t("profiles.points")}
              </th>
            </tr>
          </thead>
          <tbody className="numeric">
            {phase.rows.map((r) => {
              const diff = r.goals_diff ?? r.goals_for - r.goals_against;
              return (
                <tr
                  key={r.team_id}
                  className={cn(
                    // its own row opens nothing: it is as tall as the ones a finger opens (UX-530)
                    "border-t border-border pointer-coarse:h-[3.25rem]",
                    r.team_id === teamId && "bg-primary-soft/40 font-semibold",
                  )}
                  data-own={r.team_id === teamId || undefined}
                >
                  <td className="py-1.5 text-muted-foreground">
                    <span className="flex items-center gap-1.5">
                      <RowMark row={r} reviewed={reviewed} />
                      {r.rank}
                    </span>
                  </td>
                  <th scope="row" className="py-1.5 text-left font-[inherit]">
                    <TableTeam
                      id={r.team_id}
                      here={r.team_id === teamId}
                      name={r.team}
                      logo={r.team_logo}
                      size={16}
                      wrap
                    />
                  </th>
                  <td className="py-1.5 pl-2.5 text-right">{r.played}</td>
                  <td className={cn(WIDE_CARD, "py-1.5 pl-2.5 text-right")}>{r.wins}</td>
                  <td className={cn(WIDE_CARD, "py-1.5 pl-2.5 text-right")}>{r.draws}</td>
                  <td className={cn(WIDE_CARD, "py-1.5 pl-2.5 text-right")}>{r.losses}</td>
                  <td className="py-1.5 pl-2.5 text-right">{fmtLine(diff, true)}</td>
                  <td className="py-1.5 pl-2.5 text-right font-semibold">{r.points}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </Card>
      <MarksLegend marks={marks} reviewed={reviewed} testId="profile-table-marks" />
      <DockedNote rows={phase.rows} whole={phase.table?.rows ?? phase.rows} />
    </Section>
  );
}

function RecordRow({ r, label }: { r: TeamRecord; label: string }) {
  return (
    <tr className="border-t border-border">
      <th scope="row" className="break-words py-2 text-left font-semibold">
        {label}
        {r.season ? (
          <span className="block text-caption font-normal text-muted-foreground">{r.season}</span>
        ) : null}
      </th>
      {/* under 320 px, what the three beside it add up to */}
      <td className="py-2 pl-2.5 text-right max-[319px]:hidden">{r.played}</td>
      <td className="whitespace-nowrap py-2 pl-2.5 text-right">
        {r.won}-{r.drawn}-{r.lost}
      </td>
      <td className="whitespace-nowrap py-2 pl-2.5 text-right">
        {r.goals_for}:{r.goals_against}
      </td>
    </tr>
  );
}

function Stats({ detail }: { detail: TeamDetail }) {
  const rows = detail.records?.data ?? (detail.record.data ? [detail.record.data] : []);
  const life = detail.lifetime?.data ?? null;
  if (rows.length === 0 && !life)
    return <p className="text-sm text-muted-foreground">{t("profiles.statsNone")}</p>;
  return (
    <table className="w-full text-sm" data-testid="profile-records">
      <thead>
        <tr className="text-left text-label text-subtle-foreground">
          <th scope="col" className="py-1 font-medium">
            {t("profiles.competition")}
          </th>
          <th scope="col" className="py-1 pl-2.5 text-right font-medium max-[319px]:hidden">
            {t("profiles.played")}
          </th>
          <th scope="col" className="py-1 pl-2.5 text-right font-medium">
            {t("profiles.wdl")}
          </th>
          <th scope="col" className="py-1 pl-2.5 text-right font-medium">
            {t("profiles.goals")}
          </th>
        </tr>
      </thead>
      <tbody className="numeric">
        {rows.map((r, i) => (
          <RecordRow key={`${r.competition}-${r.season}-${i}`} r={r} label={r.competition ?? "—"} />
        ))}
        {/* every season there is, and from when: «Todo lo guardado» said how it is kept, not what it is (UX-511) */}
        {life?.since ? (
          <RecordRow
            r={life}
            label={t("profiles.lifetime", { year: new Date(life.since).getUTCFullYear() })}
          />
        ) : null}
      </tbody>
    </table>
  );
}

function Squad({
  teamId,
  title,
  report,
}: {
  teamId: number;
  title: string;
  report: ClubExtras["report"];
}) {
  const q = useQuery(live.players({ team_id: teamId }));
  const her = useOfWomen();
  const players = q.data?.data ?? [];
  const states = new Map(report?.absences.map((a) => [a.player_id, a.status as AbsenceState]));
  return (
    <Block
      title={her(title)}
      icon={<Users className="h-4 w-4" />}
      right={
        players.length > 0 ? (
          <span className="numeric text-caption text-muted-foreground">
            {her(tt("teamtable.squad.count", { n: players.length }))}
          </span>
        ) : null
      }
      testId="profile-squad"
    >
      {q.isPending ? (
        <SkeletonCards count={2} />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      ) : players.length === 0 ? (
        <p className="text-sm text-muted-foreground">{tt("teamtable.squad.none")}</p>
      ) : (
        <>
          <SquadTable players={players} stateOf={(id) => states.get(id) ?? null} />
          <p className="text-caption text-muted-foreground">{her(squadNote(players))}</p>
        </>
      )}
    </Block>
  );
}

function Body({
  detail,
  tab,
  kind,
  extras,
}: {
  detail: TeamDetail;
  tab: ProfileTab;
  kind: "club" | "nation";
  /** Contract C-09, once it has answered. */
  extras: ClubExtras | null;
}) {
  const { stats: statsV2 } = useStatsSwitches();
  const id = detail.team.id;
  // PM-08-05 (UX-332): asked only for the summary, while FBI_SCHEDULE_DIFFICULTY is on
  const difficulty = useScheduleDifficulty(id, tab === "summary");
  // UX-532: what its next league match does to its place; nothing for a cup or a club whose league has not begun
  const serves = useQuery({ ...live.teamNeeds(id), enabled: tab === "summary" }).data?.data ?? null;
  const playing = usePlayingNow(detail, tab === "summary" || tab === "matches");
  const coming = detail.upcoming.filter((m) => m.id !== playing?.match.id);
  const next = coming[0];
  const form = formOf(detail.recent, id);
  const competition = tableCompetition(detail);
  if (tab === "matches")
    return (
      <div className="grid gap-4 lg:grid-cols-2">
        <Block title={t("profiles.upcoming")} icon={<CalendarDays className="h-4 w-4" />}>
          {detail.upcoming.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("profiles.upcomingNone")}</p>
          ) : (
            <div className="divide-y divide-border">
              {detail.upcoming.map((m) => (
                <MatchLine key={m.id} m={m} teamId={id} playing={playing} />
              ))}
            </div>
          )}
        </Block>
        <Block title={t("profiles.recent")} icon={<CalendarDays className="h-4 w-4" />}>
          {detail.recent.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("profiles.recentNone")}</p>
          ) : (
            <div className="divide-y divide-border">
              {detail.recent.map((m) => (
                <MatchLine key={m.id} m={m} teamId={id} playing={playing} />
              ))}
            </div>
          )}
        </Block>
      </div>
    );
  if (tab === "squad")
    return (
      <Squad
        teamId={id}
        title={kind === "nation" ? t("profiles.callUp") : t("profiles.squad")}
        report={extras?.report ?? null}
      />
    );
  if (tab === "stats")
    return statsV2 ? (
      <TeamStatsHub teamId={String(id)} />
    ) : (
      <Block title={t("profiles.stats")} icon={<ListOrdered className="h-4 w-4" />}>
        <Stats detail={detail} />
      </Block>
    );
  if (tab === "news") return <TeamNewsTab teamId={id} name={detail.team.name} />;
  // Lámina 11, in the order a reader asks (UX-511): the next match and who may miss it, how it comes, where it stands, what comes next and
  // how hard it is, the season by competition and the leagues it won. Each section's title above its card.
  const stadium = detail.venue?.name ?? null;
  const report = extras?.report ?? null;
  const main: OrderedBlock[] = [
    ...(playing
      ? [
          {
            key: "playing",
            order: 1,
            node: (
              <Section title={t("common.status.live")} testId="profile-playing-block">
                <PlayingNow playing={playing} teamId={id} />
              </Section>
            ),
          },
        ]
      : []),
    {
      key: "next",
      order: 2,
      node: (
        <Section title={t("profiles.next")} testId="profile-next">
          {next ? (
            <NextMatch m={next} teamId={id} stadium={stadium} />
          ) : (
            <Card className="p-4 text-sm text-muted-foreground">{t("profiles.upcomingNone")}</Card>
          )}
        </Section>
      ),
    },
    {
      key: "serves",
      order: 3,
      node: serves ? (
        <Section title={st("serves.of", { team: detail.team.name })} testId="profile-serves">
          <TeamServes data={serves} />
        </Section>
      ) : null,
    },
    {
      key: "absences",
      order: 4,
      node: report ? (
        <Section
          title={tt("teamtable.absences.title")}
          right={
            report.absences.length > 0 ? (
              <span className="numeric text-caption text-muted-foreground">
                {report.absences.length}
              </span>
            ) : null
          }
          testId="profile-absences"
        >
          <ClubAbsences report={report} />
        </Section>
      ) : null,
    },
    {
      key: "form",
      order: 5,
      node: (
        <Section
          title={t("profiles.formLast", { count: form.length })}
          right={<FormStrip items={[...form].reverse()} />}
          testId="profile-form-block"
        >
          {form.length === 0 ? (
            <Card className="p-4 text-sm text-muted-foreground">{t("profiles.formNone")}</Card>
          ) : (
            <Card className="px-4 py-1 sm:px-5">
              <FormRows items={form} competition={competition} />
            </Card>
          )}
        </Section>
      ),
    },
  ];
  const side: OrderedBlock[] = [
    {
      key: "table",
      order: 6,
      node: competition ? (
        <TableExcerpt
          competitionId={competition}
          teamId={id}
          teamName={detail.team.name}
          matches={[...detail.recent, ...detail.upcoming]}
        />
      ) : null,
    },
    {
      key: "calendar",
      order: 7,
      node:
        coming.length > 1 ? (
          <Section
            title={t("profiles.calendar")}
            testId="profile-calendar"
            right={
              <Link
                to="."
                search={{ tab: "matches" } as never}
                replace
                className="tap-y relative inline-flex min-h-9 items-center gap-0.5 text-sm font-semibold text-primary hover:underline"
              >
                {t("profiles.allMatches")}
                <ChevronRight aria-hidden className="h-4 w-4" />
              </Link>
            }
          >
            <Card className="px-4 py-1 sm:px-5">
              <div className="divide-y divide-border">
                {coming.slice(1, 4).map((m) => (
                  <MatchLine key={m.id} m={m} teamId={id} />
                ))}
              </div>
              {/* how strong its coming rivals are, in a sentence; the figures, a tap away */}
              {difficulty ? <DifficultyLine v={difficulty} /> : null}
            </Card>
          </Section>
        ) : null,
    },
    {
      key: "season",
      order: 8,
      node: (
        <Section title={t("profiles.stats")}>
          <Card className="p-4 sm:p-5">
            <Stats detail={detail} />
          </Card>
        </Section>
      ),
    },
    {
      key: "honours",
      order: 9,
      node:
        extras && extras.leagues.length > 0 ? (
          <Section
            title={tt("teamtable.honours.title")}
            right={
              extras.since ? (
                <span className="text-caption text-muted-foreground">
                  {tt("teamtable.honours.since", { year: extras.since })}
                </span>
              ) : null
            }
            testId="profile-leagues"
          >
            <LeaguesWon leagues={extras.leagues} />
          </Section>
        ) : null,
    },
  ];
  return <OrderedColumns testId="profile-summary" main={main} side={side} />;
}

/** Lámina 11: the five tabs as underlined text across the page, like the match's (on a phone they scroll sideways). */
function ProfileTabs({
  value,
  onChange,
}: {
  value: ProfileTab;
  onChange: (v: ProfileTab) => void;
}) {
  return (
    <ScrollStrip
      role="tablist"
      aria-label={t("profiles.tabsLabel")}
      data-testid="profile-tabs"
      wrapperClassName="-mx-4 sm:mx-0"
      className="flex border-b border-border px-4 sm:gap-1 sm:px-0"
    >
      {PROFILE_TABS.map((v) => {
        const selected = v === value;
        return (
          <button
            key={v}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(v)}
            onPointerEnter={() => {
              if (v === "stats") bringAhead(TeamStatsHub);
            }}
            onKeyDown={(e) => {
              const i = PROFILE_TABS.indexOf(v);
              const to =
                e.key === "ArrowRight"
                  ? PROFILE_TABS[(i + 1) % PROFILE_TABS.length]
                  : e.key === "ArrowLeft"
                    ? PROFILE_TABS[(i - 1 + PROFILE_TABS.length) % PROFILE_TABS.length]
                    : undefined;
              if (!to) return;
              e.preventDefault();
              onChange(to);
            }}
            className={cn(
              "relative flex min-h-11 shrink-0 items-center whitespace-nowrap px-3 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
              selected ? "text-foreground" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {t(`profiles.tabs.${v}`)}
            {selected ? (
              <span
                aria-hidden
                className="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-primary"
              />
            ) : null}
          </button>
        );
      })}
    </ScrollStrip>
  );
}

export function TeamPage({ teamId, nation = false }: { teamId: string; nation?: boolean }) {
  const open = useAuth().user?.profiles === true;
  const search = useSearch({ strict: false }) as { tab?: ProfileTab };
  const navigate = useNavigate();
  const tab = search.tab ?? "summary";
  // a link that opens on them brings them with the profile, not after it
  useEffect(() => {
    if (tab === "stats") bringAhead(TeamStatsHub);
  }, [tab]);
  const q = useQuery({ ...live.team(teamId), enabled: open });
  const more = useQuery({ ...clubProfileApi.profile(teamId), enabled: open });
  useNamedTab(q.data?.data.team.name);
  if (!open)
    return (
      <Card className="p-4">
        <EmptyState page title={t("profiles.closed")} />
      </Card>
    );
  if (q.isPending) return <SkeletonCards count={3} />;
  if (q.isError)
    return missing(q.error) ? (
      <MissingPage title={t("profiles.teamMissing")} to="/teams" list={t("nav.teams")} />
    ) : (
      <Card>
        <ErrorState page error={q.error} onRetry={() => void q.refetch()} />
      </Card>
    );
  const detail = q.data.data;
  const kind = nation || isNation(detail.team) ? "nation" : "club";
  const venue = detail.venue;
  const extras = clubExtras(more.data?.data);
  // lámina 11's facts; the coach and the foundation come with contract C-09, and their place is kept while it answers
  const late = (label: string, value: string | null | undefined) =>
    more.isPending ? { label, value: null } : value ? { label, value } : null;
  const facts = [
    venue?.name
      ? {
          label: tt("teamtable.stadium"),
          value: venuePlace(venue),
        }
      : null,
    late(tt("teamtable.coach"), extras?.coach),
    late(tt("teamtable.founded"), extras?.founded ? String(extras.founded) : null),
    venue?.capacity
      ? {
          label: tt("teamtable.capacity"),
          // in the reader's language: «28.000», not the browser's «28,000»
          value: venue.capacity.toLocaleString(getLocale() === "en" ? "en-US" : "es-ES"),
        }
      : null,
  ].filter((x) => x !== null);
  return (
    <OfSide side={detail.team.name}>
      <div
        className="mx-auto flex w-full max-w-6xl flex-col gap-6"
        data-testid="team-page"
        data-kind={kind}
      >
        {/* lámina 11: crest, «Club · país», the name, where it stands now, the follow button (across on a phone) and the facts */}
        <header className="space-y-4" data-testid="entity-header" data-kind={kind}>
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
            <div className="flex min-w-0 flex-1 items-center gap-4">
              <TeamLogo src={detail.team.logo_url} name={detail.team.name} size={64} />
              <div className="min-w-0 flex-1">
                <p className="text-label text-muted-foreground">
                  {[
                    tt(kind === "nation" ? "teamtable.nation" : "teamtable.club"),
                    countryName(detail.team.country),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                <h1 className="break-words font-display text-[1.75rem] font-medium leading-tight md:text-[2rem]">
                  {teamLabel(detail.team)}
                </h1>
                {kind === "club" ? <StandingLine detail={detail} /> : null}
              </div>
            </div>
            {/* from a tablet on, beside the name: across the page it was a button of 1,100 px (UX-511) */}
            <div className="flex gap-2 empty:hidden sm:w-56 sm:shrink-0">
              <FollowStar
                wide
                playsNext={detail.upcoming[0]?.kickoff_at}
                labels={{ follow: tt("teamtable.follow"), following: tt("teamtable.following") }}
                team={{
                  id: detail.team.id,
                  name: detail.team.name,
                  logo_url: detail.team.logo_url ?? null,
                }}
              />
              {/* what they want told of it (UX-594): there once they follow it */}
              <TeamBell
                wide
                team={{
                  id: detail.team.id,
                  name: teamLabel(detail.team),
                  logo_url: detail.team.logo_url ?? null,
                }}
              />
            </div>
          </div>
          {facts.length > 0 ? (
            <dl
              className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-4"
              data-testid="profile-facts"
            >
              {facts.map((f) => (
                <div key={f.label} className="min-w-0">
                  <dt className="text-caption text-muted-foreground">{f.label}</dt>
                  <dd className="break-words text-sm font-semibold">
                    {f.value ?? <SkeletonBlock className="mt-1 h-4 w-24" />}
                  </dd>
                </div>
              ))}
            </dl>
          ) : null}
        </header>
        <ProfileTabs
          value={tab}
          onChange={(v) =>
            void navigate({
              to: ".",
              search: (v === "summary" ? {} : { tab: v }) as never,
              replace: true,
            })
          }
        />
        <Body detail={detail} tab={tab} kind={kind} extras={extras} />
      </div>
    </OfSide>
  );
}

/** A profile that does not exist answers 404: said as such, not as an error to retry. */
function missing(error: unknown): boolean {
  return error instanceof LiveApiError && error.status === 404;
}
