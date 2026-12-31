/**
 * «El partido en una mirada» (UX-623; the owner's review of 31-dic-2026: an analysis of a thousand words and two hundred figures reads like a
 * report). Before the match, the Análisis opens with its five comparisons drawn: who wins, where each one is in the table, the last six, the
 * chances each makes and allows, and how they arrive. Every figure is one the page already had - the forecast, the reading's facts, the
 * match's table and its absences -; a comparison one of the sides lacks is left out. The words that explain them are folded under it.
 */
import { useId, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Loading } from "@/components/system/Loading";
import { TeamLogo } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import type { MatchReading } from "@/lib/api/v1/types_reading";
import { pct } from "@/lib/format";
import { t } from "@/lib/i18n";
import { localFixed } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { ThreeBar } from "@/product/forecasts/ForecastRow";
import { Often } from "@/product/forecasts/Often";
import { sharesOfMarket, type RowForecast } from "@/product/matches/rowForecast";
import { forecastWords } from "@/product/matches/RowMarks";
import { keyFigures, type FormLetter } from "@/product/reading/figuresModel";
import { distanceText, restText } from "@/product/reading/figuresText";
import { spotMapOfMatch } from "@/product/reading/spots";
import type { ReadingLoad } from "@/product/reading/useReading";
import { Card, SkeletonBlock } from "@/product/shared/States";
import { MARK_CLASS } from "@/product/shared/zoneMarkModel";
import type { MatchCtx } from "../context";
import {
  betterOf,
  chancesOf,
  ladderOf,
  missingOf,
  pointsOf,
  runOf,
  sharedTable,
  type Chances,
  type Ladder,
  type Missing,
} from "./glanceModel";

interface Team {
  name: string;
  logo: string | null | undefined;
}
interface Pair<T> {
  home: T;
  away: T;
}

function Row({
  label,
  note,
  testId,
  children,
}: {
  label: string;
  note?: ReactNode;
  testId: string;
  children: ReactNode;
}) {
  return (
    <section
      data-testid={`glance-${testId}`}
      className="border-t border-border py-4 first:border-t-0 first:pt-0 last:pb-0"
    >
      <div className="mb-2.5 flex items-baseline justify-between gap-3">
        <h3 className="text-sm font-semibold">{label}</h3>
        {note ? <span className="text-caption text-muted-foreground">{note}</span> : null}
      </div>
      {children}
    </section>
  );
}

function Winner({ of, teams }: { of: RowForecast; teams: Pair<Team> }) {
  const sides = [
    { side: "home", name: teams.home.name, place: "text-left" },
    { side: "draw", name: t("common.draw"), place: "text-center" },
    { side: "away", name: teams.away.name, place: "text-right" },
  ] as const;
  return (
    <>
      <ThreeBar of={of} className="h-2.5 gap-1" />
      <span className="sr-only">{forecastWords(of, teams.home.name, teams.away.name)}</span>
      <span aria-hidden className="mt-2 grid grid-cols-3 gap-3">
        {sides.map(({ side, name, place }) => (
          <span key={side} className={cn("min-w-0", place)}>
            <span
              className={cn(
                "numeric block text-lg font-bold leading-tight",
                side === of.top && "text-primary",
              )}
            >
              {pct(of[side], 0)}
            </span>
            <span className="block text-caption leading-tight text-muted-foreground [overflow-wrap:anywhere]">
              {name}
            </span>
          </span>
        ))}
      </span>
      <Often of={of} testId="glance-often" className="mt-3" />
    </>
  );
}

/** The size of a crest on the line, the room two of them need, and how wide the line is on the narrowest phone. */
const CREST = 28;
const ROOM = CREST + 2;
const NARROW = 280;

/**
 * Where the two crests stand: over their places, and when these are too near for both, each gives half of what is missing. Neither leaves
 * the line: the first of a table and the second stand side by side at its start.
 */
function standing(of: Ladder): Pair<string> {
  const n = of.steps.length;
  const push = Math.max(0, (ROOM - (Math.abs(of.home - of.away) / n) * NARROW) / 2);
  const over = (place: number) => ((place + 0.5) / n) * 100;
  const [low, high] = [Math.min(of.home, of.away), Math.max(of.home, of.away)];
  const half = CREST / 2;
  const first = `clamp(${half}px, calc(${over(low)}% - ${push}px), calc(100% - ${half + ROOM}px))`;
  const second = `clamp(${half + ROOM}px, calc(${over(high)}% + ${push}px), calc(100% - ${half}px))`;
  return of.home < of.away ? { home: first, away: second } : { home: second, away: first };
}

/** The table as a line of places, painted with what each one gives, and the two of the match on it. */
function LadderLine({ of, teams }: { of: Ladder; teams: Pair<Team> }) {
  const left = standing(of);
  return (
    <div aria-hidden>
      <div className="relative h-8">
        {(["home", "away"] as const).map((side) => (
          <span key={side} className="absolute top-0 -translate-x-1/2" style={{ left: left[side] }}>
            <TeamLogo src={teams[side].logo} name={teams[side].name} size={CREST} />
          </span>
        ))}
      </div>
      <div className="flex h-3 items-end gap-px">
        {of.steps.map((mark, i) => (
          <span
            key={i}
            data-mark={mark ?? undefined}
            className={cn(
              "flex-1 rounded-[2px]",
              i === of.home || i === of.away ? "h-3" : "h-1.5 opacity-60",
              mark ? MARK_CLASS[mark] : "bg-foreground/30",
            )}
          />
        ))}
      </div>
      {of.top || of.bottom ? (
        <div className="mt-1.5 flex justify-between gap-3 text-caption text-muted-foreground">
          <span>{of.top}</span>
          <span className="text-right">{of.bottom}</span>
        </div>
      ) : null}
    </div>
  );
}

interface Placed {
  rank: number;
  points: number;
  gap: string | null;
}

function Places({ of, teams }: { of: Pair<Placed>; teams: Pair<Team> }) {
  return (
    <div className="mt-2 grid grid-cols-2 gap-3 text-sm">
      {(["home", "away"] as const).map((side) => (
        <p key={side} className={cn("min-w-0", side === "away" && "text-right")}>
          <span className="block font-semibold [overflow-wrap:anywhere]">{teams[side].name}</span>
          <span className="block">
            {t("match.glance.place", {
              rank: t("match.keyFigures.rankValue", { rank: of[side].rank }),
              count: of[side].points,
            })}
          </span>
          {of[side].gap ? (
            <span className="block text-caption leading-snug text-muted-foreground">
              {of[side].gap}
            </span>
          ) : null}
        </p>
      ))}
    </div>
  );
}

const LETTER: Record<FormLetter, string> = {
  W: "bg-positive text-background",
  D: "bg-foreground/20 text-foreground",
  L: "bg-negative text-background",
};

function Run({ team, letters }: { team: Team; letters: readonly FormLetter[] }) {
  const { won, of } = pointsOf(letters);
  return (
    <div className="flex items-center gap-2.5">
      <TeamLogo src={team.logo} name={team.name} size={24} />
      <span className="sr-only">{team.name}: </span>
      <span className="flex gap-1 max-[359px]:gap-0.5">
        {letters.map((l, i) => (
          <span
            key={i}
            className={cn(
              "flex h-6 w-6 items-center justify-center rounded-md text-xs font-bold max-[359px]:h-5 max-[359px]:w-5",
              LETTER[l],
            )}
          >
            {t(`match.facts.formLetters.${l}`)}
          </span>
        ))}
      </span>
      <span className="ml-auto text-right text-sm leading-tight">
        <b className="numeric font-semibold">{won}</b>{" "}
        <span className="text-muted-foreground">{t("match.glance.formOf", { of })}</span>
      </span>
    </div>
  );
}

/** The two sides from the middle outwards, on one scale. */
function Butterfly({
  label,
  home,
  away,
  top,
  less = false,
}: {
  label: string;
  home: number;
  away: number;
  /** What the longest bar of the row's table is worth. */
  top: number;
  /** Less of it is better: what a side allows. */
  less?: boolean;
}) {
  const better = betterOf(home, away, less);
  const value = (side: "home" | "away", v: number) => (
    <span
      className={cn(
        "numeric",
        side === "away" && "text-right",
        better === side ? "font-bold" : "text-muted-foreground",
      )}
    >
      {localFixed(v, 2)}
    </span>
  );
  const bar = (side: "home" | "away", v: number) => (
    <span
      aria-hidden
      className={cn(
        "flex h-2.5 overflow-hidden bg-foreground/10",
        side === "home" ? "justify-end rounded-l-full" : "rounded-r-full",
      )}
    >
      <span
        className={cn(
          "h-full",
          side === "home" ? "rounded-l-full" : "rounded-r-full",
          better === side ? "bg-primary" : "bg-foreground/35",
        )}
        style={{ width: `${Math.min(100, (v / top) * 100)}%` }}
      />
    </span>
  );
  return (
    <div className="grid grid-cols-[2.2rem_minmax(0,1fr)_4.25rem_minmax(0,1fr)_2.2rem] items-center gap-2 text-sm">
      {value("home", home)}
      {bar("home", home)}
      <span className="text-center text-caption text-muted-foreground">{label}</span>
      {bar("away", away)}
      {value("away", away)}
    </div>
  );
}

function ChancesRows({ of, teams }: { of: Chances; teams: Pair<Team> }) {
  const top = Math.max(1.5, of.home.makes, of.home.allows, of.away.makes, of.away.allows) * 1.08;
  const xg = of.kind === "xg";
  return (
    <>
      <div className="mb-2 flex justify-between gap-3 text-caption font-semibold text-foreground-soft">
        <span className="min-w-0 [overflow-wrap:anywhere]">{teams.home.name}</span>
        <span className="min-w-0 text-right [overflow-wrap:anywhere]">{teams.away.name}</span>
      </div>
      <div className="space-y-2.5">
        <Butterfly
          label={t(xg ? "match.glance.makes" : "match.glance.scores")}
          home={of.home.makes}
          away={of.away.makes}
          top={top}
        />
        <Butterfly
          label={t(xg ? "match.glance.allows" : "match.glance.concedes")}
          home={of.home.allows}
          away={of.away.allows}
          top={top}
          less
        />
      </div>
    </>
  );
}

/** How a side gets to the match: who it is without, and how long it has rested. */
interface Arrival {
  missing: Missing | null;
  rest: string | null;
}

function Arrivals({ of, teams }: { of: Pair<Arrival>; teams: Pair<Team> }) {
  return (
    <div className="grid grid-cols-2 gap-3 text-sm">
      {(["home", "away"] as const).map((side) => {
        const { missing, rest } = of[side];
        return (
          <p key={side} className="min-w-0 rounded-field bg-elevated px-3 py-2.5">
            <span className="block text-caption text-muted-foreground [overflow-wrap:anywhere]">
              {teams[side].name}
            </span>
            {missing ? (
              <b className="block font-semibold">
                {[
                  missing.out > 0 ? t("match.absences.count", { count: missing.out }) : null,
                  missing.doubts > 0 ? t("match.glance.doubts", { count: missing.doubts }) : null,
                ]
                  .filter(Boolean)
                  .join(" · ") || t("match.glance.outNone")}
              </b>
            ) : null}
            {rest ? (
              <span className="block text-foreground-soft">
                {t("match.glance.rest", { days: rest })}
              </span>
            ) : null}
          </p>
        );
      })}
    </div>
  );
}

export function GlanceView({
  ctx,
  reading,
  forecast,
  loading = false,
}: {
  ctx: MatchCtx;
  reading: MatchReading | null;
  forecast: RowForecast | null;
  loading?: boolean;
}) {
  const titleId = useId();
  const { home, away } = ctx.match;
  const teams: Pair<Team> = {
    home: { name: home.name, logo: home.logo_url },
    away: { name: away.name, logo: away.logo_url },
  };
  const center = ctx.center.data;
  const lines = center?.standings.status === "ok" ? center.standings.data : [];
  const figures = reading ? keyFigures(reading, { home: home.name, away: away.name }) : null;
  const spots = spotMapOfMatch(lines, center?.standings_tables);
  const gap = (side: "home" | "away") => (figures ? distanceText(figures[side], spots) : null);
  const ladder = ladderOf(
    sharedTable(lines, center?.standings_tables, { home: home.id, away: away.id }),
  );
  const line = (side: "home" | "away") => lines.find((l) => l.side === side);
  const [h, a] = [line("home"), line("away")];
  const places: Pair<Placed> | null =
    h && a
      ? {
          home: { rank: h.rank, points: h.points, gap: gap("home") },
          away: { rank: a.rank, points: a.points, gap: gap("away") },
        }
      : null;
  const forms = center?.form.status === "ok" ? center.form.data : [];
  const run = (side: "home" | "away") =>
    runOf(
      forms.find((f) => f.side === side),
      line(side),
      figures?.[side] ?? null,
    );
  const [homeRun, awayRun] = [run("home"), run("away")];
  const runs = homeRun && awayRun ? { home: homeRun, away: awayRun } : null;
  const chances = chancesOf(figures?.home ?? null, figures?.away ?? null, lines);
  const absences = center?.absences.status === "ok" ? center.absences.data : null;
  const arrival = (side: "home" | "away"): Arrival => ({
    missing: absences ? missingOf(absences, side) : null,
    rest: figures ? restText(figures[side]) : null,
  });
  const arrivals = { home: arrival("home"), away: arrival("away") };
  const arrive = [arrivals.home, arrivals.away].some((x) => x.missing || x.rest);
  if (!loading && !forecast && !places && !runs && !chances && !arrive) return null;
  return (
    <Card as="div" className="px-4 py-4 sm:px-5 sm:py-5">
      <section aria-labelledby={titleId} data-testid="match-glance">
        <h2 id={titleId} className="mb-4 font-display text-lg font-semibold tracking-tight">
          {t("match.glance.title")}
        </h2>
        {loading ? (
          <Loading className="space-y-6">
            <SkeletonBlock className="h-20" />
            <SkeletonBlock className="h-28" />
            <SkeletonBlock className="h-20" />
            <SkeletonBlock className="h-20" />
            <SkeletonBlock className="h-24" />
          </Loading>
        ) : (
          <div>
            {forecast ? (
              <Row
                label={t("match.glance.winner")}
                note={forecast.preliminary ? t("match.forecast.short.preliminary") : null}
                testId="winner"
              >
                <Winner of={forecast} teams={teams} />
              </Row>
            ) : null}
            {places ? (
              <Row label={t("match.glance.table")} testId="table">
                {ladder ? <LadderLine of={ladder} teams={teams} /> : null}
                <Places of={places} teams={teams} />
              </Row>
            ) : null}
            {runs ? (
              <Row
                label={
                  runs.home.length === runs.away.length
                    ? t("match.glance.form", { count: runs.home.length })
                    : t("match.glance.formAny")
                }
                note={t("match.form.newestRight")}
                testId="form"
              >
                <div className="space-y-2.5">
                  <Run team={teams.home} letters={runs.home} />
                  <Run team={teams.away} letters={runs.away} />
                </div>
              </Row>
            ) : null}
            {chances ? (
              <Row
                label={t(chances.kind === "xg" ? "match.glance.chances" : "match.glance.goals")}
                note={
                  chances.kind === "xg" ? (
                    <>
                      <GlossaryTerm term="xg" /> {t("match.glance.chancesNote")}
                    </>
                  ) : (
                    t("match.glance.goalsNote")
                  )
                }
                testId="chances"
              >
                <ChancesRows of={chances} teams={teams} />
              </Row>
            ) : null}
            {arrive ? (
              <Row label={t("match.glance.arrive")} testId="arrive">
                <Arrivals of={arrivals} teams={teams} />
              </Row>
            ) : null}
          </div>
        )}
      </section>
    </Card>
  );
}

export function Glance({ ctx, load }: { ctx: MatchCtx; load: ReadingLoad }) {
  const preview = usePreviewParam();
  const q = useQuery(live.matchForecast(ctx.fixtureId, preview));
  const markets = q.data?.data?.forecast;
  return (
    <GlanceView
      ctx={ctx}
      reading={
        load.status === "success" && load.envelope.status === "ok" ? load.envelope.data : null
      }
      forecast={sharesOfMarket(
        markets?.status === "ok" ? markets.data.find((m) => m.market === "1X2") : undefined,
      )}
      loading={q.isPending || load.status === "pending" || ctx.center.loading}
    />
  );
}
