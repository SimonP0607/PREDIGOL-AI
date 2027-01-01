/**
 * One match of Inicio (plan UX, A9 and A13; section 24): when - the hour in the reader's zone, the minute while it is played
 * or its final state -, who, the score, where it comes from and why it is shown («Sigues a Nacional», «Tu liga» or
 * «Sugerida»: plan section 38, every personalised item says why), PrediGol's forecast labelled («estimación preliminar» where it is
 * the model's own number) and one line of its reading. A match that starts within the hour says in how many minutes. The whole row
 * opens the match - a result, its Postpartido -; a figure's help opens with a tap without opening it (A1).
 */
import { Link } from "@tanstack/react-router";
import { hintProps } from "@/components/system/tapHint";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { termShort } from "@/lib/glossary";
import { t } from "@/lib/i18n";
import { fmtPct } from "@/lib/i18n/format";
import { formatDate, relativeDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import type { TodayMatch } from "@/lib/api/v1/types_today";
import { RowClock } from "@/product/matches/MatchRow";
import { rowClock } from "@/product/matches/status";
import { factText } from "@/product/reading/text";
import { Hour } from "@/product/shared/Hour";
import { whole } from "@/product/shared/whole";
import { inPlay, minutesTo, phaseOf, played } from "./today";
import { WhyChip } from "@/product/favorites/WhyChip";
import type { Why } from "./why";

function dayLabel(at: string, now: number): string | null {
  const rel = relativeDay(at, undefined, now);
  if (rel === "today") return null;
  if (rel === "tomorrow") return t("common.day.tomorrow");
  if (rel === "yesterday") return t("common.day.yesterday");
  return formatDate(at);
}

/** «en 25 min», under the hour of a match that starts within the hour (UX-506). */
export function Soon({ at, now }: { at: string; now: number }) {
  const left = minutesTo(at, now);
  if (left === null) return null;
  return (
    <span className="mt-0.5 text-caption font-medium text-primary" data-testid="kickoff-soon">
      {t("home.today.soon", { count: left })}
    </span>
  );
}

function When({ m, now, named }: { m: TodayMatch; now: number; named: boolean }) {
  if (inPlay(m, now)) {
    return <RowClock {...rowClock(m.status, m.elapsed, m.extra)} />;
  }
  const phase = phaseOf(m, now);
  if (phase === "finished") {
    // «Final», «Final (prór.)» or «Final (pen.)», and the shoot-out when there was one (the same words as the match list).
    const pens =
      m.pens_home != null && m.pens_away != null ? { home: m.pens_home, away: m.pens_away } : null;
    return (
      <span className="flex flex-col leading-tight">
        <span className="text-xs font-medium text-muted-foreground">
          {t(`matches.clock.${m.status === "AET" || m.status === "PEN" ? m.status : "FT"}`)}
        </span>
        {pens ? (
          <span className="numeric text-micro text-subtle-foreground">
            {t("matches.row.pens", pens)}
          </span>
        ) : null}
      </span>
    );
  }
  const day = named ? null : dayLabel(m.kickoff_at, now);
  const off = phase !== "scheduled";
  return (
    <span className="flex flex-col leading-tight">
      <span
        className={cn(
          "numeric text-sm font-semibold",
          off && "text-subtle-foreground line-through",
        )}
      >
        <Hour at={m.kickoff_at} />
      </span>
      {day ? <span className="mt-0.5 text-caption text-muted-foreground">{day}</span> : null}
      {off ? (
        <span className="mt-0.5 text-caption text-warning">{t(`common.status.${phase}`)}</span>
      ) : (
        <Soon at={m.kickoff_at} now={now} />
      )}
    </span>
  );
}

/** «Pronóstico: gana Nacional · 52 %», labelled when uncalibrated. */
export function ForecastLine({ m }: { m: TodayMatch }) {
  const f = m.forecast;
  if (!f) return null;
  const team = f.outcome === "home" ? m.home.name : f.outcome === "away" ? m.away.name : "";
  return (
    <p
      className="text-caption leading-relaxed"
      data-testid="today-forecast"
      data-outcome={f.outcome}
    >
      {/* one line of words: with a long name the figure goes on after its last word, not alone below it (UX-612) */}
      <span className="font-medium text-foreground/90" {...hintProps(termShort("forecast"))}>
        {t(`home.today.forecast.${f.outcome}`, { team })}
      </span>{" "}
      <span className="numeric whitespace-nowrap font-semibold text-foreground">
        {fmtPct(f.probability, 0)}
      </span>
      {f.calibrated ? null : (
        <>
          {" "}
          <span
            {...hintProps(termShort("calibrated"))}
            data-testid="today-uncalibrated"
            className="ml-0.5 inline-block whitespace-nowrap rounded-full border border-border-strong bg-elevated px-1.5 font-medium leading-normal text-muted-foreground"
          >
            {t("home.today.uncalibrated")}
          </span>
        </>
      )}
    </p>
  );
}

export function TodayRow({
  m,
  now,
  why = null,
  line = m.headline ? factText(m.headline) : null,
  dayNamed = false,
}: {
  m: TodayMatch;
  now: number;
  /** Why it is on Inicio (plan section 38: every personalised item says why); nothing for the rest of the board. */
  why?: Why | null | undefined;
  /** One sentence of the match: its reading's, unless the block brings its own. */
  line?: string | null | undefined;
  /** The list already says the day (`Próximos partidos`): the row only says the hour. */
  dayNamed?: boolean;
}) {
  const over = played(m, now);
  const score =
    (inPlay(m, now) || over) && m.goals_home !== null && m.goals_away !== null
      ? { home: m.goals_home, away: m.goals_away }
      : null;
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(m.fixture_id) }}
      // a result opens its Postpartido, as «Últimos resultados» does
      {...(over ? { hash: "postmatch" } : {})}
      data-testid="today-row"
      data-fixture={m.fixture_id}
      className="flex h-full items-start gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring max-[299px]:gap-2 max-[299px]:px-3 sm:px-5"
    >
      <div className="w-14 shrink-0 pt-0.5">
        <When m={m} now={now} named={dayNamed} />
      </div>
      <div className="min-w-0 flex-1 space-y-1.5">
        <Matchup
          home={{ name: m.home.name, logo: m.home.logo_url }}
          away={{ name: m.away.name, logo: m.away.logo_url }}
          score={score}
          live={inPlay(m, now)}
          size={18}
          strong={false}
          className="font-medium"
        />
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-caption">
          <CompetitionTag
            name={m.competition.name}
            logo={m.competition.logo_url}
            flag={m.competition.flag_url}
            country={m.competition.country}
            size={12}
            className="min-w-0"
          />
          {why ? <WhyChip why={why} /> : null}
        </div>
        {over ? null : <ForecastLine m={m} />}
        {line && !over ? (
          <p className="text-xs leading-snug text-muted-foreground" data-testid="today-headline">
            {whole(line)}
          </p>
        ) : null}
      </div>
    </Link>
  );
}
