/**
 * «Campeón» in the summary of a competition whose title is decided by a final (UX-629): who won it and how, until the competition is played again.
 * Without it the page of a league between two seasons told its last numbered match day and never who was champion. Under it, what PrediGol
 * had said of each match of the final beside what happened, as of every match day (UX-625).
 */
import { Trophy } from "lucide-react";
import { Link } from "@tanstack/react-router";
import { TeamLogo } from "@/components/football/Logos";
import type { Champion } from "@/lib/api/v1/types_champion";
import type { RecapMatch } from "@/lib/api/v1/types_round_recap";
import { formatDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import { stageLabel } from "@/product/shared/rounds";
import { tournamentOf, wayOf } from "./championModel";
import { Next, Panel, ToldRow } from "./RecapTab";
import { toldOf } from "./recapModel";
import { t } from "./text";

/** «Ida · 13 dic»; of one that went beyond the ninety minutes, that its score is the one they ended with. */
function caption(match: RecapMatch, index: number, legs: number): string {
  const leg =
    legs === 2 ? `${t(index === 0 ? "match.tie.firstLeg" : "match.tie.secondLeg")} · ` : "";
  const beyond = match.score.et_home !== null ? ` · ${t("competitions.champion.ninety")}` : "";
  return `${leg}${formatDay(match.kickoff_at)}${beyond}`;
}

export function ChampionBlock({
  told,
  onMatches,
  last,
}: {
  told: Champion;
  onMatches: () => void;
  /** Nothing of the summary comes after it: it says what comes next. */
  last: boolean;
}) {
  const { champion, runner_up: second } = told;
  const tournament = tournamentOf(told.round);
  const { key, score, pens } = wayOf(told);
  return (
    <>
      <div className="grid gap-4 sm:gap-5 lg:grid-cols-2">
        <section
          className="surface-pitch flex min-w-0 flex-col justify-center rounded-feature px-5 py-5 sm:px-6"
          data-testid="champion"
          data-round={told.round}
        >
          <p className="flex items-center gap-1.5 text-overline text-primary">
            <Trophy aria-hidden className="h-4 w-4 shrink-0 text-gold" />
            {tournament
              ? t("competitions.champion.ofTournament", {
                  tournament: stageLabel(tournament),
                  season: told.season,
                })
              : t("competitions.champion.ofSeason", { season: told.season })}
          </p>
          <div className="mt-3 flex items-center gap-4">
            <TeamLogo src={champion.logo_url} name={champion.name} size={56} />
            <div className="min-w-0">
              <h2 className="font-display text-[1.375rem] font-bold leading-tight tracking-tight sm:text-2xl">
                <Link
                  to="/teams/$teamId"
                  params={{ teamId: String(champion.id) }}
                  className="rounded-md [overflow-wrap:anywhere] hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {champion.name}
                </Link>
              </h2>
              <p className="mt-1 text-sm leading-snug text-foreground-soft">
                {t(`competitions.champion.won.${key}`, { second: second.name, score, pens })}
              </p>
            </div>
          </div>
        </section>
        <Panel title={t("competitions.champion.final")} testId="champion-told">
          {/* its two matches side by side where one column would leave a name far from its goals (a tablet) */}
          <ul
            className={cn(
              told.matches.length > 1 &&
                "@min-[42rem]:grid @min-[42rem]:grid-cols-2 @min-[42rem]:gap-x-8",
            )}
          >
            {told.matches.map((m, i) => (
              <ToldRow key={m.id} told={toldOf(m)} caption={caption(m, i, told.matches.length)} />
            ))}
          </ul>
        </Panel>
      </div>
      {last && told.next ? <Next next={told.next} same={false} onMatches={onMatches} /> : null}
    </>
  );
}
