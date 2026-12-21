/**
 * A player's summary from the line-ups or the absences (REVIEW PREDIGOL, point 7): who he is for his team -
 * his season in this competition, as the provider aggregates it ("started 7 of 8") - and what he did in this
 * match. A tap on the name opens it; the admin also gets the link to the full research page.
 */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { useProfilesOpen } from "@/lib/auth/AuthProvider";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { t, translateOr } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";
import type { MatchPlayerSeason, PlayerLine } from "@/lib/api/v1/types_center";
import { PlayerPhoto } from "@/components/football/Logos";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { FollowPlayer } from "@/product/favorites/FollowExtras";
import { t as ts } from "@/product/shared/matchSheetsText";
import { fmtDecimal } from "./model";

function Stat({ label, value }: { label: string; value: number | null | undefined }) {
  return (
    <div className="min-w-0 rounded-md border border-border/70 bg-elevated/40 px-2 py-1.5 text-center">
      <dt className="break-words text-micro leading-tight text-subtle-foreground">{label}</dt>
      <dd className="numeric text-sm font-semibold">{value ?? "—"}</dd>
    </div>
  );
}

/**
 * What he did in this match (lámina J05; UX-341), first when the match is played: started or came on and his minutes, the provider's
 * rating, and his figures - a goalkeeper's saves only for the one who kept goal, never a «0 paradas» for an outfield player.
 */
export function ThisMatch({ line }: { line: PlayerLine }) {
  const keeper = (line.position_played ?? "").toUpperCase() === "G";
  const cards =
    line.yellow_cards === null && line.red_cards === null
      ? null
      : (line.yellow_cards ?? 0) + (line.red_cards ?? 0);
  return (
    <div data-testid="player-this-match">
      <h4 className="mb-1.5 text-label text-subtle-foreground">
        {t("match.playerCard.thisMatch")}
      </h4>
      {line.minutes !== null && line.substitute !== null ? (
        <p className="numeric mb-1.5 text-caption text-muted-foreground">
          {ts(
            line.substitute ? "matchsheets.playerCard.cameOn" : "matchsheets.playerCard.started",
            {
              minutes: line.minutes,
            },
          )}
        </p>
      ) : null}
      <dl className="grid grid-cols-3 gap-1.5">
        <Stat label={t("match.playerCard.minutes")} value={line.minutes} />
        <Stat label={t("match.playerCard.goals")} value={line.goals} />
        <Stat label={t("match.playerCard.assists")} value={line.assists} />
        <Stat label={ts("matchsheets.playerCard.shots")} value={line.shots} />
        <Stat label={ts("matchsheets.playerCard.shotsOn")} value={line.shots_on} />
        {keeper ? (
          <Stat label={ts("matchsheets.playerCard.saves")} value={line.saves} />
        ) : (
          <Stat label={ts("matchsheets.playerCard.keyPasses")} value={line.key_passes} />
        )}
        {cards !== null && cards > 0 ? (
          <Stat label={t("match.playerCard.cards")} value={cards} />
        ) : null}
      </dl>
      {line.rating ? (
        <p className="numeric mt-1 text-caption text-muted-foreground">
          {t("match.playerCard.rating", { value: fmtDecimal(Number(line.rating), 1) })}
        </p>
      ) : null}
      <p className="mt-1 text-micro text-subtle-foreground">
        {ts("matchsheets.playerCard.matchSource")}
      </p>
    </div>
  );
}

/** "3 PJ · 2 de titular · 1 goles" under an absent player's name; null without a season. */
export function SeasonLine({ season }: { season: MatchPlayerSeason | null | undefined }) {
  if (!season) return null;
  return (
    <span className="block text-caption leading-snug tabular-nums text-muted-foreground">
      {t("match.absences.seasonLine", {
        apps: season.appearances ?? 0,
        starts: season.lineups ?? 0,
        goals: season.goals ?? 0,
      })}
      {season.team_matches
        ? ` · ${t("match.absences.seasonShare", { starts: season.lineups ?? 0, team: season.team_matches })}`
        : ""}
    </span>
  );
}

export function PlayerSummary({
  name,
  photo,
  position,
  season,
  competition,
  line,
  playerId,
  admin,
  className,
  children,
}: {
  name: string | null;
  photo?: string | null | undefined;
  position?: string | null | undefined;
  season: MatchPlayerSeason | null | undefined;
  competition?: string | null | undefined;
  /** His numbers in this match, once played. */
  line?: PlayerLine | null | undefined;
  playerId: number | null;
  admin: boolean;
  className?: string | undefined;
  children: ReactNode;
}) {
  // the reader's profile of the player (UX-156) while FBI_PROFILES is on; otherwise the console's page, for the admin
  const profiles = useProfilesOpen();
  const label = name ?? t("match.events.unknownPlayer");
  const pos = position ? translateOr(`match.lineups.position.${position}`, position) : null;
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label={t("match.playerCard.open", { name: label })}
          data-testid="player-summary"
          className={cn(
            "min-w-0 rounded text-left hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
            className,
          )}
        >
          {children}
        </button>
      </PopoverTrigger>
      <PopoverContent
        className="max-h-[var(--radix-popover-content-available-height)] w-72 space-y-3 overflow-y-auto p-3"
        align="start"
        data-testid="player-summary-card"
      >
        <div className="flex items-center gap-2.5">
          <PlayerPhoto src={photo ?? null} name={label} size={40} />
          <div className="min-w-0">
            <p className="truncate font-display text-sm font-semibold">{label}</p>
            {pos ? <p className="text-caption text-muted-foreground">{pos}</p> : null}
          </div>
        </div>
        <FollowPlayer id={playerId} name={label} />
        {line ? <ThisMatch line={line} /> : null}
        <div>
          <h4 className="mb-1.5 text-label text-subtle-foreground">
            {competition
              ? t("match.playerCard.title", { competition })
              : t("match.playerCard.titleGeneric")}
          </h4>
          {season ? (
            <>
              <dl className="grid grid-cols-3 gap-1.5">
                <Stat label={t("match.playerCard.apps")} value={season.appearances} />
                <Stat label={t("match.playerCard.starts")} value={season.lineups} />
                <Stat label={t("match.playerCard.minutes")} value={season.minutes} />
                <Stat label={t("match.playerCard.goals")} value={season.goals} />
                <Stat label={t("match.playerCard.assists")} value={season.assists} />
                <Stat
                  label={t("match.playerCard.cards")}
                  value={
                    season.yellow_cards === null && season.red_cards === null
                      ? null
                      : (season.yellow_cards ?? 0) + (season.red_cards ?? 0)
                  }
                />
              </dl>
              {season.team_matches ? (
                <p className="numeric mt-1.5 text-caption text-muted-foreground">
                  {t("match.absences.seasonShare", {
                    starts: season.lineups ?? 0,
                    team: season.team_matches,
                  })}
                </p>
              ) : null}
              <p className="mt-1 text-micro text-subtle-foreground">
                {t("match.playerCard.source", { when: formatRelative(season.observed_at) })}
              </p>
            </>
          ) : (
            <p className="text-caption text-muted-foreground">{t("match.playerCard.none")}</p>
          )}
        </div>
        {profiles && playerId !== null ? (
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            <Link
              to="/players/$playerId"
              params={{ playerId: String(playerId) }}
              className="inline-flex min-h-9 items-center gap-0.5 text-xs font-medium text-primary hover:underline pointer-coarse:min-h-11"
              data-testid="player-profile-link"
            >
              {t("match.playerCard.profile")}
              <ChevronRight aria-hidden className="h-3.5 w-3.5" />
            </Link>
            {/* lámina J05: «Sus partidos», the profile's matches (UX-341) */}
            <Link
              to="/players/$playerId"
              params={{ playerId: String(playerId) }}
              search={{ tab: "matches" } as never}
              className="inline-flex min-h-9 items-center gap-0.5 text-xs font-medium text-primary hover:underline pointer-coarse:min-h-11"
              data-testid="player-matches-link"
            >
              {ts("matchsheets.playerCard.matches")}
              <ChevronRight aria-hidden className="h-3.5 w-3.5" />
            </Link>
          </div>
        ) : admin && playerId !== null ? (
          <Link
            to="/admin/players/$playerId"
            params={{ playerId: String(playerId) }}
            className="inline-flex items-center gap-0.5 text-xs font-medium text-primary hover:underline"
          >
            {t("match.playerCard.fullPage")}
            <ChevronRight aria-hidden className="h-3.5 w-3.5" />
          </Link>
        ) : null}
      </PopoverContent>
    </Popover>
  );
}
