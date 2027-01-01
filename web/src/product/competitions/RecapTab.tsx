/**
 * «Resumen» of a competition (UX-625; the fourth idea to the owner, with his yes on 31-Dec-2026): what its last match day came to. One sentence says how it
 * was and what it did at the top of the table; under it, what PrediGol had said of each match beside what happened, the best eleven by their
 * ratings, and who went up and who went down. Where the regulation or the ratings are not there, its part is not either.
 */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { ArrowDown, ArrowRight, ArrowUp, Check, X } from "lucide-react";
import { PlayerPhoto, TeamLogo } from "@/components/football/Logos";
import type { TeamRef } from "@/lib/api/v1/types";
import type {
  RecapEleven,
  RecapLead,
  RecapNext,
  RecapPlayer,
  RoundRecap,
} from "@/lib/api/v1/types_round_recap";
import { intlTag } from "@/lib/i18n";
import { pct } from "@/lib/format";
import { plainName } from "@/lib/plainName";
import { formatDateLong } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ordinal } from "@/product/shared/ordinal";
import { pitchName } from "@/product/shared/pitchName";
import { roundLabel, stageLabel } from "@/product/shared/rounds";
import { Card } from "@/product/shared/States";
import type { CompetitionTab } from "./model";
import {
  bestRating,
  dayOf,
  hitsOf,
  inOrder,
  kindOf,
  leadOf,
  linesOf,
  movesOf,
  toldOf,
  type Day,
  type Told,
} from "./recapModel";
import { t } from "./text";

/** «Clausura - Quadrangular - 6» is of «Clausura - Quadrangular». */
const stageOf = (round: string) => round.replace(/\s*-?\s*\d+\s*$/, "");

/** Small numbers are read, not counted: «seis de los diez». */
function said(n: number): string {
  return n >= 2 && n <= 12 ? t(`competitions.recap.words.${n}`) : String(n);
}

const rated = (n: number) =>
  new Intl.NumberFormat(intlTag(), { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(
    n,
  );

function leadText(lead: RecapLead, matchday: number): string | null {
  const found = leadOf(lead, matchday);
  if (!found) return null;
  const { key, count } = found;
  return t(`competitions.recap.lead.${key}`, {
    team: lead.leader.name,
    second: lead.second.name,
    points: said(count),
    ...(key === "away" || key === "near" ? { count } : {}),
  });
}

/** «Fecha de visitantes: ganaron seis de los diez, y Arsenal se escapó a seis puntos.» */
export function headline(recap: RoundRecap, day: Day): string {
  const { key, n } = kindOf(day);
  // a sentence does not begin with a number in words where the figure is what it tells
  const line = t(`competitions.recap.line.${key}`, {
    n: key === "plain" || key === "goals" || key === "few" ? n : said(n),
    of: said(day.played),
  });
  const lead = recap.lead ? leadText(recap.lead, recap.matchday) : null;
  if (!lead) return line;
  return t(`competitions.recap.${recap.lead?.stage_over ? "first" : "both"}`, { line, lead });
}

/**
 * «Así quedó la fecha 18», with its tournament or its phase where the season has more than one; and with its season when it is not the
 * page's, the last match day of a league whose next season is already drawn (UX-628).
 */
export function title(recap: RoundRecap, current: number | null): string {
  const stage = stageOf(recap.round);
  const own = /^regular season$/i.test(stage)
    ? t("competitions.recap.title", { n: recap.matchday })
    : t("competitions.recap.titleOf", { stage: stageLabel(stage), n: recap.matchday });
  return current !== null && recap.season !== current
    ? `${t("competitions.season", { season: recap.season })} · ${own}`
    : own;
}

function Figure({ value, children }: { value: string; children: ReactNode }) {
  return (
    <div className="min-w-0 rounded-field bg-background/35 px-2 py-2.5">
      <dt className="sr-only">{children}</dt>
      <dd>
        <span className="numeric block whitespace-nowrap font-display text-lg font-bold min-[360px]:text-xl">
          {value}
        </span>
        <span aria-hidden className="block break-words text-caption text-foreground-soft">
          {children}
        </span>
      </dd>
    </div>
  );
}

export function Panel({
  title: name,
  note,
  children,
  className,
  testId,
}: {
  title: string;
  note?: string | null;
  children: ReactNode;
  className?: string;
  testId: string;
}) {
  return (
    <Card className={cn("@container min-w-0 p-4 sm:p-5", className)} data-testid={testId}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
        <h2 className="font-display text-lg font-semibold tracking-tight">{name}</h2>
        {note ? <span className="text-caption text-muted-foreground">{note}</span> : null}
      </div>
      {children}
    </Card>
  );
}

function Side({ team, goals, won }: { team: TeamRef; goals: number; won: boolean }) {
  return (
    <>
      <span className={cn("flex min-w-0 items-center gap-2", won && "font-semibold")}>
        <TeamLogo src={team.logo_url} name={team.name} size={18} />
        <span className="min-w-0 [overflow-wrap:anywhere]">{team.name}</span>
      </span>
      <b className="numeric text-right font-semibold">{goals}</b>
    </>
  );
}

/** A match with what was said of it before and whether it came true: the whole row opens it. */
export function ToldRow({ told, caption }: { told: Told; caption?: string }) {
  const { match, said: f, hit } = told;
  const score = match.score;
  const Icon = hit ? Check : X;
  const words = !f
    ? t("competitions.recap.said.none")
    : t(`competitions.recap.said.${f.top === "draw" ? "draw" : "win"}`, {
        team: f.top === "away" ? match.away.name : match.home.name,
        pct: pct(f.topPercent / 100, 0),
      });
  return (
    <li className="border-b border-border last:border-b-0 @min-[42rem]:[&:nth-last-child(2):nth-child(odd)]:border-b-0">
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(match.id) }}
        data-testid="recap-match"
        data-hit={hit ?? "none"}
        className="-mx-2 flex min-h-11 items-center gap-x-3 gap-y-1 rounded-md px-2 py-2 transition-colors @max-[20rem]:flex-wrap hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        <span className="grid min-w-0 flex-1 grid-cols-[minmax(0,1fr)_1.25rem] gap-x-2 gap-y-1 text-sm">
          {caption ? (
            <span className="col-span-2 text-caption text-muted-foreground">{caption}</span>
          ) : null}
          <Side team={match.home} goals={score.home} won={score.home > score.away} />
          <Side team={match.away} goals={score.away} won={score.away > score.home} />
        </span>
        {/* on a narrow phone under the teams, whose names need the room */}
        <span className="w-[7.25rem] shrink-0 text-caption leading-snug text-muted-foreground @max-[20rem]:order-last @max-[20rem]:w-full @max-[20rem]:pl-[1.625rem] @min-[24rem]:w-[8.25rem]">
          {words}
        </span>
        {hit === null ? (
          <span aria-hidden className="h-6 w-6 shrink-0" />
        ) : (
          <span
            className={cn(
              "flex h-6 w-6 shrink-0 items-center justify-center rounded-full",
              hit ? "bg-primary/15 text-primary" : "bg-foreground/10 text-muted-foreground",
            )}
          >
            <Icon aria-hidden className="h-4 w-4" />
            <span className="sr-only">
              {t(`competitions.recap.said.${hit ? "hit" : "missed"}`)}
            </span>
          </span>
        )}
      </Link>
    </li>
  );
}

function Shirt({ player, best }: { player: RecapPlayer; best: boolean }) {
  return (
    <li className="flex min-w-0 flex-1 justify-center">
      <Link
        to="/players/$playerId"
        params={{ playerId: String(player.player_id) }}
        className="flex w-full max-w-[6.5rem] flex-col items-center gap-1 rounded-lg py-0.5 text-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span aria-hidden className="relative">
          <PlayerPhoto src={player.photo_url} name={player.name} size={40} />
          <span
            className={cn(
              "numeric absolute -right-4 -top-1 rounded-full px-1.5 text-[0.6875rem] font-bold leading-4",
              best ? "bg-gold text-background" : "bg-primary text-primary-foreground",
            )}
          >
            {rated(player.rating)}
          </span>
          <span className="absolute -bottom-1 -left-2 flex rounded bg-background/80 p-0.5">
            <TeamLogo src={player.team.logo_url} name={player.team.name} size={14} />
          </span>
        </span>
        <span
          aria-hidden
          className="w-full text-[0.75rem] font-medium leading-tight [overflow-wrap:anywhere]"
        >
          {pitchName(player.name)}
        </span>
        <span className="sr-only">
          {t("competitions.recap.eleven.one", {
            name: plainName(player.name),
            team: player.team.name,
            rating: rated(player.rating),
          })}
        </span>
      </Link>
    </li>
  );
}

function Eleven({ eleven }: { eleven: RecapEleven }) {
  const best = bestRating({ eleven });
  return (
    <div
      className="surface-pitch relative overflow-hidden rounded-xl px-2 py-4"
      data-testid="recap-pitch"
    >
      <div aria-hidden className="absolute inset-0 text-primary/25">
        <span className="absolute inset-x-0 top-1/2 border-t border-current" />
        <span className="absolute left-1/2 top-1/2 h-24 w-24 -translate-x-1/2 -translate-y-1/2 rounded-full border border-current" />
      </div>
      <div className="relative flex flex-col gap-4">
        {linesOf(eleven.players).map((line) => (
          <ul key={line[0]?.position} className="flex justify-around">
            {line.map((p) => (
              <Shirt key={p.player_id} player={p} best={p.rating === best} />
            ))}
          </ul>
        ))}
      </div>
    </div>
  );
}

function Moves({ recap, onTable }: { recap: RoundRecap; onTable: (() => void) | null }) {
  const { up, down } = movesOf(recap.moves ?? [], 3);
  // two clubs in the same place are of two groups: without saying it, it reads as a mistake
  const places = [...up, ...down].map((m) => m.after);
  const grouped = new Set(places).size < places.length;
  return (
    <Panel
      title={t("competitions.recap.moves.title")}
      note={grouped ? t("competitions.recap.moves.groups") : null}
      testId="recap-moves"
    >
      {up.length + down.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("competitions.recap.moves.none")}</p>
      ) : (
        <ul className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
          {[...up, ...down].map((m) => {
            const rises = m.after < m.before;
            const Icon = rises ? ArrowUp : ArrowDown;
            return (
              <li key={m.team.id}>
                <Link
                  to="/teams/$teamId"
                  params={{ teamId: String(m.team.id) }}
                  className="tap-y relative flex min-h-8 items-center gap-2 rounded-md text-sm hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                >
                  <Icon
                    aria-hidden
                    className={cn("h-4 w-4 shrink-0", rises ? "text-primary" : "text-negative")}
                  />
                  <TeamLogo src={m.team.logo_url} name={m.team.name} size={20} />
                  <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{m.team.name}</span>
                  <span aria-hidden className="numeric shrink-0 text-caption text-muted-foreground">
                    {ordinal(m.before)} → {ordinal(m.after)}
                  </span>
                  <span className="sr-only">
                    {t(`competitions.recap.moves.${rises ? "up" : "down"}`)}{" "}
                    {t("competitions.recap.moves.from", {
                      before: ordinal(m.before),
                      after: ordinal(m.after),
                    })}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
      {onTable ? <More onClick={onTable}>{t("competitions.recap.moves.table")}</More> : null}
    </Panel>
  );
}

function More({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="mt-2 inline-flex min-h-11 items-center gap-1.5 rounded-md text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
    >
      {children}
      <ArrowRight aria-hidden className="h-4 w-4" />
    </button>
  );
}

export function Next({
  next,
  same,
  onMatches,
}: {
  next: RecapNext;
  /** It is another match day of the same stage: its number says enough. */
  same: boolean;
  onMatches: () => void;
}) {
  return (
    <Card
      className="flex min-w-0 flex-wrap items-center justify-between gap-x-4 px-4 py-2 sm:px-5"
      data-testid="recap-next"
    >
      <p className="py-1 text-sm">
        <span className="block font-semibold sm:inline">
          {same && next.matchday !== null
            ? t("competitions.recap.next.title", { n: next.matchday })
            : t("competitions.recap.next.titleOf", { round: roundLabel(next.round) })}
        </span>{" "}
        <span className="text-muted-foreground sm:ml-2">
          {t("competitions.recap.next.when", { when: formatDateLong(next.first_at) })}
        </span>
      </p>
      <button
        type="button"
        onClick={onMatches}
        className="inline-flex min-h-11 items-center gap-1.5 rounded-md text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {t("competitions.recap.next.see")}
        <ArrowRight aria-hidden className="h-4 w-4" />
      </button>
    </Card>
  );
}

export function RecapTab({
  recap,
  current,
  tabs,
  onTab,
}: {
  recap: RoundRecap;
  /** The season in play of the league. */
  current: number | null;
  tabs: readonly CompetitionTab[];
  onTab: (tab: CompetitionTab) => void;
}) {
  const told = recap.matches.map(toldOf);
  const hits = hitsOf(told);
  const day = dayOf(recap.matches);
  const { biggest } = day;
  const right = hits ? t("competitions.recap.of", { n: hits.hits, of: hits.count }) : null;
  const aside = !!recap.eleven || !!recap.moves;
  return (
    <div className="space-y-4 sm:space-y-5" data-testid="round-recap" data-round={recap.round}>
      <section className="surface-pitch rounded-feature px-5 py-5 sm:px-6">
        <p className="text-overline text-primary">{title(recap, current)}</p>
        <h2 className="mt-1.5 text-balance font-display text-[1.375rem] font-bold leading-tight tracking-tight sm:text-2xl">
          {headline(recap, day)}
        </h2>
        <dl
          className={cn(
            "mt-4 grid gap-2 text-center sm:max-w-md",
            right ? "grid-cols-3" : "grid-cols-2",
          )}
        >
          <Figure value={String(day.goals)}>
            {t("competitions.recap.goals", { count: day.goals })}
          </Figure>
          <Figure value={biggest ? `${biggest.score.home}-${biggest.score.away}` : "–"}>
            {biggest
              ? t("competitions.recap.biggest", {
                  home: biggest.home.name,
                  away: biggest.away.name,
                })
              : t("competitions.recap.level")}
          </Figure>
          {right ? <Figure value={right}>{t("competitions.recap.right")}</Figure> : null}
        </dl>
      </section>
      <div className={cn("grid gap-4 sm:gap-5", aside && "lg:grid-cols-2 lg:items-start")}>
        <Panel title={t("competitions.recap.said.title")} note={right} testId="recap-told">
          {/* two by two where one column would leave a name far from its goals (a tablet) */}
          <ul className="@min-[42rem]:grid @min-[42rem]:grid-cols-2 @min-[42rem]:gap-x-8">
            {inOrder(told).map((x) => (
              <ToldRow key={x.match.id} told={x} />
            ))}
          </ul>
          <div className="mt-3 space-y-1 text-caption text-muted-foreground empty:hidden">
            {hits ? (
              <p>
                {t("competitions.recap.said.expected", { n: said(hits.expected) })}
                {hits.missedByDraw
                  ? ` ${t("competitions.recap.said.byDraw", { n: said(hits.missedByDraw) })}`
                  : null}
              </p>
            ) : null}
            {recap.moved > 0 ? (
              <p>{t("competitions.recap.moved", { count: recap.moved })}</p>
            ) : null}
          </div>
        </Panel>
        {aside ? (
          <div className="min-w-0 space-y-4 sm:space-y-5">
            {recap.eleven ? (
              <Panel
                title={t("competitions.recap.eleven.title")}
                note={t("competitions.recap.eleven.note")}
                testId="recap-eleven"
              >
                <Eleven eleven={recap.eleven} />
              </Panel>
            ) : null}
            {recap.moves ? (
              <Moves recap={recap} onTable={tabs.includes("table") ? () => onTab("table") : null} />
            ) : null}
          </div>
        ) : null}
      </div>
      {recap.next ? (
        <Next
          next={recap.next}
          same={stageOf(recap.next.round) === stageOf(recap.round)}
          onMatches={() => onTab("calendar")}
        />
      ) : null}
    </div>
  );
}
