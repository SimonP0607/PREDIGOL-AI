/** Up to six matches in play, as small score tiles that open the match. */
import { countryLabel } from "@/product/matches/country";
import { Link } from "@tanstack/react-router";
import { Radio } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatRelative, formatTime } from "@/lib/time";
import type { Section } from "@/lib/api/v1/types";
import type { LiveMatch } from "@/lib/api/v1/types_center";
import { CompetitionTag, TeamLogo } from "@/components/football/Logos";
import { MatchClock } from "@/product/live/LiveCard";
import { GoalDigit } from "@/product/shared/GoalDigit";
import { SectionHeader } from "@/product/shared/States";
import { emptyReason } from "@/product/shared/markets";

/** The two feeds name the same states differently ("NS" / "Not Started", "FT" / "Match Finished"). */
const NOT_STARTED = new Set(["NS", "TBD", "Not Started"]);
const FINISHED = new Set(["FT", "AET", "PEN", "Match Finished", "Finished", "Ended"]);

function MatchState({ m }: { m: LiveMatch }) {
  if (NOT_STARTED.has(m.status)) {
    return (
      <span
        title={t("home.live.notStarted")}
        className="numeric shrink-0 rounded-md border border-border-strong px-1.5 py-0.5 text-xs text-muted-foreground"
      >
        {formatTime(m.kickoff_at)}
      </span>
    );
  }
  if (FINISHED.has(m.status)) {
    return (
      <span className="shrink-0 rounded-md border border-border-strong px-1.5 py-0.5 text-xs font-semibold text-muted-foreground">
        {t("home.live.finished")}
      </span>
    );
  }
  // In play, the pill /live shows (Descanso, Penales, Pausa, Suspendido...): the minute alone read "120'" in a
  // shoot-out and "61'" for a suspended match.
  return <MatchClock m={m} className="shrink-0" />;
}

function TeamLine({
  name,
  logo,
  goals,
  lead,
}: {
  name: string;
  logo: string | null | undefined;
  goals: number | null;
  /** 1 ahead, -1 behind, 0 level or unknown. */
  lead: number;
}) {
  return (
    <div className="flex items-center gap-2">
      <TeamLogo src={logo} name={name} size={20} />
      {/* The whole name, wrapping: two tiles side by side on a phone left "New E…" and "Americ…" (audit, live). */}
      <span
        data-testid="team-name"
        className={cn(
          "min-w-0 flex-1 break-words text-sm leading-snug [overflow-wrap:anywhere]",
          lead > 0 ? "font-semibold text-foreground" : lead < 0 ? "text-muted-foreground" : "",
        )}
      >
        {name}
      </span>
      <GoalDigit
        value={goals}
        className={cn(
          "numeric w-5 shrink-0 text-right text-base font-semibold",
          lead < 0 && "text-muted-foreground",
        )}
      >
        {goals ?? "–"}
      </GoalDigit>
    </div>
  );
}

function LiveTile({ m }: { m: LiveMatch }) {
  // Before kick-off the feeds' "0-0" is no score: "–" beside each team, the kick-off time in the corner.
  const pre = NOT_STARTED.has(m.status);
  const gh = pre ? null : m.goals_home;
  const ga = pre ? null : m.goals_away;
  const lead = gh !== null && ga !== null ? Math.sign(gh - ga) : 0;
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(m.fixture_id) }}
      data-testid="live-tile"
      className="block h-full rounded-xl border border-border bg-card p-3 transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:p-3.5"
    >
      <div className="flex items-center justify-between gap-2 text-caption max-[299px]:flex-wrap">
        <CompetitionTag
          name={m.competition}
          logo={m.competition_logo}
          flag={m.competition_flag}
          country={countryLabel(m.country, m.country_code) ?? m.country}
          size={14}
          className="min-w-0"
        />
        <MatchState m={m} />
      </div>
      <div className="mt-3 space-y-2">
        <TeamLine name={m.home.name} logo={m.home.logo_url} goals={gh} lead={lead} />
        <TeamLine name={m.away.name} logo={m.away.logo_url} goals={ga} lead={-lead} />
      </div>
    </Link>
  );
}

export function LiveTiles({
  section,
  liveAt,
  elsewhere = false,
}: {
  section: Section<LiveMatch[]>;
  liveAt: string | null | undefined;
  /** «Partidos relevantes» already shows matches in play: an empty «En vivo» then is not «nothing in play» and stays out. */
  elsewhere?: boolean;
}) {
  const matches = section.data.slice(0, 6);
  if (matches.length === 0 && elsewhere) return null;
  return (
    <section data-testid="home-live">
      <SectionHeader
        title={t("home.live.title")}
        subtitle={
          matches.length > 0 && liveAt
            ? t("home.live.updated", { when: formatRelative(liveAt) })
            : undefined
        }
        icon={<Radio aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
        action={{ label: t("common.seeAll"), to: "/live" }}
      />
      {matches.length === 0 ? (
        <p
          data-empty-state
          className="mt-3 flex items-center gap-2.5 rounded-xl border border-border bg-card px-4 py-3 text-sm text-muted-foreground"
        >
          <Radio aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
          {emptyReason(section.reason) || t("home.live.empty")}
        </p>
      ) : (
        // A row that slides on a phone (plan de Inicio, 4.1), each tile wide enough for the whole of both names - two side by
        // side squeezed the competition into a column of letters at 320 px - and a grid from the tablet up.
        <ul
          data-testid="live-tiles"
          className="-mx-4 mt-3 flex snap-x snap-mandatory scroll-px-4 gap-2.5 overflow-x-auto px-4 pb-1 [scrollbar-width:none] sm:mx-0 sm:grid sm:grid-cols-2 sm:gap-3 sm:overflow-visible sm:px-0 sm:pb-0 @5xl:grid-cols-3 [&::-webkit-scrollbar]:hidden"
        >
          {matches.map((m) => (
            <li
              key={m.fixture_id}
              className="w-[82%] max-w-[19rem] shrink-0 snap-start sm:w-auto sm:max-w-none"
            >
              <LiveTile m={m} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
