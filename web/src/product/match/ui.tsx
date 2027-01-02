/** Small building blocks of the Match Center: blocks, honest notes, bars, chips and icons. */
import { useId, useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { useProfilesOpen } from "@/lib/auth/AuthProvider";
import { ChevronDown, ChevronRight, Clock3 } from "lucide-react";
import type { DataStatus, Section } from "@/lib/api/v1/types";
import type { MatchCenter } from "@/lib/api/v1/types_center";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatDate } from "@/lib/time";
import type { PriceFreshness } from "@/lib/api/v1/types_product";
import { TeamName } from "@/components/football/Logos";
import { asPlayed } from "@/components/football/OwnScore";
import { Freshness } from "@/product/shared/Bits";
import { sectionCodeText } from "@/components/system/sectionCode";
import { Card, ErrorState, LoadingBlock } from "@/product/shared/States";
import type { CenterState } from "./context";
import { fmtDecimal, fmtStat, type FormChip, type ResultLetter, type StatRow } from "./model";
import { hasPlayerPage } from "./people";
import { plainName } from "@/lib/plainName";
import { useOfWomen } from "@/product/shared/Women";

/** A card with a small heading row. */
export function Block({
  title,
  icon,
  right,
  children,
  className,
  bodyClassName,
  premium = false,
  level = 2,
}: {
  title: ReactNode;
  icon?: ReactNode;
  right?: ReactNode;
  children: ReactNode;
  className?: string | undefined;
  bodyClassName?: string | undefined;
  premium?: boolean;
  /** 3 inside a titled group. */
  level?: 2 | 3;
}) {
  const Heading = level === 3 ? "h3" : "h2";
  return (
    <Card className={cn("min-w-0", className)} premium={premium}>
      <div className="flex min-h-11 items-center justify-between gap-3 px-4 pt-3 max-[339px]:flex-wrap max-[339px]:gap-y-0.5">
        <Heading className="flex min-w-0 items-center gap-2 font-display text-[0.95rem] font-semibold tracking-tight">
          {icon ? (
            <span aria-hidden className="shrink-0 text-muted-foreground [&>svg]:h-4 [&>svg]:w-4">
              {icon}
            </span>
          ) : null}
          <span className="min-w-0 break-words leading-tight">{title}</span>
        </Heading>
        {right ? <div className="flex shrink-0 items-center gap-2">{right}</div> : null}
      </div>
      <div className={cn("px-4 pb-4 pt-2", bodyClassName)}>{children}</div>
    </Card>
  );
}

/** A part of the page that opens on demand, as tall as its title until then: what is there for who looks for it, not on everybody's way. */
export function Fold({
  title,
  subtitle,
  children,
  testId,
}: {
  title: string;
  subtitle?: string | undefined;
  children: ReactNode;
  testId?: string | undefined;
}) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <section aria-labelledby={id} data-testid={testId} data-open={open ? "true" : "false"}>
      <h2 id={id} className="font-sans">
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className="card-surface flex min-h-12 w-full items-center justify-between gap-3 rounded-card px-4 py-2.5 text-left transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          <span className="min-w-0">
            <span className="block break-words font-display text-[0.95rem] font-semibold leading-tight tracking-tight">
              {title}
            </span>
            {subtitle ? (
              <span className="mt-0.5 block text-caption text-muted-foreground">{subtitle}</span>
            ) : null}
          </span>
          <ChevronDown
            aria-hidden
            className={cn(
              "h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
              open && "rotate-180",
            )}
          />
        </button>
      </h2>
      {open ? <div className="mt-3">{children}</div> : null}
    </section>
  );
}

/** The honest one-liner for a block with nothing to show. */
export function SectionNote({
  status,
  children,
  className,
}: {
  status?: DataStatus | null | undefined;
  children?: ReactNode;
  className?: string | undefined;
}) {
  return (
    <p
      data-empty-state
      className={cn(
        "flex items-center gap-2 rounded-lg border border-dashed border-border-strong/70 px-3 py-2.5 text-xs text-muted-foreground",
        className,
      )}
    >
      <Clock3 aria-hidden className="h-3.5 w-3.5 shrink-0 text-subtle-foreground" />
      <span>
        {children ??
          (status === "not_available" ? t("match.note.notAvailable") : t("match.note.noData"))}
      </span>
    </p>
  );
}

/**
 * One section of the match detail: loading, error, nothing yet, or the data. The API's
 * own reason is never shown here (it is English and technical); its code is, in the
 * reader's language (common.sectionCode), and the admin tab has the reason itself.
 */
export function CenterSection<T>({
  center,
  pick,
  children,
  empty,
  skeleton,
}: {
  center: CenterState;
  pick: (c: MatchCenter) => Section<T>;
  children: (data: T) => ReactNode;
  empty?: ((status: DataStatus, code: string | null) => ReactNode) | undefined;
  skeleton?: ReactNode;
}) {
  if (center.loading) return <>{skeleton ?? <LoadingBlock className="h-24" />}</>;
  if (center.error) {
    return <ErrorState error={center.error} onRetry={center.retry} className="py-5" />;
  }
  const none = (status: DataStatus, code: string | null = null) =>
    empty ? (
      <>{empty(status, code)}</>
    ) : (
      <SectionNote status={status}>{sectionCodeText(code) ?? undefined}</SectionNote>
    );
  if (!center.data) return none(center.status ?? "not_available");
  const section = pick(center.data);
  if (section.status !== "ok") return none(section.status, section.code ?? null);
  if (Array.isArray(section.data) && section.data.length === 0) {
    return none("empty", section.code ?? null);
  }
  return <>{children(section.data)}</>;
}

/** Of whom the match has no name: «Jugador sin identificar», or «Jugadora» in a women's match (UX-551). */
export function Nobody() {
  return <>{useOfWomen()(t("match.events.unknownPlayer"))}</>;
}

/** A player's name; a link to the player's research page for the admin only. */
export function PlayerName({
  name,
  id,
  admin,
  className,
}: {
  name: string | null;
  id: number | null;
  admin: boolean;
  className?: string | undefined;
}) {
  const label = plainName(name) ?? <Nobody />;
  // the reader's profile of the player (UX-156) while FBI_PROFILES is on
  const profiles = useProfilesOpen();
  if (profiles && id !== null && hasPlayerPage(id, name)) {
    return (
      <Link
        to="/players/$playerId"
        params={{ playerId: String(id) }}
        className={cn("hover:text-primary hover:underline", className)}
      >
        {label}
      </Link>
    );
  }
  if (admin && id !== null && hasPlayerPage(id, name)) {
    return (
      <Link
        to="/admin/players/$playerId"
        params={{ playerId: String(id) }}
        className={cn("hover:text-primary hover:underline", className)}
      >
        {label}
      </Link>
    );
  }
  return <span className={className}>{label}</span>;
}

/** Text button that moves somewhere (another tab, all lines). */
export function MoreButton({
  onClick,
  children,
  expanded,
  className,
  testId,
}: {
  onClick: () => void;
  children: ReactNode;
  /** Present for a show more / show less toggle. */
  expanded?: boolean | undefined;
  className?: string | undefined;
  testId?: string | undefined;
}) {
  const Icon = expanded === undefined ? ChevronRight : ChevronDown;
  return (
    <button
      type="button"
      onClick={onClick}
      aria-expanded={expanded}
      data-testid={testId}
      className={cn(
        "tap-y relative inline-flex min-h-9 items-center gap-0.5 rounded-md px-1 text-xs font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
        className,
      )}
    >
      {children}
      <Icon
        aria-hidden
        className={cn("h-3.5 w-3.5 transition-transform", expanded && "rotate-180")}
      />
    </button>
  );
}

// «Noche de partido» (the system's sheet 4): the form squares - won in the action's green, drawn in neutral, lost in red.
const RESULT_TONE: Record<ResultLetter, string> = {
  W: "bg-primary/20 text-primary",
  D: "bg-foreground/8 text-foreground-soft",
  L: "bg-negative/18 text-negative",
};

function chipTitle(c: FormChip): string {
  const head = t(`match.form.long.${c.result}`);
  if (!c.opponent) return head;
  const score =
    c.goalsFor !== null && c.goalsAgainst !== null
      ? asPlayed(c.venue === "A", c.goalsFor, c.goalsAgainst)
      : "";
  return t("match.form.chipTitle", {
    result: head,
    date: c.at ? formatDate(c.at) : "",
    opponent: c.opponent,
    venue: c.venue ? t(`match.form.venue.${c.venue}`) : "",
    score,
  });
}

/** W/D/L chips, oldest first: the newest result is the last (outlined) one. */
export function FormChips({
  chips,
  className,
}: {
  chips: readonly FormChip[];
  className?: string | undefined;
}) {
  if (chips.length === 0) return <span className="text-caption text-subtle-foreground">—</span>;
  const label = t("match.form.aria", {
    results: chips.map((c) => t(`match.form.long.${c.result}`)).join(", "),
  });
  return (
    <ol className={cn("flex items-center gap-[3px]", className)} aria-label={label}>
      {chips.map((c, i) => (
        <li key={`${c.fixtureId ?? "f"}-${i}`} title={chipTitle(c)}>
          <span
            aria-hidden
            className={cn(
              "numeric flex h-5 w-5 items-center justify-center rounded-[0.3125rem] text-[0.65625rem] font-extrabold leading-none",
              RESULT_TONE[c.result],
              i === chips.length - 1 && "ring-1 ring-inset ring-foreground/35",
            )}
          >
            {t(`match.form.short.${c.result}`)}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** Home colour on the left, away colour on the right: the key to every comparison bar. */
export function TeamsLegend({
  home,
  away,
  className,
}: {
  home: { name: string; logo_url?: string | null | undefined };
  away: { name: string; logo_url?: string | null | undefined };
  className?: string | undefined;
}) {
  return (
    // Half the width each and the whole name, on two lines if need be (mobile UX audit: "New England Revoluti…").
    <div className={cn("flex items-center justify-between gap-3 text-xs", className)}>
      <span className="flex min-w-0 flex-1 basis-0 items-center gap-2">
        <span aria-hidden className="h-2 w-2 shrink-0 rounded-full bg-primary" />
        <TeamName
          name={home.name}
          logo={home.logo_url}
          size={18}
          strong
          wrap
          yields
          className="min-w-0"
        />
      </span>
      <span className="flex min-w-0 flex-1 basis-0 items-center justify-end gap-2">
        <TeamName
          name={away.name}
          logo={away.logo_url}
          size={18}
          strong
          reverse
          wrap
          yields
          className="min-w-0"
        />
        <span aria-hidden className="h-2 w-2 shrink-0 rounded-full bg-info" />
      </span>
    </div>
  );
}

/**
 * Home against away, one row per figure; the larger side of each pair is emphasised, or the smaller one where that is the better
 * (`stands`: goals against, defeats; «Cómo llegan» above it already did, UX-642). By default each bar is the side's share of
 * the larger of the two; a piece may measure them otherwise (`widthOf`: the funnel against the side's own shots, PM-10-01), name
 * its rows itself (`labelOf`) and write a note beside each value (`noteOf`: «38 %»).
 */
export function StatBars({
  rows,
  className,
  widthOf,
  labelOf,
  noteOf,
}: {
  rows: readonly StatRow[];
  className?: string | undefined;
  widthOf?: ((row: StatRow, side: "home" | "away") => number) | undefined;
  labelOf?: ((row: StatRow) => string) | undefined;
  noteOf?: ((row: StatRow, side: "home" | "away") => string | null) | undefined;
}) {
  return (
    <ul className={cn("space-y-4", className)}>
      {rows.map((r) => {
        // A side without the figure is "—" with a dashed track: never a zero bar, never a "win" for the other.
        const missing = r.home === null || r.away === null;
        const h = r.home ?? 0;
        const a = r.away ?? 0;
        const max = Math.max(h, a);
        const hPct = widthOf ? widthOf(r, "home") : max > 0 ? (h / max) * 100 : 0;
        const aPct = widthOf ? widthOf(r, "away") : max > 0 ? (a / max) * 100 : 0;
        const lead =
          missing || h === a || r.stands === "none"
            ? null
            : h > a !== (r.stands === "less")
              ? "home"
              : "away";
        const label = labelOf ? labelOf(r) : t(`match.stats.label.${r.key}`);
        const homeNote = noteOf ? noteOf(r, "home") : null;
        const awayNote = noteOf ? noteOf(r, "away") : null;
        return (
          <li key={r.key} data-stat={r.key}>
            <div className="flex items-baseline justify-between gap-2">
              <span
                className={cn(
                  "numeric shrink-0 text-[0.8125rem] leading-tight",
                  noteOf ? "min-w-14 whitespace-nowrap" : "w-14",
                  lead === "home"
                    ? "font-bold text-foreground"
                    : "font-medium text-muted-foreground",
                )}
              >
                {fmtStat(r.home, r.format)}
                {homeNote ? (
                  <span className="font-normal text-muted-foreground"> · {homeNote}</span>
                ) : null}
              </span>
              <span className="min-w-0 text-center text-[0.8125rem] leading-tight text-muted-foreground">
                {label}
              </span>
              <span
                className={cn(
                  "numeric shrink-0 text-right text-[0.8125rem] leading-tight",
                  noteOf ? "min-w-14 whitespace-nowrap" : "w-14",
                  lead === "away"
                    ? "font-bold text-foreground"
                    : "font-medium text-muted-foreground",
                )}
              >
                {awayNote ? (
                  <span className="font-normal text-muted-foreground">{awayNote} · </span>
                ) : null}
                {fmtStat(r.away, r.format)}
              </span>
            </div>
            <div aria-hidden className="mt-1.5 flex gap-1">
              <div
                className={cn(
                  "flex h-2 flex-1 justify-end overflow-hidden rounded-l-full",
                  r.home === null ? "border border-dashed border-border-strong" : "bg-elevated",
                )}
              >
                {r.home === null ? null : (
                  <div
                    className={cn(
                      "h-full rounded-l-full",
                      lead === "away" ? "bg-primary/45" : "bg-primary",
                    )}
                    style={{ width: `${hPct}%` }}
                  />
                )}
              </div>
              <div
                className={cn(
                  "flex h-2 flex-1 overflow-hidden rounded-r-full",
                  r.away === null ? "border border-dashed border-border-strong" : "bg-elevated",
                )}
              >
                {r.away === null ? null : (
                  <div
                    className={cn(
                      "h-full rounded-r-full",
                      lead === "home" ? "bg-info/45" : "bg-info",
                    )}
                    style={{ width: `${aPct}%` }}
                  />
                )}
              </div>
            </div>
          </li>
        );
      })}
    </ul>
  );
}

// The ball and the cards are the system's football icons (plan maestro UX/UI 2026, PR-07): kept here by name for the
// Match Center's files that already ask this module for them.
export { BallIcon, CardIcon } from "@/components/icons/football";

/** A player's 0-10 match rating; the best one of the match carries the gold edge. */
export function RatingBadge({
  value,
  top = false,
  className,
}: {
  value: number;
  top?: boolean;
  className?: string | undefined;
}) {
  const tone =
    value >= 8
      ? "bg-positive text-primary-foreground"
      : value >= 7
        ? "bg-positive-soft text-positive"
        : value >= 6
          ? "bg-elevated text-foreground"
          : "bg-warning-soft text-warning";
  return (
    <span
      title={t("match.players.rating")}
      className={cn(
        "numeric inline-flex min-w-[2.4rem] items-center justify-center rounded-md px-1.5 py-0.5 text-xs font-semibold",
        top ? "gold-ring border bg-gold-soft text-gold-strong" : tone,
        className,
      )}
    >
      {fmtDecimal(value, 1)}
    </span>
  );
}

/** The two halves of the comparison bars' colour key, as small dots. */
export function SideDot({ side }: { side: "home" | "away" }) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-block h-2 w-2 shrink-0 rounded-full",
        side === "home" ? "bg-primary" : "bg-info",
      )}
    />
  );
}

/** "hace 2 min" with its dot, at caption size whatever the shared badge's own classes resolve to. */
export function FreshnessLabel({
  at,
  level,
}: {
  at: string | null | undefined;
  level: PriceFreshness;
}) {
  return (
    <span className="text-caption">
      <Freshness at={at} level={level} />
    </span>
  );
}
