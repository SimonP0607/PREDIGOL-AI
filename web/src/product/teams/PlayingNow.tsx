/**
 * «En vivo», over the club's next match (UX-608): while its team was in the 40th minute of a final, its page said only «Próximo partido:
 * domingo». The card of the next match with the score in the circle, where the hour goes, and its minute under it.
 */
import { Link } from "@tanstack/react-router";
import { TeamName } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { LiveMinute } from "@/product/shared/Bits";
import { matchHead } from "./matchHead";
import type { Playing } from "./playing";

/** The score of a match in play, said whole to who does not see it; nothing while it is not known. */
export function LiveScore({
  playing: { match: m, score },
  className,
}: {
  playing: Playing;
  className?: string;
}) {
  if (!score) return null;
  return (
    <p className={cn("numeric whitespace-nowrap font-display leading-none", className)}>
      <span className="sr-only">
        {t("match.header.scoreAria", {
          home: m.home.name,
          away: m.away.name,
          homeGoals: score.home,
          awayGoals: score.away,
        })}
      </span>
      <span aria-hidden>
        {score.home}
        <span className="text-subtle-foreground"> – </span>
        {score.away}
      </span>
    </p>
  );
}

export function PlayingNow({ playing, teamId }: { playing: Playing; teamId: number }) {
  const { match: m, seen } = playing;
  return (
    <div className="space-y-3" data-testid="profile-playing">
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
          </div>
          <div className="flex h-32 w-32 shrink-0 flex-col items-center justify-center gap-2 rounded-full border border-primary/30 text-center max-[339px]:h-auto max-[339px]:w-full max-[339px]:flex-row max-[339px]:justify-start max-[339px]:rounded-none max-[339px]:border-0 sm:h-36 sm:w-36">
            <LiveScore playing={playing} className="text-[1.75rem] font-extrabold sm:text-[2rem]" />
            <LiveMinute status={seen.status} elapsed={seen.elapsed} extra={seen.extra} />
          </div>
        </div>
      </div>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(m.id) }}
        data-testid="profile-playing-match"
        className="flex h-11 items-center justify-center rounded-xl bg-primary px-4 text-sm font-semibold text-primary-foreground hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {t("profiles.goToMatch")}
      </Link>
    </div>
  );
}
