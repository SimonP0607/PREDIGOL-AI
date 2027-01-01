/**
 * One club in «Cómo termina» (UX-635): what it plays for, what its next match changes and where it ends. In its league's page it is «Tu
 * equipo» and the row a reader opens; in the club's own page, a block with the way to the whole league.
 */
import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import type { OutlookLine, OutlookTeam } from "@/lib/api/v1/types_outlook";
import { dayKey, formatDateLong } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ordinal } from "@/product/shared/ordinal";
import { Card } from "@/product/shared/States";
import { competitionApi } from "./api";
import { markOf, openLine, spreadOf, worthOf } from "./outlookModel";
import { labelOf, saying, timesOf } from "./outlookWords";
import { t } from "./outlookText";

/** The day of a match inside a sentence: «hoy», «mañana», «el sábado 9 de enero». */
function whenOf(iso: string): string {
  const day = dayKey(Date.parse(iso));
  const now = Date.now();
  if (day === dayKey(now)) return t("outlook.next.today");
  if (day === dayKey(now + 86_400_000)) return t("outlook.next.tomorrow");
  return t("outlook.next.on", { day: formatDateLong(iso) });
}

/** What changes with each result of its next match, on the line it still plays for. */
function Results({ club, line }: { club: OutlookTeam; line: number }) {
  const next = club.next;
  if (!next) return null;
  const boxes = (["win", "draw", "loss"] as const).flatMap((k) => {
    const share = next[k]?.[line];
    return share === undefined || share === null ? [] : [{ k, x: { share, decided: null } }];
  });
  if (boxes.length < 2) return null;
  return (
    <div className="space-y-2">
      <p className="text-caption text-muted-foreground">
        {t(`outlook.next.${next.home ? "home" : "away"}`, {
          rival: next.rival.name,
          when: whenOf(next.kickoff_at),
        })}
      </p>
      <dl className="grid grid-cols-3 gap-2" data-testid="outlook-results">
        {boxes.map(({ k, x }) => {
          const { mark, n } = markOf(x);
          return (
            <div
              key={k}
              className="flex flex-col justify-between rounded-control bg-foreground/[0.04] px-2 py-2.5 text-center"
            >
              <dt className="text-caption text-muted-foreground">{t(`outlook.next.${k}`)}</dt>
              <dd className="numeric mt-0.5 text-xl font-bold">
                {mark === "little" ? "<1" : mark === "nearly" ? ">99" : n}
              </dd>
            </div>
          );
        })}
      </dl>
    </div>
  );
}

const INK = {
  good: "var(--color-primary)",
  bad: "var(--color-destructive)",
  none: "var(--color-muted-foreground)",
} as const;

/** In which place it ends: a bar for each one of the table, of the colour of what that place gives; and eight of ten times, in words. */
function Places({ club, lines }: { club: OutlookTeam; lines: readonly OutlookLine[] }) {
  const [asked, setAsked] = useState<number | null>(null);
  const ends = club.ends_with;
  const points = ends
    ? ends.low === ends.high
      ? t("outlook.places.pointsAt", { n: ends.low })
      : t("outlook.places.points", { low: ends.low, high: ends.high })
    : null;
  const spread = spreadOf(club.places);
  if (!spread || !club.places)
    return ends ? (
      <p className="text-sm leading-relaxed text-muted-foreground">
        {ends.low === ends.high
          ? t("outlook.endsAt", { count: ends.low })
          : t("outlook.ends", { low: ends.low, high: ends.high })}
      </p>
    ) : null;
  const shares = club.places;
  const top = shares[spread.most - 1]!;
  const told = asked ?? spread.most;
  const times = (place: number) => timesOf({ share: shares[place - 1]!, decided: null });
  const now = club.place;
  // the first and the last place are said under the bars, unless the one it holds now is right beside them
  const ticks = [1, shares.length].filter((p) => now === null || Math.abs(p - now) > 2);
  const at = (place: number) => `${((place - 0.5) / shares.length) * 100}%`;
  return (
    <div
      className="border-t border-border pt-3 @min-[34rem]:border-t-0 @min-[34rem]:pt-0"
      data-testid="outlook-places"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 text-caption text-muted-foreground">
        <p>{t("outlook.places.title")}</p>
        <p aria-hidden className="numeric">
          {t("outlook.places.often", { place: ordinal(told), times: times(told) })}
        </p>
      </div>
      <div
        aria-hidden
        className="mt-2 flex h-16 items-end border-b border-border"
        onPointerLeave={() => setAsked(null)}
      >
        {shares.map((share, i) => (
          <div
            key={i}
            className="flex h-full min-w-0 flex-1 items-end px-px"
            onPointerEnter={() => setAsked(i + 1)}
            onPointerDown={() => setAsked(i + 1)}
          >
            <span
              className="w-full rounded-t-[3px]"
              style={{
                height: `${Math.max(share > 0 ? 3 : 0, (share / top) * 100)}%`,
                backgroundColor: INK[worthOf(lines, i + 1) ?? "none"],
                opacity: asked === null || asked === i + 1 ? 0.85 : 0.35,
              }}
            />
          </div>
        ))}
      </div>
      <div aria-hidden className="numeric relative mt-1 h-4 text-caption text-subtle-foreground">
        {ticks.map((p) => (
          <span key={p} className="absolute -translate-x-1/2" style={{ left: at(p) }}>
            {p}
          </span>
        ))}
        {now !== null ? (
          <span
            className={cn(
              "absolute whitespace-nowrap font-semibold text-foreground",
              now / shares.length > 0.85
                ? "right-0"
                : now / shares.length < 0.15
                  ? "left-0"
                  : "-translate-x-1/2",
            )}
            style={
              now / shares.length > 0.85 || now / shares.length < 0.15
                ? undefined
                : { left: at(now) }
            }
          >
            {t("outlook.places.now", { place: ordinal(now) })}
          </span>
        ) : null}
      </div>
      <ul className="sr-only">
        {shares.map((share, i) =>
          share >= 0.005 ? (
            <li key={i}>
              {t("outlook.places.often", { place: ordinal(i + 1), times: times(i + 1) })}
            </li>
          ) : null,
        )}
      </ul>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
        {spread.low === spread.high
          ? t("outlook.places.at", { place: ordinal(spread.low) })
          : t("outlook.places.between", {
              low: ordinal(spread.low),
              high: ordinal(spread.high),
            })}
        {points ? ` ${points}` : null}
      </p>
    </div>
  );
}

/** What there is of one club: what it plays for, what its next match changes and where it ends. The last one goes beside where it fits. */
export function Club({
  club,
  lines,
  overline,
  all = false,
}: {
  club: OutlookTeam;
  lines: readonly OutlookLine[];
  /** Whose it is, with its crest; none in the table, where its name is the button that opened it. */
  overline?: string;
  /** With every one of its lines, also the ones that have no column in the table. */
  all?: boolean;
}) {
  const open = openLine(club);
  const sure = club.lines.findIndex((x) => x.decided === "in");
  const line = open ?? (sure >= 0 ? sure : null);
  return (
    <div className="@container">
      <div className="grid gap-x-8 gap-y-3 @min-[34rem]:grid-cols-2 @min-[34rem]:items-start">
        <div className="min-w-0 space-y-3">
          <div className="flex items-center gap-3">
            {overline ? (
              <TeamLogo src={club.team.logo_url} name={club.team.name} size={36} />
            ) : null}
            <div className="min-w-0">
              {overline ? <p className="text-caption text-muted-foreground">{overline}</p> : null}
              <p className="text-balance text-[0.9375rem] font-semibold leading-snug">
                {line !== null
                  ? saying(club.team.name, lines[line]!, club.lines[line]!)
                  : t("outlook.quiet", { team: club.team.name })}
              </p>
            </div>
          </div>
          {open !== null ? <Results club={club} line={open} /> : null}
          {club.second_team ? (
            <p className="text-sm leading-relaxed text-muted-foreground">{t("outlook.second")}</p>
          ) : null}
        </div>
        <div className="min-w-0 @min-[34rem]:col-start-2 @min-[34rem]:row-span-2 @min-[34rem]:row-start-1">
          <Places club={club} lines={lines} />
        </div>
        {all ? <AllLines club={club} lines={lines} /> : null}
      </div>
    </div>
  );
}

/** What the star of a line means: a place that a cup, or the rules, may still move. */
export function Star({ lines }: { lines: readonly OutlookLine[] }) {
  const starred = lines.filter((x) => x.conditional);
  const cup = starred.some((x) => x.kind === "continental");
  return (
    <>
      {cup ? <p className="mt-1">* {t("outlook.legend.cup")}</p> : null}
      {starred.some((x) => x.kind !== "continental") ? (
        <p className="mt-1">* {t("outlook.legend.rule")}</p>
      ) : null}
    </>
  );
}

/** Every line of a club, also the ones with no column of their own. */
function AllLines({ club, lines }: { club: OutlookTeam; lines: readonly OutlookLine[] }) {
  const told = lines
    .map((line, i) => ({ line, x: club.lines[i]! }))
    .filter(({ x }) => !["out", "little", "unsaid"].includes(markOf(x).mark));
  if (told.length < 2) return null;
  return (
    <div className="min-w-0 border-t border-border" data-testid="outlook-lines">
      <ul className="divide-y divide-border text-sm">
        {told.map(({ line, x }) => (
          <li key={`${line.kind}${line.label.es}`} className="flex justify-between gap-4 py-2">
            <span className="text-muted-foreground">
              {labelOf(line)}
              {line.conditional ? "*" : ""}
            </span>
            <span className="numeric text-right font-medium">
              {x.decided === "in" ? t("outlook.times.sure") : timesOf(x)}
            </span>
          </li>
        ))}
      </ul>
      <div className="text-caption text-subtle-foreground">
        <Star lines={told.map(({ line }) => line)} />
      </div>
    </div>
  );
}

/** In the club's own page: how its league ends for it, and the way to the whole league. Nothing where nothing can be told. */
export function TeamOutlook({
  competitionId,
  teamId,
  title,
}: {
  competitionId: number;
  teamId: number;
  /** The block's name, drawn by the page as every other of its blocks. */
  title: (all: ReactNode, body: ReactNode) => ReactNode;
}) {
  const told = useQuery(competitionApi.outlook(String(competitionId))).data?.data ?? null;
  const table = told?.tables.find((x) => x.teams.some((c) => c.team.id === teamId));
  const club = table?.teams.find((c) => c.team.id === teamId);
  if (!table || !club) return null;
  return title(
    <Link
      to="/competitions/$competitionId"
      params={{ competitionId: String(competitionId) }}
      search={{ tab: "outlook" } as never}
      className="tap-y relative inline-flex min-h-9 items-center gap-0.5 text-sm font-semibold text-primary hover:underline"
    >
      {t("outlook.allClubs")}
      <ChevronRight aria-hidden className="h-4 w-4" />
    </Link>,
    <Card className="p-4 sm:p-5">
      <Club club={club} lines={table.lines} all />
    </Card>,
  );
}
