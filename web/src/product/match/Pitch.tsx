/**
 * The formations on a pitch (Alineaciones): each starter at the box the team sheet declares - the nominal position of the formation,
 * not where he played. Moved out of `LineupsTab.tsx` unchanged so the layers of PM-10-04 (UX-176) draw on the same pitch; a marker
 * carries the rating by default or a layer's figure.
 */
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { t, translateOr } from "@/lib/i18n";
import type { LineupPlayer, Side, TeamLineup } from "@/lib/api/v1/types_center";
import type { TeamRef } from "@/lib/api/v1/types";
import { fmtDecimal, pitchMinHeight, pitchName, pitchSpots, type PitchSpot } from "./model";
import { plainName } from "@/lib/plainName";

function position(code: string | null): string {
  return code ? translateOr(`match.lineups.position.${code}`, code) : "—";
}

/** One part of the lines, as wide as the pitch and held to its end or its middle: a taller pitch gets more grass, not an oval circle. */
function Lines({ at, children }: { at: "Min" | "Mid" | "Max"; children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 68 105"
      preserveAspectRatio={`xMidY${at} meet`}
      className="absolute inset-0 h-full w-full"
      fill="none"
      stroke="currentColor"
      strokeWidth={0.35}
    >
      {children}
    </svg>
  );
}

function PitchLines() {
  return (
    <div aria-hidden className="absolute inset-0 text-primary/25">
      {/* padding in % is always of the width: the same margin on the four sides */}
      <div className="absolute inset-0 p-[1.3%]">
        <div className="h-full w-full rounded-[2px] border-[1.75px] border-current" />
      </div>
      <Lines at="Min">
        <path d="M13.84 1.2v16.3h40.32V1.2" />
        <path d="M24.84 1.2v5.3h18.32V1.2" />
        <path d="M26.7 17.5a9.15 9.15 0 0 0 14.6 0" />
      </Lines>
      <Lines at="Mid">
        <path d="M1.2 52.5h65.6" />
        <circle cx="34" cy="52.5" r="9.15" />
        <circle cx="34" cy="52.5" r="0.5" fill="currentColor" />
      </Lines>
      <Lines at="Max">
        <path d="M13.84 103.8V87.5h40.32v16.3" />
        <path d="M24.84 103.8v-5.3h18.32v5.3" />
        <path d="M26.7 87.5a9.15 9.15 0 0 1 14.6 0" />
      </Lines>
    </div>
  );
}

/** What a marker carries beside the shirt number: the rating by default, or a layer's figure (PM-10-04). */
export interface MarkerBadge {
  text: string;
  /** «best»: the gold edge of the side's highest rating; the cards' colours; «soft»: his side's colour on its edge alone (UX-540). */
  tone?: "best" | "yellow" | "red" | "soft" | undefined;
}

const BADGE_TONE: Record<Exclude<NonNullable<MarkerBadge["tone"]>, "soft">, string> = {
  best: "gold-ring bg-gold-soft text-gold-strong",
  yellow: "border-warning/60 bg-warning-soft text-warning",
  red: "border-negative/60 bg-negative/18 text-negative",
};

/** A player's marker with his card one tap away (lámina J05; UX-345): the marker goes in, the button that opens the card comes out. */
export type CardOf = (p: LineupPlayer, side: Side, marker: ReactNode) => ReactNode;

function Marker({
  spot,
  side,
  badge,
  layered,
  cardOf,
}: {
  spot: PitchSpot;
  side: Side;
  badge: MarkerBadge | null;
  /** A data layer is on (PM-10-04): its figure is the marker, at a readable size; the shirt number when it has none. */
  layered: boolean;
  cardOf?: CardOf | undefined;
}) {
  const p = spot.player;
  const [, initial = "", rest = ""] = /^(\p{Lu}\.)?\s*(.*)$/u.exec(pitchName(p.name)) ?? [];
  const sideTone =
    side === "home"
      ? "border-primary/60 bg-primary text-primary-foreground"
      : "border-info/60 bg-info text-background";
  const softTone =
    side === "home"
      ? "border-primary/45 bg-background/85 text-primary"
      : "border-info/45 bg-background/85 text-info";
  const marker = (
    <>
      {layered && badge !== null ? (
        <span
          data-badge={badge.tone ?? "plain"}
          className={cn(
            "numeric flex h-7 min-w-9 items-center justify-center whitespace-nowrap rounded-md border-2 px-1.5 text-xs font-bold shadow-sm",
            badge.tone === "soft" ? softTone : badge.tone ? BADGE_TONE[badge.tone] : sideTone,
          )}
        >
          {badge.text}
        </span>
      ) : (
        <span
          className={cn(
            "numeric relative flex h-7 w-7 items-center justify-center rounded-full border-2 text-micro font-bold shadow-sm sm:h-8 sm:w-8 sm:text-xs",
            sideTone,
            layered && "opacity-70",
          )}
        >
          {p.number ?? ""}
          {!layered && badge !== null ? (
            <span className="absolute -right-4 -top-2 rounded bg-background/90 px-0.5 text-[0.6875rem] font-semibold leading-4 text-foreground ring-1 ring-border-strong">
              {badge.text}
            </span>
          ) : null}
        </span>
      )}
      {/* five across a 390 pitch leave ~63 px a name: «D. Larrubia» fits at 11 px, not at 12. The pitch never grows past 25rem; from
          640 px a name too long for its place goes on two lines instead of being cut (13-dic: «G. Kochorashvili», 85 px). On a
          phone it is the initial that goes (UX-492): the two parts wrap upwards in a box of one line, so the surname is what is
          seen when both do not fit - «J. Acheamp…» is «Acheampong» */}
      <span className="flex h-4 max-w-full flex-wrap-reverse content-end justify-center overflow-hidden rounded bg-background/70 px-0.5 text-[0.6875rem] font-medium leading-4 tracking-tight text-foreground sm:line-clamp-2 sm:h-auto sm:px-1 sm:text-center">
        {initial ? <span className="whitespace-pre">{`${initial} `}</span> : null}
        <span className="max-w-full max-sm:truncate">{rest}</span>
      </span>
    </>
  );
  return (
    <div
      className="absolute flex -translate-x-1/2 -translate-y-1/2 flex-col items-center gap-0.5"
      // his share of the line: a goalkeeper alone in his was «J. Agirrez…», with the whole pitch free at his sides (UX-436)
      style={{
        left: `${spot.x}%`,
        top: `${spot.y}%`,
        width: `min(${100 / spot.line}% - 2px, 7.5rem)`,
      }}
      title={`${p.number ?? ""} ${plainName(p.name) ?? ""} · ${position(p.position)}`.trim()}
    >
      {cardOf
        ? cardOf(
            p,
            side,
            // the button says his name; what is drawn in it is the picture
            <span aria-hidden="true" className="flex w-full flex-col items-center gap-0.5">
              {marker}
            </span>,
          )
        : marker}
    </div>
  );
}

/** The team and its formation, over the pitch or under it: drawn on it, a long name covered the goalkeeper (UX-436). */
function Formation({ side, team, lineup }: { side: Side; team: TeamRef; lineup: TeamLineup }) {
  return (
    <p
      aria-hidden="true"
      className={cn("text-micro font-semibold", side === "home" ? "text-primary" : "text-info")}
    >
      {team.name} · {lineup.formation ?? "—"}
    </p>
  );
}

export function Pitch({
  home,
  away,
  teams,
  ratings,
  badgeOf,
  cardOf,
}: {
  home: TeamLineup;
  away: TeamLineup;
  teams: { home: TeamRef; away: TeamRef };
  ratings: Map<number, number>;
  /** A layer's figure for each marker (PM-10-04); without it, the rating as always. */
  badgeOf?: ((p: LineupPlayer, side: Side) => MarkerBadge | null) | undefined;
  /** Each marker opens his card; without it the pitch is only a drawing. */
  cardOf?: CardOf | undefined;
}) {
  const homeSpots = pitchSpots(home, "bottom");
  const awaySpots = pitchSpots(away, "top");
  if (!homeSpots || !awaySpots) return null;
  const badge = (p: LineupPlayer, side: Side): MarkerBadge | null => {
    if (badgeOf) return badgeOf(p, side);
    const r = ratings.get(p.provider_player_id);
    return r === undefined ? null : { text: fmtDecimal(r, 1) };
  };
  const label = t("match.lineups.pitchLabel", {
    home: teams.home.name,
    homeFormation: home.formation ?? "—",
    away: teams.away.name,
    awayFormation: away.formation ?? "—",
  });
  return (
    <div
      // a drawing; with his card behind each marker, a group of buttons
      role={cardOf ? "group" : "img"}
      aria-label={label}
      className="mx-auto w-full max-w-[25rem] space-y-1.5"
    >
      <Formation side="away" team={teams.away} lineup={away} />
      <div
        className="relative aspect-[68/105] w-full overflow-hidden rounded-xl border border-primary/25"
        style={{
          minHeight: pitchMinHeight(homeSpots, awaySpots),
          backgroundColor: "color-mix(in oklch, var(--color-primary) 7%, var(--color-card))",
          backgroundImage:
            "repeating-linear-gradient(0deg, color-mix(in oklch, var(--color-primary) 5%, transparent) 0 9.52%, transparent 9.52% 19.04%)",
        }}
      >
        <PitchLines />
        {awaySpots.map((s) => (
          <Marker
            key={`a-${s.player.provider_player_id}`}
            spot={s}
            side="away"
            badge={badge(s.player, "away")}
            layered={badgeOf !== undefined}
            cardOf={cardOf}
          />
        ))}
        {homeSpots.map((s) => (
          <Marker
            key={`h-${s.player.provider_player_id}`}
            spot={s}
            side="home"
            badge={badge(s.player, "home")}
            layered={badgeOf !== undefined}
            cardOf={cardOf}
          />
        ))}
      </div>
      <Formation side="home" team={teams.home} lineup={home} />
    </div>
  );
}
