/**
 * A player's card from the line-ups, the pitch or the absences (lámina J05; UX-341, UX-345): who he is, what he did in this match - the
 * provider's rating, what the events name him for and his figures - and his season in this competition, as the provider aggregates it
 * («started 7 of 8»). On a phone it comes up from the bottom, as J05 draws it; on a desk it opens beside his name, clear of the page's
 * header. The admin also gets the link to the full research page.
 */
import { useId, useRef, useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { useProfilesOpen } from "@/lib/auth/AuthProvider";
import { ArrowLeftRight, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { localInt, toNumber } from "@/lib/i18n/format";
import { plainName } from "@/lib/plainName";
import { wantsSheet } from "@/lib/sheetOrCard";
import { formatRelative } from "@/lib/time";
import type { MatchPlayerSeason, PlayerLine } from "@/lib/api/v1/types_center";
import type { StarterChances } from "@/lib/api/v1/types_starters";
import { PlayerPhoto } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { FollowPlayer } from "@/product/favorites/FollowExtras";
import { t as ts } from "@/product/shared/matchSheetsText";
import { cardFigures, cardLines, played, type MomentKind, type PlayerMoment } from "./playerCard";
import { HisChances } from "./StarterChances";
import { BallIcon, CardIcon, RatingBadge } from "./ui";
import { useOfWomen } from "@/product/shared/Women";

/** A figure over its name, the same tile for the match and for the season. */
function Tile({
  name,
  value,
  lit = false,
  figure,
}: {
  name: string;
  value: ReactNode;
  /** A goal: the only figure in green. */
  lit?: boolean;
  figure?: string | undefined;
}) {
  return (
    <div
      data-figure={figure}
      className="flex min-w-0 flex-col-reverse justify-end rounded-xl border border-border bg-elevated px-1 py-2 text-center"
    >
      <dt className="break-words text-micro leading-tight text-muted-foreground">{name}</dt>
      <dd
        className={cn(
          "numeric font-display text-lg font-bold leading-tight",
          lit && "text-positive",
        )}
      >
        {value}
      </dd>
    </div>
  );
}

const count = (n: number | null | undefined): string =>
  n === null || n === undefined ? "—" : localInt(n);

function MomentIcon({ kind }: { kind: MomentKind }) {
  if (kind === "goal" || kind === "penalty") return <BallIcon className="h-3 w-3" />;
  if (kind === "ownGoal") return <BallIcon className="h-3 w-3 text-negative" />;
  if (kind === "yellow") return <CardIcon tone="yellow" className="h-3 w-2" />;
  if (kind === "red") return <CardIcon tone="red" className="h-3 w-2" />;
  if (kind === "secondYellow") return <CardIcon tone="second" />;
  return <ArrowLeftRight aria-hidden className="h-3 w-3" />;
}

/**
 * What he did in this match, as J05 draws it: the provider's rating, what the events name him for with its minute, and his figures -
 * the eight of an outfield player, or the four of who kept goal. A card the events do not place in time still shows, without a minute.
 */
export function ThisMatch({
  line,
  moments = [],
  finished = false,
}: {
  line: PlayerLine;
  moments?: readonly PlayerMoment[] | undefined;
  /** The match is over: the rating is the one the provider published at the end. */
  finished?: boolean | undefined;
}) {
  const rating = toNumber(line.rating);
  const booked = moments.some((m) => m.kind === "yellow" || m.kind === "secondYellow");
  const sentOff = moments.some((m) => m.kind === "red" || m.kind === "secondYellow");
  const untimed: { kind: MomentKind; text: string }[] = [
    ...((line.yellow_cards ?? 0) > 0 && !booked
      ? [{ kind: "yellow" as const, text: t("match.events.yellow") }]
      : []),
    ...((line.red_cards ?? 0) > 0 && !sentOff
      ? [{ kind: "red" as const, text: t("match.events.red") }]
      : []),
  ];
  const tags = [
    ...moments.map((m) => ({
      kind: m.kind,
      text: ts(`matchsheets.playerCard.at.${m.kind}`, { at: m.at }),
    })),
    ...untimed,
  ];
  return (
    <section className="space-y-2.5" data-testid="player-this-match">
      <h3 className="sr-only">{t("match.playerCard.thisMatch")}</h3>
      {rating !== null && rating > 0 ? (
        <div
          className="flex items-center justify-between gap-3 rounded-xl border border-border bg-elevated px-3.5 py-2.5"
          data-testid="player-match-rating"
        >
          <div className="min-w-0">
            <p className="text-sm">{ts("matchsheets.playerCard.rating")}</p>
            {finished ? (
              <p className="text-caption text-muted-foreground">
                {ts("matchsheets.playerCard.ratingHint")}
              </p>
            ) : null}
          </div>
          <RatingBadge
            value={rating}
            className="h-9 min-w-14 shrink-0 rounded-[0.625rem] font-display text-xl font-extrabold"
          />
        </div>
      ) : null}
      {tags.length > 0 ? (
        <ul className="flex flex-wrap gap-1.5" data-testid="player-moments">
          {tags.map((m, i) => (
            <li
              key={`${m.kind}-${i}`}
              className={cn(
                "numeric inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-caption font-semibold",
                m.kind === "goal" || m.kind === "penalty"
                  ? "border-primary/40 bg-primary-soft text-primary"
                  : "border-border bg-elevated text-foreground",
              )}
            >
              <MomentIcon kind={m.kind} />
              {m.text}
            </li>
          ))}
        </ul>
      ) : null}
      <dl className="grid grid-cols-4 gap-1.5">
        {cardFigures(line).map((f) => (
          <Tile
            key={f.key}
            figure={f.key}
            name={ts(`matchsheets.playerCard.fig.${f.key}`, { count: f.count ?? 2 })}
            value={f.text}
            lit={f.key === "goals" && (f.count ?? 0) > 0}
          />
        ))}
      </dl>
      {finished ? null : (
        <p className="text-micro text-muted-foreground">
          {ts("matchsheets.playerCard.matchSource")}
        </p>
      )}
    </section>
  );
}

/** «Titular en 2 de 5 partidos»; nothing where too many matches do not tell who played (UX-385). */
function seasonShare(season: MatchPlayerSeason): string | null {
  return season.team_matches && season.lineups !== null
    ? t("match.absences.seasonShare", { starts: season.lineups, team: season.team_matches })
    : null;
}

/** «3 PJ · 1 gol · Titular en 2 de 5 partidos» under an absent player's name (his starts once, not twice); null without a season. */
export function SeasonLine({ season }: { season: MatchPlayerSeason | null | undefined }) {
  if (!season) return null;
  const share = seasonShare(season);
  const parts = [
    share ??
      (season.appearances === null
        ? null
        : t("match.absences.seasonLine", {
            count: season.appearances,
            starts: season.lineups ?? 0,
          })),
    // a goal is worth a word; none, not one
    season.goals
      ? `${localInt(season.goals)} ${ts("matchsheets.playerCard.fig.goals", { count: season.goals })}`
      : null,
  ].filter(Boolean);
  if (parts.length === 0) return null;
  return (
    <span className="block text-caption leading-snug tabular-nums text-muted-foreground">
      {parts.join(" · ")}
    </span>
  );
}

export interface PlayerCardProps {
  name: string | null;
  photo?: string | null | undefined;
  position?: string | null | undefined;
  /** His shirt in this match. */
  number?: number | null | undefined;
  team?: string | null | undefined;
  season: MatchPlayerSeason | null | undefined;
  competition?: string | null | undefined;
  /** His numbers in this match, once played. */
  line?: PlayerLine | null | undefined;
  /** What the match's events name him for (`momentsByPlayer`). */
  moments?: readonly PlayerMoment[] | undefined;
  finished?: boolean | undefined;
  /** What PrediGol said of him before the match, a starter of the official line-up (UX-540); `started`: the match is on, or over. */
  chances?: StarterChances | undefined;
  started?: boolean | undefined;
  playerId: number | null;
  admin: boolean;
}

/** The card itself, the same in the sheet and beside the name; `heading` is his name, as each of the two titles it. */
export function PlayerCard({
  heading,
  label,
  profiles,
  className,
  ...p
}: PlayerCardProps & {
  heading: ReactNode;
  label: string;
  /** Reader profiles are on (`FBI_PROFILES`): the card leads to his page. */
  profiles: boolean;
  className?: string | undefined;
}) {
  const { season, playerId } = p;
  const her = useOfWomen();
  const { over, under } = cardLines(p);
  const share = season ? seasonShare(season) : null;
  return (
    <div className={cn("space-y-3", className)}>
      <div className="flex items-center gap-3">
        <PlayerPhoto src={p.photo ?? null} name={label} size={56} />
        <div className="min-w-0">
          {over ? <p className="text-label text-muted-foreground">{her(over)}</p> : null}
          {heading}
          {under ? <p className="text-caption text-muted-foreground">{under}</p> : null}
        </div>
      </div>
      <FollowPlayer id={playerId} name={label} />
      {played(p.line) ? (
        <ThisMatch line={p.line} moments={p.moments} finished={p.finished} />
      ) : null}
      {p.chances ? <HisChances man={p.chances} started={p.started === true} /> : null}
      <section>
        <h3 className="mb-1.5 text-label text-muted-foreground">
          {p.competition
            ? t("match.playerCard.title", { competition: p.competition })
            : t("match.playerCard.titleGeneric")}
        </h3>
        {season ? (
          <>
            <dl className="grid grid-cols-3 gap-1.5">
              {season.appearances !== null ? (
                <>
                  <Tile name={t("match.playerCard.apps")} value={count(season.appearances)} />
                  <Tile name={t("match.playerCard.starts")} value={count(season.lineups)} />
                  <Tile name={t("match.playerCard.minutes")} value={count(season.minutes)} />
                </>
              ) : null}
              <Tile name={t("match.playerCard.goals")} value={count(season.goals)} />
              <Tile name={t("match.playerCard.assists")} value={count(season.assists)} />
              <Tile
                name={t("match.playerCard.cards")}
                value={count(
                  season.yellow_cards === null && season.red_cards === null
                    ? null
                    : (season.yellow_cards ?? 0) + (season.red_cards ?? 0),
                )}
              />
            </dl>
            {share ? (
              <p className="mt-1.5 text-caption tabular-nums text-muted-foreground">{share}</p>
            ) : null}
            <p className="mt-1 text-micro text-muted-foreground">
              {t("match.playerCard.source", { when: formatRelative(season.observed_at) })}
            </p>
          </>
        ) : (
          <p className="text-caption text-muted-foreground">{her(t("match.playerCard.none"))}</p>
        )}
      </section>
      {profiles && playerId !== null ? (
        <div className="flex gap-2">
          <Link
            to="/players/$playerId"
            params={{ playerId: String(playerId) }}
            className={cn(
              buttonVariants({ size: "sm" }),
              "min-w-0 flex-1 px-2 pointer-coarse:h-11",
            )}
            data-testid="player-profile-link"
          >
            {t("match.playerCard.profile")}
          </Link>
          {/* lámina J05: «Sus partidos», the profile's matches (UX-341) */}
          <Link
            to="/players/$playerId"
            params={{ playerId: String(playerId) }}
            search={{ tab: "matches" } as never}
            className={cn(
              buttonVariants({ variant: "secondary", size: "sm" }),
              "min-w-0 flex-1 px-2 pointer-coarse:h-11",
            )}
            data-testid="player-matches-link"
          >
            {ts("matchsheets.playerCard.matches")}
          </Link>
        </div>
      ) : p.admin && playerId !== null ? (
        <Link
          to="/admin/players/$playerId"
          params={{ playerId: String(playerId) }}
          className="inline-flex items-center gap-0.5 text-xs font-medium text-primary hover:underline"
        >
          {t("match.playerCard.fullPage")}
          <ChevronRight aria-hidden className="h-3.5 w-3.5" />
        </Link>
      ) : null}
    </div>
  );
}

/** Clear of the page's sticky header (64 px) and of the window's edges: the card never covers the menu nor sticks to the top. */
const EDGES = { top: 76, right: 16, bottom: 16, left: 16 } as const;

export function PlayerSummary({
  className,
  children,
  onPitch = false,
  ...card
}: PlayerCardProps & {
  className?: string | undefined;
  children: ReactNode;
  /**
   * His marker on the pitch: the same card one tap away. The list under the drawing offers it to the keyboard and to a screen reader,
   * so the marker is not a second stop for them.
   */
  onPitch?: boolean | undefined;
}) {
  // the reader's profile of the player (UX-156) while FBI_PROFILES is on; otherwise the console's page, for the admin
  const profiles = useProfilesOpen();
  const [open, setOpen] = useState<"card" | "sheet" | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const her = useOfWomen();
  const label = plainName(card.name) ?? her(t("match.events.unknownPlayer"));
  const body = (heading: ReactNode) => (
    <PlayerCard {...card} label={label} heading={heading} profiles={profiles} />
  );
  return (
    <>
      <Popover open={open === "card"} onOpenChange={(next) => setOpen(next ? "card" : null)}>
        <PopoverTrigger asChild>
          <button
            ref={button}
            type="button"
            tabIndex={onPitch ? -1 : undefined}
            aria-label={t("match.playerCard.open", { name: label })}
            data-testid={onPitch ? "player-marker" : "player-summary"}
            data-shown={open !== null}
            onClick={(event) => {
              // a phone gets the sheet of J05; where there is room, Radix opens the card beside the name
              if (!wantsSheet()) return;
              event.preventDefault();
              setOpen("sheet");
            }}
            className={cn(
              "min-w-0 rounded text-left hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
              className,
            )}
          >
            {children}
          </button>
        </PopoverTrigger>
        <PopoverContent
          role="dialog"
          aria-labelledby={titleId}
          side="right"
          align="center"
          sideOffset={8}
          collisionPadding={EDGES}
          className="max-h-[var(--radix-popover-content-available-height)] w-[22rem] max-w-[calc(100vw-2rem)] overflow-y-auto rounded-2xl p-4"
          data-testid="player-summary-card"
        >
          {body(
            <h2 id={titleId} className="break-words text-subheading leading-tight">
              {label}
            </h2>,
          )}
        </PopoverContent>
      </Popover>
      <Sheet open={open === "sheet"} onOpenChange={(next) => (next ? undefined : setOpen(null))}>
        <SheetContent
          side="bottom"
          closeLabel={t("common.close")}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            button.current?.focus({ preventScroll: true });
          }}
          className="max-h-[88dvh] overflow-y-auto overscroll-contain px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-6 sm:mx-auto sm:max-w-lg"
          data-testid="player-summary-card"
        >
          <SheetDescription className="sr-only">
            {t("match.playerCard.open", { name: label })}
          </SheetDescription>
          {body(<SheetTitle className="break-words pr-10 leading-tight">{label}</SheetTitle>)}
        </SheetContent>
      </Sheet>
    </>
  );
}
