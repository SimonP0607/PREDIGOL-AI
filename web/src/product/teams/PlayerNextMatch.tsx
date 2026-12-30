/**
 * Lámina J02 «Próximo partido» (UX-348), first in Resumen: his team's next match, whether he can play it - with who says so and since
 * when - and how often he has started lately. Nothing is guessed: without a next match there is no card, without a state no tile, and
 * his chances of starting are never said (rule of UX-156).
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Ban, ChevronRight, CircleCheck, CircleHelp, CircleX } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { PlayerDetail } from "@/lib/api/v1/types_center";
import { t as base } from "@/lib/i18n";
import { formatKickoff, formatRelative, relativeDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Matchup } from "@/components/football/Logos";
import { currentAbsence } from "@/product/shared/injury";
import { t as ts } from "@/product/shared/matchSheetsText";
import { matchHead } from "./matchHead";
import { Block } from "./ProfileBlock";
import { formPoints, formSummary, playedMatches } from "./playerModel";
import { nextOf, playerNextApi, stateFor, type PlayerState } from "./playerNext";
import { t } from "./profileText";
import { useOfWomen } from "@/product/shared/Women";

const LOOK = {
  disponible: { icon: CircleCheck, tone: "text-positive" },
  duda: { icon: CircleHelp, tone: "text-warning" },
  baja: { icon: CircleX, tone: "text-negative" },
  sancionado: { icon: Ban, tone: "text-negative" },
} as const;

/** «Apto»: the provider's report of absences was read and he is not in it. Whoever else says something is named. */
export function StateTile({ state }: { state: PlayerState }) {
  const { icon: Icon, tone } = LOOK[state.status];
  const her = useOfWomen();
  const said =
    state.basis === "proveedor"
      ? ts(`matchsheets.nextMatch.${state.status === "disponible" ? "notListed" : "listed"}`)
      : state.source;
  const ago = formatRelative(state.known_at);
  // when he was put on the list, not how old the report is: «desde hace 42 d»
  const listed = state.basis === "proveedor" && state.status !== "disponible";
  return (
    <div
      className="rounded-xl border border-border bg-elevated px-3.5 py-2.5"
      data-testid="player-state"
      data-state={state.status}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-sm font-semibold">
          <Icon aria-hidden className={cn("h-4 w-4 shrink-0", tone)} />
          {her(ts(`matchsheets.nextMatch.state.${state.status}`))}
        </p>
        {state.basis === "proveedor" ? null : (
          <span className="shrink-0 rounded-full border border-border-strong px-2 py-0.5 text-micro font-semibold text-foreground-soft">
            {ts(`matchsheets.nextMatch.basis.${state.basis}`)}
          </span>
        )}
      </div>
      <p className="mt-0.5 text-caption text-muted-foreground">
        {said} · {listed ? ts("matchsheets.nextMatch.since", { ago }) : ago}
      </p>
    </div>
  );
}

/** The card without its reads. */
export function NextMatchCard({
  m,
  state,
  starts,
  played,
}: {
  m: MatchSummary;
  state: PlayerState | null;
  /** Of his last ten matches: the ones he started and the ones he played. */
  starts: number;
  played: number;
}) {
  // two or three matches say nothing of how often he starts
  const lately = played >= 5 ? ts("matchsheets.nextMatch.starts", { starts, played }) : null;
  const lineups =
    relativeDay(m.kickoff_at) === "today" ? base("common.sectionCode.lineups_usually_60m") : null;
  const words = [lately, lineups].filter(Boolean).join(" ");
  return (
    <Block
      title={base("profiles.next")}
      testId="player-next"
      aside={
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(m.id) }}
          className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary"
          data-testid="player-next-link"
        >
          {t("playerprofile.sheet.seeMatch")}
          <ChevronRight aria-hidden className="h-4 w-4" />
        </Link>
      }
    >
      <p className="text-caption text-muted-foreground">{matchHead(m)}</p>
      <div className="flex items-center justify-between gap-4 max-[339px]:gap-2">
        <Matchup
          home={{ name: m.home.name, logo: m.home.logo_url }}
          away={{ name: m.away.name, logo: m.away.logo_url }}
          className="flex-1"
        />
        <p className="numeric max-w-[7.5rem] shrink-0 text-right text-sm font-semibold">
          {formatKickoff(m.kickoff_at)}
        </p>
      </div>
      {state || words ? (
        <div className="@container">
          <div className={cn("grid items-center gap-3", state && words && "@md:grid-cols-2")}>
            {state ? <StateTile state={state} /> : null}
            {words ? <p className="text-sm text-foreground-soft">{words}</p> : null}
          </div>
        </div>
      ) : null}
    </Block>
  );
}

export function PlayerNextMatch({ d, playerId }: { d: PlayerDetail; playerId: string }) {
  const teamId = d.player.team_id ?? null;
  const team = useQuery({ ...live.team(String(teamId)), enabled: teamId !== null });
  const m = nextOf(team.data?.data?.upcoming);
  const profile = useQuery({ ...playerNextApi.profile(playerId), enabled: m !== null });
  if (!m) return null;
  const matches = d.matches?.data ?? [];
  const absent =
    currentAbsence(
      d.absences?.data ?? [],
      d.sidelined?.data ?? [],
      playedMatches(matches).map((x) => x.kickoff_at),
    ) !== null;
  const { starts, played } = formSummary(formPoints(matches, 10));
  return (
    <NextMatchCard
      m={m}
      state={stateFor(profile.data?.data, m.id, absent)}
      starts={starts}
      played={played}
    />
  );
}
