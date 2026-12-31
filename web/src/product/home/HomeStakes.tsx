/**
 * What Inicio's matches in play and to come share (plan de Inicio, 3.1b): the sentences of why a match is worth a look, whose reasons the
 * server chose (./homeReason.ts words them) - a final, a second leg and how the tie goes, a fight for the title, Europe, relegation
 * or promotion, a comeback -, and the row of a match in play. A match with no reason has no sentence: nothing is made up to fill it.
 */
import { Link } from "@tanstack/react-router";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { formatDate, formatTime, relativeDay } from "@/lib/time";
import type { LiveMatch } from "@/lib/api/v1/types_center";
import type { HomeReason } from "@/lib/api/v1/types_product";
import { countryLabel } from "@/product/matches/country";
import { MatchClock } from "@/product/live/LiveCard";
import { whole } from "@/product/shared/whole";
import { reasonText } from "./homeReason";

/** The sentences of a match's reasons: the ones the client can word, in the server's order. */
export function linesOf(reasons: readonly HomeReason[]): string[] {
  return reasons.map(reasonText).filter((x): x is string => x !== null);
}

export function Reasons({ reasons }: { reasons: readonly HomeReason[] }) {
  const lines = linesOf(reasons);
  if (lines.length === 0) return null;
  return (
    <ul className="space-y-1 border-l-2 border-primary/30 pl-2.5" data-testid="reason-lines">
      {lines.map((line) => (
        <li key={line} className="text-xs leading-snug text-muted-foreground">
          {line}
        </li>
      ))}
    </ul>
  );
}

/** The feeds name a match that has not begun in two ways ("NS" / "Not Started"): its "0-0" is no score. */
const NOT_STARTED = new Set(["NS", "TBD", "Not Started"]);

/** A match in play: its two teams with the score and the minute beside it, where it is played and, when there is one, why it is worth a look. */
export function LiveRow({
  m,
  reasons = [],
  analysis = null,
}: {
  m: LiveMatch;
  reasons?: HomeReason[];
  analysis?: string | null;
}) {
  const score =
    !NOT_STARTED.has(m.status) && m.goals_home !== null && m.goals_away !== null
      ? { home: m.goals_home, away: m.goals_away }
      : null;
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(m.fixture_id) }}
      data-testid="live-row"
      data-fixture={m.fixture_id}
      className="flex h-full items-start gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring max-[299px]:gap-2 max-[299px]:px-3 sm:px-5"
    >
      <div className="min-w-0 flex-1 space-y-1.5">
        {/* Second audit: the live minute goes beside the score, not in a column of its own. */}
        <div className="flex flex-wrap items-start gap-2">
          <Matchup
            home={{ name: m.home.name, logo: m.home.logo_url }}
            away={{ name: m.away.name, logo: m.away.logo_url }}
            score={score}
            live
            size={18}
            strong={false}
            // «Descanso» goes under the names when it would leave them no room (UX-482): the crest, the goals and «Mönchengladbach» are 176 px
            className="min-w-0 flex-1 basis-44 font-medium"
          />
          <div className="shrink-0 pt-0.5" data-testid="live-clock">
            <MatchClock m={m} />
          </div>
        </div>
        <CompetitionTag
          name={m.competition}
          logo={m.competition_logo}
          flag={m.competition_flag}
          country={countryLabel(m.country, m.country_code) ?? m.country}
          size={12}
          className="min-w-0 text-caption"
        />
        <Reasons reasons={reasons} />
        {analysis ? (
          <p className="text-xs leading-snug text-muted-foreground" data-testid="live-analysis">
            {whole(analysis)}
          </p>
        ) : null}
      </div>
    </Link>
  );
}

/** «Hoy · 21:00», «Mañana · 03:00» or the date, then the hour. */
export function kickoffAt(at: string, now: number = Date.now()): string {
  const rel = relativeDay(at, undefined, now);
  const day =
    rel === "today"
      ? t("common.day.today")
      : rel === "tomorrow"
        ? t("common.day.tomorrow")
        : formatDate(at);
  return `${day} · ${formatTime(at)}`;
}
