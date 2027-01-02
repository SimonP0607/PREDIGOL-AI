/**
 * Team crests, competition logos, players' photos and country flags, from PrediGol's own copies (`media.ts`, UX-429).
 *
 * The API gives the address the provider published; nothing is guessed. When there is none, or it fails to load, a neutral initials badge
 * stands in - never a broken image, never a stretched one (object-contain in a fixed square).
 *
 * The owner decided to serve them from here on 23-dic-2026, with his lawyer's approval.
 */
import { crestCode } from "./crestCode";
import { lightFlag, listed, usePicture } from "./media";
import { GoalDigit } from "@/product/shared/GoalDigit";
import { cn } from "@/lib/utils";
import { competitionLabel, countryLabel } from "@/product/matches/country";
import { t } from "@/lib/i18n";

function initials(name: string): string {
  const words = name
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .split(/\s+/)
    .filter((w) => w.length > 0 && !/^(fc|cf|sc|ac|cd|ud|club|de|the)$/i.test(w));
  const picked = (words.length ? words : name.split(/\s+/)).slice(0, 2);
  return picked.map((w) => w[0]?.toUpperCase() ?? "").join("") || "?";
}

function hue(name: string): number {
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) % 360;
  return h;
}

/**
 * The initials are drawn by CSS from `data-initials`, not written as text (UX-114): the badge is decoration - it is
 * `aria-hidden` and the name is always beside it or in the control's label - and written as text it still counted as
 * the visible words of the button or link around it, so a control named «Quitar Liga Andina» read as mislabelled
 * (WCAG 2.5.3, axe `label-content-name-mismatch`) and a copy of the row carried «LA» glued to the name.
 */
const INITIALS = "before:content-[attr(data-initials)]";

function Fallback({
  name,
  size,
  className,
  shape = "square",
}: {
  name: string;
  size: number;
  className?: string | undefined;
  /** A team without a crest is a shield («Noche de partido», the system's sheet 4); a player, a circle. */
  shape?: "shield" | "round" | "square";
}) {
  if (shape === "shield") {
    return (
      <span
        aria-hidden
        data-logo-fallback
        // the canvas's three-letter code where it can be read (from 32 px); two initials on the small crests of a row
        data-initials={size >= 32 ? crestCode(name) : initials(name)}
        className={cn(
          INITIALS,
          "inline-flex shrink-0 select-none items-center justify-center font-display font-extrabold leading-none text-white",
          className,
        )}
        style={{
          width: size,
          height: size,
          // three letters fit the shield at 28 % of its side, two at 34 %
          fontSize: Math.max(7.5, Math.round(size * (size >= 32 ? 0.28 : 0.34) * 2) / 2),
          // a crest's outline: square shoulders, a round base
          borderRadius: `${Math.round(size * 0.29)}px ${Math.round(size * 0.29)}px ${Math.round(size * 0.5)}px ${Math.round(size * 0.5)}px`,
          // the team's own colour is not in the data: one drawn from its name, always the same for the same team
          backgroundColor: `oklch(0.4 0.085 ${hue(name)})`,
          backgroundImage:
            "linear-gradient(180deg, rgb(255 255 255 / 0.14), rgb(255 255 255 / 0) 55%)",
          boxShadow: `inset 0 0 0 ${size >= 40 ? 2 : 1.5}px rgb(255 255 255 / 0.2)`,
        }}
      />
    );
  }
  return (
    <span
      aria-hidden
      data-logo-fallback
      data-initials={initials(name)}
      className={cn(
        INITIALS,
        "inline-flex shrink-0 select-none items-center justify-center border border-border-strong font-display font-semibold text-foreground/85",
        shape === "round" ? "rounded-full" : "rounded-md",
        className,
      )}
      style={{
        width: size,
        height: size,
        fontSize: Math.max(8, Math.round(size * 0.38)),
        backgroundColor: `oklch(0.3 0.04 ${hue(name)})`,
      }}
    />
  );
}

export function TeamLogo({
  src,
  name,
  size = 24,
  className,
}: {
  src: string | null | undefined;
  name: string;
  size?: number;
  className?: string | undefined;
}) {
  const picture = usePicture(src, listed(size));
  if (!picture.src)
    return <Fallback name={name} size={size} className={className} shape="shield" />;
  return (
    <img
      src={picture.src}
      alt={t("common.logoAlt", { name })}
      width={size}
      height={size}
      loading="lazy"
      decoding="async"
      onError={picture.onError}
      className={cn("shrink-0 select-none object-contain", className)}
      style={{ width: size, height: size }}
      draggable={false}
    />
  );
}

/**
 * A player's photo. None, or one that does not load, shows his initials: never a broken image and never a guessed address.
 */
export function PlayerPhoto({
  src,
  name,
  size = 28,
  className,
}: {
  src: string | null | undefined;
  name: string;
  size?: number;
  className?: string | undefined;
}) {
  const picture = usePicture(src);
  if (!picture.src) return <Fallback name={name} size={size} className={className} shape="round" />;
  return (
    <img
      src={picture.src}
      alt={t("common.photoAlt", { name })}
      width={size}
      height={size}
      loading="lazy"
      decoding="async"
      onError={picture.onError}
      className={cn("shrink-0 select-none rounded-full bg-muted object-cover", className)}
      style={{ width: size, height: size }}
      draggable={false}
    />
  );
}

export function CompetitionLogo({
  src,
  name,
  size = 18,
  className,
}: {
  src: string | null | undefined;
  name: string;
  size?: number;
  className?: string | undefined;
}) {
  const picture = usePicture(src, listed(size));
  if (!picture.src) return <Fallback name={name} size={size} className={className} />;
  return (
    <img
      src={picture.src}
      alt={t("common.competitionLogoAlt", { name })}
      width={size}
      height={size}
      loading="lazy"
      decoding="async"
      onError={picture.onError}
      className={cn("shrink-0 select-none rounded-sm bg-white/90 object-contain p-px", className)}
      style={{ width: size, height: size }}
      draggable={false}
    />
  );
}

export function CountryFlag({
  src,
  name,
  height = 12,
  className,
}: {
  src: string | null | undefined;
  name: string | null | undefined;
  height?: number;
  className?: string | undefined;
}) {
  const picture = usePicture(src, lightFlag);
  if (!picture.src || !name) return null;
  const width = Math.round((height * 4) / 3);
  return (
    <img
      src={picture.src}
      // the provider names it in English; one already in the reader's words stays as it is
      alt={t("common.flagAlt", { name: countryLabel(name, null) ?? name })}
      width={width}
      height={height}
      loading="lazy"
      decoding="async"
      onError={picture.onError}
      className={cn(
        "shrink-0 select-none rounded-[2px] object-cover ring-1 ring-black/20",
        className,
      )}
      style={{ width, height }}
      draggable={false}
    />
  );
}

/** Crest + name: truncating cleanly, or - `wrap` - whole, on as many lines as it needs. */
export function TeamName({
  name,
  logo,
  size = 20,
  className,
  reverse = false,
  strong = false,
  wrap = false,
  yields = false,
}: {
  name: string;
  logo: string | null | undefined;
  size?: number;
  className?: string | undefined;
  reverse?: boolean;
  strong?: boolean;
  /** The whole name, wrapping (a card on a phone): never "Gainare Tot…". */
  wrap?: boolean;
  /** Under 360 px the crest gives its room to the name, so that «Middlesbrough» is whole in a table (UX-430, UX-463). */
  yields?: boolean;
}) {
  return (
    <span
      className={cn(
        "flex min-w-0 items-center gap-2",
        reverse && "flex-row-reverse text-right",
        yields && "max-[359px]:[&>:first-child]:hidden",
        className,
      )}
    >
      <TeamLogo src={logo} name={name} size={size} />
      <span
        className={cn(
          wrap
            ? "min-w-0 break-words leading-snug [overflow-wrap:anywhere]"
            : // whole on the narrowest page, on two lines if need be (UX-482)
              "min-w-0 truncate max-[319px]:whitespace-normal max-[319px]:break-words max-[319px]:leading-snug",
          strong && "font-semibold",
        )}
        data-testid="team-name"
      >
        {name}
      </span>
    </span>
  );
}

export interface MatchupSide {
  name: string;
  logo: string | null | undefined;
}

/**
 * Two teams the way football apps list them on a phone (FotMob, SofaScore): home above away, each name whole
 * (it wraps rather than "Gainare Tot…"), and - once there is one - each side's goals on the right. Cards that
 * set a match on one line (home · score · away) cut names even at desktop widths; this never does.
 */
export function Matchup({
  home,
  away,
  score = null,
  size = 22,
  strong = true,
  live = false,
  className,
}: {
  home: MatchupSide;
  away: MatchupSide;
  score?: { home: number; away: number } | null;
  size?: number;
  strong?: boolean;
  /** In play: the goals in the live colour. */
  live?: boolean;
  className?: string | undefined;
}) {
  const goals = (n: number, other: number) => (
    <GoalDigit
      value={n}
      className={cn(
        "numeric min-w-[1.25rem] text-right text-sm font-semibold tabular-nums",
        live ? "text-primary" : n < other ? "text-muted-foreground" : "text-foreground",
      )}
    />
  );
  return (
    <div
      data-testid="matchup"
      className={cn(
        "grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1.5 text-sm max-[299px]:gap-x-1.5",
        className,
      )}
    >
      <TeamName name={home.name} logo={home.logo} size={size} strong={strong} wrap />
      {score ? goals(score.home, score.away) : <span aria-hidden />}
      <TeamName name={away.name} logo={away.logo} size={size} strong={strong} wrap />
      {score ? goals(score.away, score.home) : <span aria-hidden />}
    </div>
  );
}

/** Competition logo, flag and name: "🏴 LaLiga · Spain". */
export function CompetitionTag({
  name,
  logo,
  flag,
  country,
  className,
  size = 16,
}: {
  name: string;
  logo?: string | null | undefined;
  flag?: string | null | undefined;
  country?: string | null | undefined;
  className?: string | undefined;
  size?: number;
}) {
  return (
    <span
      className={cn(
        "flex min-w-0 items-center gap-1.5 text-caption text-muted-foreground",
        className,
      )}
    >
      <CompetitionLogo src={logo} name={name} size={size} />
      {/* The whole name, wrapping (mobile UX audit: "UEFA Champions Le…" in a card at 320 px). */}
      <span className="min-w-0 break-words leading-tight">{name}</span>
      {flag ? <CountryFlag src={flag} name={country} height={Math.max(9, size - 6)} /> : null}
    </span>
  );
}

/**
 * A competition inside a line of text: its name and its country's flag, because some twenty names belong to more than one country
 * («Championship», England's and Scotland's: UX-475). Without a flag, the country in words. A line of its own takes `CompetitionTag`,
 * with the crest.
 */
export function CompetitionName({
  competition: c,
}: {
  competition: {
    name: string;
    country?: string | null | undefined;
    country_code?: string | null | undefined;
    flag_url?: string | null | undefined;
  };
}) {
  if (!c.flag_url) return <>{competitionLabel(c)}</>;
  return (
    <>
      {/* the flag never goes alone to the next line */}
      {c.name}
      {"\u00a0"}
      <CountryFlag
        src={c.flag_url}
        name={c.country}
        height={9}
        className="inline-block align-baseline"
      />
    </>
  );
}
