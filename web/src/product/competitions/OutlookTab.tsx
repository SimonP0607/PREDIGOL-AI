/**
 * «Cómo termina» (UX-635; lámina X03): how the season being played ends, from the matches left played out ten thousand times. Who would be champion,
 * the race for the title day by day, the reader's own clubs with what changes with each result of their next match, and where every club ends. A tap on
 * a club of the table opens what there is of it. Under all of it, how often a count like this one has been right.
 */
import { Fragment, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Check, ChevronDown } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { linePath, stretches } from "@/components/charts/geometry";
import { Plot, TipRow } from "@/components/charts/Plot";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import { READER_REVIEW } from "@/components/analytics/readerReview";
import { Segmented } from "@/components/ui/segmented";
import { live } from "@/lib/api/v1/queries";
import type {
  OutlookLine,
  OutlookShare,
  OutlookTable,
  OutlookTeam,
  SeasonOutlook,
} from "@/lib/api/v1/types_outlook";
import { useAuth } from "@/lib/auth/AuthProvider";
import { fmtInt } from "@/lib/i18n/format";
import { dayKey, formatDateLong, formatDay, formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { competitionApi } from "./api";
import { Panel } from "./RecapTab";
import {
  apart,
  axisOf,
  dayPlaces,
  firstOf,
  isAgainst,
  linesFor,
  markOf,
  openLine,
  shortLabel,
  shortName,
  strength,
} from "./outlookModel";
import { labelOf, saying, timesOf } from "./outlookWords";
import { t } from "./text";

/** The lines of a race, in the order of who has more of the title now. */
const RACE = [
  "var(--color-chart-1)",
  "var(--color-chart-3)",
  "var(--color-chart-2)",
  "var(--color-chart-4)",
] as const;

/** The day of a match inside a sentence: «hoy», «mañana», «el sábado 9 de enero». */
function whenOf(iso: string): string {
  const day = dayKey(Date.parse(iso));
  const now = Date.now();
  if (day === dayKey(now)) return t("competitions.outlook.next.today");
  if (day === dayKey(now + 86_400_000)) return t("competitions.outlook.next.tomorrow");
  return t("competitions.outlook.next.on", { day: formatDateLong(iso) });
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
        {t(`competitions.outlook.next.${next.home ? "home" : "away"}`, {
          rival: next.rival.name,
          when: whenOf(next.kickoff_at),
        })}
      </p>
      <dl className="grid grid-cols-3 gap-2" data-testid="outlook-results">
        {boxes.map(({ k, x }) => {
          const { mark, n } = markOf(x);
          return (
            <div key={k} className="rounded-control bg-foreground/[0.04] px-2 py-2.5 text-center">
              <dt className="text-caption text-muted-foreground">
                {t(`competitions.outlook.next.${k}`)}
              </dt>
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

/** What there is of one club: what it plays for, what its next match changes and with how many points it ends. */
function Club({
  club,
  lines,
  overline,
}: {
  club: OutlookTeam;
  lines: readonly OutlookLine[];
  /** Whose it is, with its crest; none in the table, where its name is the button that opened it. */
  overline?: string;
}) {
  const open = openLine(club);
  const sure = club.lines.findIndex((x) => x.decided === "in");
  const line = open ?? (sure >= 0 ? sure : null);
  const ends = club.ends_with;
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        {overline ? <TeamLogo src={club.team.logo_url} name={club.team.name} size={36} /> : null}
        <div className="min-w-0">
          {overline ? <p className="text-caption text-muted-foreground">{overline}</p> : null}
          <p className="text-balance text-[0.9375rem] font-semibold leading-snug">
            {line !== null
              ? saying(club.team.name, lines[line]!, club.lines[line]!)
              : t("competitions.outlook.quiet", { team: club.team.name })}
          </p>
        </div>
      </div>
      {open !== null ? <Results club={club} line={open} /> : null}
      {ends ? (
        <p className="text-sm leading-relaxed text-muted-foreground">
          {ends.low === ends.high
            ? t("competitions.outlook.endsAt", { count: ends.low })
            : t("competitions.outlook.ends", { low: ends.low, high: ends.high })}
        </p>
      ) : null}
      {club.second_team ? (
        <p className="text-sm leading-relaxed text-muted-foreground">
          {t("competitions.outlook.second")}
        </p>
      ) : null}
    </div>
  );
}

function Race({ table }: { table: OutlookTable }) {
  const race = table.race;
  if (!race) return null;
  const names = new Map(table.teams.map((x) => [x.team.id, x.team.name]));
  const at = dayPlaces(race.days);
  const ticks = axisOf(race.clubs.flatMap((c) => c.shares));
  const day = (i: number) => `${race.days[i]}T12:00:00Z`;
  const last = race.days.length - 1;
  const leader = race.clubs[0]!;
  const since = Math.max(
    0,
    leader.shares.findIndex((s) => s !== null),
  );
  const times = (i: number) => timesOf({ share: leader.shares[i] ?? null, decided: null });
  const reading = {
    kind: "text" as const,
    sentence: t("competitions.outlook.raceReading", {
      team: names.get(leader.team_id) ?? "",
      day: formatDateLong(day(since)),
      from: times(since),
      to: times(last),
    }),
    n: race.days.length,
    minSample: 2,
  };
  return (
    <EvidenceChart
      evidence="E3"
      review={READER_REVIEW}
      title={t("competitions.outlook.race")}
      reading={reading}
      className="rounded-card p-4 sm:p-5"
      testId="outlook-race"
    >
      <div className="h-60" data-chart="race">
        <Plot
          margin={{ top: 10, right: 128, bottom: 24, left: 0 }}
          y={{ domain: [0, ticks.at(-1)!], ticks, format: String, width: 30 }}
          xTicks={(width) => [
            { at: 0, label: formatDay(day(0)), anchor: "start" },
            ...(width > 190 && last > 1 ? [middleOf(at, race.days, day)] : []),
            { at: 1, label: formatDay(day(last)), anchor: "end" },
          ]}
          spots={at}
          label={t("competitions.outlook.raceLabel")}
          tip={(i) => (
            <>
              <p className="text-caption text-muted-foreground">{formatDay(day(i))}</p>
              {race.clubs.map((c, k) =>
                c.shares[i] === null || c.shares[i] === undefined ? null : (
                  <TipRow
                    key={c.team_id}
                    color={RACE[k]!}
                    name={names.get(c.team_id) ?? ""}
                    value={cellText({ share: c.shares[i]!, decided: null })}
                  />
                ),
              )}
            </>
          )}
        >
          {(scale, spot) => {
            const ends = race.clubs.map((c) => scale.y((c.shares.at(-1) ?? 0) * 100));
            const said = apart(ends, 18, scale.top + 4, scale.bottom);
            return race.clubs.map((c, k) => (
              <g key={c.team_id}>
                {stretches(
                  c.shares.map((s, i) => (s === null ? null : [scale.x(at[i]!), scale.y(s * 100)])),
                ).map((points, i) => (
                  <path
                    key={i}
                    d={linePath(points)}
                    fill="none"
                    stroke={RACE[k]}
                    strokeWidth={k === 0 ? 2.5 : 2}
                    strokeLinejoin="round"
                    strokeLinecap="round"
                  />
                ))}
                <circle
                  cx={scale.x(spot === null ? 1 : at[spot]!)}
                  cy={scale.y((c.shares[spot ?? last] ?? 0) * 100)}
                  r={4}
                  fill={RACE[k]}
                  stroke="var(--color-card)"
                  strokeWidth={2}
                />
                <text
                  x={scale.right + 10}
                  y={said[k]}
                  dy="0.32em"
                  fontSize={12}
                  fontWeight={600}
                  fill="var(--color-foreground)"
                >
                  {shortName(names.get(c.team_id) ?? "")}
                  <tspan fontWeight={400} fill="var(--color-muted-foreground)">
                    {` ${cellText({ share: c.shares.at(-1) ?? null, decided: null })}`}
                  </tspan>
                </text>
              </g>
            ));
          }}
        </Plot>
      </div>
      {/* what the lines draw, as a table for a screen reader */}
      <div className="sr-only">
        <table>
          <caption>{t("competitions.outlook.raceLabel")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("competitions.outlook.col.day")}</th>
              {race.clubs.map((c) => (
                <th key={c.team_id} scope="col">
                  {names.get(c.team_id)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {race.days.map((d, i) => (
              <tr key={d}>
                <th scope="row">{formatDateLong(day(i))}</th>
                {race.clubs.map((c) => (
                  <td key={c.team_id}>{cellText({ share: c.shares[i] ?? null, decided: null })}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </EvidenceChart>
  );
}

/** The day nearest the middle of the axis. */
function middleOf(at: readonly number[], days: readonly string[], day: (i: number) => string) {
  let best = 0;
  at.forEach((x, i) => {
    if (Math.abs(x - 0.5) < Math.abs(at[best]! - 0.5)) best = i;
  });
  return { at: at[best]!, label: formatDay(day(Math.min(best, days.length - 1))) };
}

/** The figure of a cell as text: «59», «<1», «>99»; «—» where it can no longer be, or nothing is said. */
function cellText(x: OutlookShare): string {
  const { mark, n } = markOf(x);
  return mark === "little" ? "<1" : mark === "nearly" ? ">99" : mark === "number" ? String(n) : "—";
}

function Cell({
  x,
  line,
  team,
  wide,
}: {
  x: OutlookShare;
  line: OutlookLine;
  team: string;
  /** There is room for it on a wide table only. */
  wide: boolean;
}) {
  const { mark } = markOf(x);
  const told = mark !== "little" && mark !== "out" && mark !== "unsaid";
  return (
    <td
      className={cn(
        "px-0.5 py-0.5 text-center align-middle @min-[36rem]:px-1",
        wide && "hidden @min-[36rem]:table-cell",
      )}
    >
      <span
        className={cn(
          "numeric mx-auto flex h-9 w-full max-w-16 items-center justify-center rounded-md text-sm",
          told ? "font-semibold text-foreground" : "text-subtle-foreground",
        )}
        style={
          told
            ? {
                backgroundColor: `color-mix(in oklab, var(${isAgainst(line.kind) ? "--color-destructive" : "--color-primary"}) ${strength(x)}%, transparent)`,
              }
            : undefined
        }
        data-mark={mark}
      >
        {mark === "in" ? (
          <>
            <Check aria-hidden className="h-4 w-4" />
            <span className="sr-only">{saying(team, line, x)}</span>
          </>
        ) : told ? (
          cellText(x)
        ) : (
          <>
            <span aria-hidden>—</span>
            <span className="sr-only">
              {mark === "little"
                ? t("competitions.outlook.times.little")
                : mark === "out"
                  ? t("competitions.outlook.times.out")
                  : t("competitions.outlook.times.unsaid")}
            </span>
          </>
        )}
      </span>
    </td>
  );
}

function Table({ table, mine }: { table: OutlookTable; mine: ReadonlySet<number> }) {
  const [open, setOpen] = useState<number | null>(null);
  const phone = new Set(linesFor(table.lines, 3));
  const wide = new Set(linesFor(table.lines, 5));
  const shown = table.lines.map((line, i) => ({ line, i })).filter(({ i }) => wide.has(i));
  const across = shown.length + 4;
  const sure = table.teams.some((x) => x.lines.some((l, i) => wide.has(i) && l.decided === "in"));
  /** Where the last place of a line is, a rule across the table: what one place more would have given. */
  const cuts = new Set(
    table.lines.flatMap((x) =>
      x.kind === "champion" || x.first === null || x.last === null
        ? []
        : [isAgainst(x.kind) ? x.first - 1 : x.last],
    ),
  );
  return (
    <Panel
      title={t("competitions.outlook.table")}
      note={t("competitions.outlook.tableNote")}
      testId="outlook-table"
    >
      <p className="-mt-1.5 mb-3 text-caption text-muted-foreground @min-[26rem]:hidden">
        {t("competitions.outlook.tap")}
      </p>
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr className="align-bottom text-caption text-muted-foreground">
            <th scope="col" className="w-5 pb-2 text-left font-normal @min-[36rem]:w-6">
              <span className="sr-only">{t("competitions.outlook.col.place")}</span>
            </th>
            <th scope="col" className="pb-2 text-left font-normal">
              {t("competitions.outlook.col.team")}
            </th>
            <th
              scope="col"
              className="w-8 pb-2 pr-1 text-right font-normal @min-[36rem]:w-9 @min-[36rem]:pr-0"
            >
              {t("competitions.outlook.col.points")}
            </th>
            <th
              scope="col"
              className="hidden w-20 pb-2 text-center font-normal @min-[36rem]:table-cell"
            >
              {t("competitions.outlook.col.ends")}
            </th>
            {shown.map(({ line, i }) => (
              <th
                key={i}
                scope="col"
                className={cn(
                  "w-[3.125rem] px-0.5 pb-2 text-center font-normal leading-tight [hyphens:auto] @max-[18rem]:w-[2.625rem] @min-[36rem]:w-[4.25rem]",
                  !phone.has(i) && "hidden @min-[36rem]:table-cell",
                )}
              >
                <span className="@min-[36rem]:hidden">{shortLabel(labelOf(line))}</span>
                <span className="hidden @min-[36rem]:inline">{labelOf(line)}</span>
                {line.conditional ? "*" : ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.teams.map((club, r) => {
            const asked = open === club.team.id;
            const detail = `outlook-club-${club.team.id}`;
            return (
              <Fragment key={club.team.id}>
                <tr
                  className={cn(
                    "border-t",
                    r === 0
                      ? "border-border"
                      : cuts.has(r)
                        ? "border-dashed border-border-strong"
                        : "border-transparent",
                    mine.has(club.team.id) && "bg-primary/[0.06]",
                  )}
                  data-testid="outlook-row"
                >
                  <td className="numeric text-caption text-muted-foreground">{club.place ?? ""}</td>
                  <th scope="row" className="min-w-0 text-left font-normal">
                    <button
                      type="button"
                      onClick={() => setOpen(asked ? null : club.team.id)}
                      aria-expanded={asked}
                      aria-controls={detail}
                      className="flex min-h-11 w-full items-center gap-1.5 rounded-md py-1 text-left hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring @min-[36rem]:gap-2"
                    >
                      <TeamLogo
                        src={club.team.logo_url}
                        name={club.team.name}
                        size={20}
                        className="@max-[18rem]:hidden"
                      />
                      <span
                        className={cn(
                          "min-w-0 leading-snug [overflow-wrap:anywhere] @max-[18rem]:text-[0.8125rem] @max-[18rem]:[hyphens:auto]",
                          mine.has(club.team.id) && "font-semibold",
                        )}
                      >
                        {club.team.name}
                      </span>
                      <ChevronDown
                        aria-hidden
                        className={cn(
                          "ml-auto hidden h-4 w-4 shrink-0 text-subtle-foreground @min-[26rem]:block",
                          asked && "rotate-180",
                        )}
                      />
                    </button>
                  </th>
                  <td className="numeric pr-1 text-right font-semibold @min-[36rem]:pr-0">
                    {club.points}
                  </td>
                  <td className="numeric hidden text-center text-caption text-muted-foreground @min-[36rem]:table-cell">
                    {club.ends_with ? `${club.ends_with.low}–${club.ends_with.high}` : ""}
                  </td>
                  {shown.map(({ line, i }) => (
                    <Cell
                      key={i}
                      x={club.lines[i]!}
                      line={line}
                      team={club.team.name}
                      wide={!phone.has(i)}
                    />
                  ))}
                </tr>
                {asked ? (
                  <tr id={detail} data-testid="outlook-club">
                    <td colSpan={across} className="pb-4 pt-1">
                      <div className="rounded-control border border-border bg-elevated/40 p-4">
                        <Club club={club} lines={table.lines} />
                        <AllLines club={club} lines={table.lines} />
                        <Link
                          to="/teams/$teamId"
                          params={{ teamId: String(club.team.id) }}
                          className="tap-y relative mt-3 inline-flex text-sm font-medium text-primary hover:underline"
                        >
                          {t("competitions.outlook.toClub", { team: club.team.name })}
                        </Link>
                      </div>
                    </td>
                  </tr>
                ) : null}
              </Fragment>
            );
          })}
        </tbody>
      </table>
      <div className="mt-3 text-caption text-subtle-foreground">
        <p>
          {t("competitions.outlook.legend.little")}
          {sure ? ` ${t("competitions.outlook.legend.sure")}` : ""}
        </p>
        <div className="@min-[36rem]:hidden">
          <Star lines={shown.filter(({ i }) => phone.has(i)).map(({ line }) => line)} />
        </div>
        <div className="hidden @min-[36rem]:block">
          <Star lines={shown.map(({ line }) => line)} />
        </div>
      </div>
    </Panel>
  );
}

/** What the star of a line means: a place that a cup, or the rules, may still move. */
function Star({ lines }: { lines: readonly OutlookLine[] }) {
  const starred = lines.filter((x) => x.conditional);
  const cup = starred.some((x) => x.kind === "continental");
  return (
    <>
      {cup ? <p className="mt-1">* {t("competitions.outlook.legend.cup")}</p> : null}
      {starred.some((x) => x.kind !== "continental") ? (
        <p className="mt-1">* {t("competitions.outlook.legend.rule")}</p>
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
    <div className="mt-3 border-t border-border" data-testid="outlook-lines">
      <ul className="divide-y divide-border text-sm">
        {told.map(({ line, x }) => (
          <li key={`${line.kind}${line.label.es}`} className="flex justify-between gap-4 py-2">
            <span className="text-muted-foreground">
              {labelOf(line)}
              {line.conditional ? "*" : ""}
            </span>
            <span className="numeric text-right font-medium">
              {x.decided === "in" ? t("competitions.outlook.times.sure") : timesOf(x)}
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

function Head({ table, played }: { table: OutlookTable; played: number }) {
  const first = firstOf(table.lines, table.teams);
  return (
    <section
      className="surface-pitch min-w-0 rounded-feature px-5 py-5 sm:px-6"
      data-testid="outlook-head"
    >
      <p className="text-overline text-primary">
        {t("competitions.outlook.played", { n: fmtInt(played) })}
      </p>
      {first ? (
        <div className="mt-3 flex items-center gap-4">
          <TeamLogo src={first.team.team.logo_url} name={first.team.team.name} size={56} />
          <h2 className="min-w-0 text-balance font-display text-[1.375rem] font-bold leading-tight tracking-tight sm:text-2xl">
            {saying(first.team.team.name, table.lines[first.line]!, first.team.lines[first.line]!)}
          </h2>
        </div>
      ) : null}
      <p className="mt-3 text-sm leading-relaxed text-foreground-soft">
        {t("competitions.outlook.how", { count: table.left })}
      </p>
    </section>
  );
}

/** How often a count like this one has been right, and when it was made. */
function Measure({ told, table }: { told: SeasonOutlook; table: OutlookTable }) {
  const r = table.record;
  return (
    <Panel title={t("competitions.outlook.measure.title")} testId="outlook-measure">
      <div className="space-y-2 text-sm leading-relaxed text-muted-foreground">
        {r ? (
          <p>
            {t("competitions.outlook.measure.text", {
              low: r.low,
              high: r.high,
              happened: Math.round(r.happened),
              seasons: fmtInt(r.seasons),
              leagues: fmtInt(r.leagues),
            })}
          </p>
        ) : null}
        <p>
          {t("competitions.outlook.measure.asOf", {
            day: formatDateLong(told.as_of),
            time: formatTime(told.as_of),
          })}
        </p>
      </div>
    </Panel>
  );
}

const NOBODY: ReadonlySet<number> = new Set();

export function OutlookView({
  told,
  mine = NOBODY,
}: {
  told: SeasonOutlook;
  /** The teams the reader follows. */
  mine?: ReadonlySet<number>;
}) {
  const [chosen, setChosen] = useState<string | null>(null);
  const own = told.tables.find((x) => x.teams.some((c) => mine.has(c.team.id)));
  const table = told.tables.find((x) => x.key === chosen) ?? own ?? told.tables[0];
  if (!table) return <EmptyState title={t("competitions.outlook.none")} />;
  const clubs = table.teams.filter((c) => mine.has(c.team.id)).slice(0, 3);
  return (
    <div className="space-y-4" data-testid="outlook">
      {told.tables.length > 1 ? (
        <div className="relative -mx-1 overflow-x-auto px-1 py-1 [scrollbar-width:none]">
          <Segmented<string>
            full={false}
            className="min-w-max"
            value={table.key}
            onChange={setChosen}
            label={t("competitions.outlook.tables")}
            testId="outlook-tables"
            options={told.tables.map((x) => ({ value: x.key, label: x.group ?? x.name }))}
          />
        </div>
      ) : null}
      <div className="grid gap-4 sm:gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:items-start">
        <div className="min-w-0 space-y-4 sm:space-y-5">
          <Head table={table} played={told.seasons_played} />
          <Race table={table} />
          {clubs.map((club) => (
            <Card key={club.team.id} className="p-4 sm:p-5" data-testid="outlook-mine">
              <Club club={club} lines={table.lines} overline={t("competitions.outlook.mine")} />
            </Card>
          ))}
          <div className="hidden lg:block">
            <Measure told={told} table={table} />
          </div>
        </div>
        <div className="min-w-0 space-y-4 sm:space-y-5">
          <Table key={table.key} table={table} mine={mine} />
          <div className="lg:hidden">
            <Measure told={told} table={table} />
          </div>
        </div>
      </div>
    </div>
  );
}

export function OutlookTab({ id }: { id: string }) {
  const auth = useAuth();
  const outlook = useQuery(competitionApi.outlook(id));
  const favorites = useQuery({ ...live.favorites, enabled: auth.user?.role === "USER" });
  if (outlook.isPending) return <SkeletonCards count={2} />;
  if (outlook.isError)
    return (
      <Card>
        <ErrorState error={outlook.error} onRetry={() => void outlook.refetch()} />
      </Card>
    );
  const told = outlook.data.data;
  if (!told)
    return (
      <Card className="p-4">
        <EmptyState title={t("competitions.outlook.none")} />
      </Card>
    );
  const mine = new Set((favorites.data?.teams ?? []).map((x) => x.id));
  return <OutlookView told={told} mine={mine} />;
}
