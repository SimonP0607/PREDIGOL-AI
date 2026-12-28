/**
 * The player's sheets in the profile (Módulo de Jugadores, fase 2 with the data of fase 0, BE-126): lámina J03, every match
 * of a competition season with his figures, a row that opens with all of them and the link to the match; lámina J04, the
 * season or his last 5 or 10 in total, per match or per 90, by families, and the splits. The figures are the provider's,
 * read with PrediGol's rule for its empty value (`rule`, from the API); a figure the provider does not measure is left out,
 * never shown as 0. Nothing here is a forecast.
 */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import type {
  FigureKey,
  PlayerMatchesOut,
  SheetMatch,
  SheetSplit,
} from "@/lib/api/v1/types_playermatches";
import { TeamLogo } from "@/components/football/Logos";
import { CardIcon } from "@/components/icons/football";
import { Hint } from "@/components/system/Hint";
import { Segmented } from "@/components/ui/segmented";
import { fmtInt, localFixed, localPct } from "@/lib/i18n/format";
import { useBoxWidth } from "@/lib/useBoxWidth";
import { formatDate } from "@/lib/time";
import { cn } from "@/lib/utils";
import { RatingBadge } from "@/product/match/ui";
import { countryLabel } from "@/product/matches/country";
import { ApiText } from "@/product/shared/ApiText";
import { Card, SkeletonCards } from "@/product/shared/States";
import { keeperText } from "./keeperText";
import { t } from "./profileText";
import {
  ALL_LIMIT,
  FIRST_PAGE,
  MODES,
  VENUES,
  WINDOWS,
  choiceKey,
  detailLines,
  divisionColumns,
  divisionRows,
  familiesFor,
  familyCells,
  figureOf,
  mostSay,
  isAll,
  refOf,
  scoreLine,
  sheetSum,
  splitOf,
  startsIn,
  venueMatches,
  whole,
  type CellView,
  type ChoiceRef,
  type DetailLine,
  type KeeperPoint,
  type Mode,
  type SheetWindow,
  type ShotPoint,
  type Venue,
} from "./playerSheet";
import type { PositionKey } from "./playerTabs";
import { usePlayerSheet, usePlayerSheetAll } from "./usePlayerSheet";
import { useOfWomen } from "@/product/shared/Women";

const RESULT_TONE = {
  W: "bg-primary/20 text-primary",
  D: "bg-foreground/8 text-foreground-soft",
  L: "bg-negative/18 text-negative",
} as const;

/** A rate: two decimals under 10, one above («0,54», «24,5»). */
function rate(v: number): string {
  return localFixed(v, Math.abs(v) >= 10 ? 1 : 2);
}

function ResultChip({ result }: { result: SheetMatch["result"] }) {
  if (!result) return <span className="h-6 w-6 shrink-0" aria-hidden />;
  return (
    <span
      className={cn(
        "numeric flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-xs font-extrabold",
        RESULT_TONE[result],
      )}
      title={t(`match.form.long.${result}`)}
    >
      <span aria-hidden>{t(`match.form.short.${result}`)}</span>
      <span className="sr-only">{t(`match.form.long.${result}`)}</span>
    </span>
  );
}

/** The competition seasons he played, the latest first; a name that repeats carries its country. */
function SheetPicker({
  out,
  onChange,
  withAll = false,
}: {
  out: PlayerMatchesOut;
  onChange: (next: ChoiceRef | "all") => void;
  /** J03: «Todas las competiciones» first (BE-133). */
  withAll?: boolean;
}) {
  // a name that two competitions share (two «Premier League») carries its country; two seasons of one do not
  const ids = new Map<string, Set<number>>();
  for (const c of out.choices)
    ids.set(c.competition.name, (ids.get(c.competition.name) ?? new Set()).add(c.competition.id));
  const shown = isAll(out)
    ? "all"
    : out.competition && out.season !== null
      ? choiceKey({ competition: out.competition, season: out.season })
      : "";
  if (out.choices.length + (withAll ? 1 : 0) <= 1)
    return out.competition ? (
      <p className="text-sm font-semibold" data-testid="sheet-competition">
        {out.competition.name} · {out.season}
      </p>
    ) : null;
  return (
    <label className="inline-flex min-w-0 items-center">
      <span className="sr-only">{t("playerprofile.sheet.pick")}</span>
      <select
        value={shown}
        onChange={(e) => {
          if (e.target.value === "all") return onChange("all");
          const c = out.choices.find((x) => choiceKey(x) === e.target.value);
          if (c) onChange(refOf(c));
        }}
        className="min-h-11 max-w-full truncate rounded-full border border-border bg-elevated px-3 text-sm font-medium sm:max-w-[18rem]"
        data-testid="sheet-pick"
      >
        {withAll ? (
          <option value="all">{t("playerprofile.sheet.allCompetitions", { n: ALL_LIMIT })}</option>
        ) : null}
        {out.choices.map((c) => {
          const repeated =
            (ids.get(c.competition.name)?.size ?? 0) > 1 &&
            countryLabel(c.competition.country, null);
          return (
            <option key={choiceKey(c)} value={choiceKey(c)}>
              {`${c.competition.name}${repeated ? ` (${repeated})` : ""} · ${c.season}`}
            </option>
          );
        })}
      </select>
    </label>
  );
}

/** «90′»; nothing when nobody wrote how long he played (UX-385). */
function minuteMark(minutes: number | null): string | null {
  return minutes === null ? null : t("playerprofile.sheet.minuteMark", { n: minutes });
}

/** A match's bar in the strip of minutes; without them, its mark alone. */
function minutesBar(minutes: number | null, tall: number): number {
  return Math.max(3, (Math.min(minutes ?? 0, 90) / 90) * tall);
}

function shotsText(shots: number | null, onTarget: number | null): string | null {
  if (shots === null) return null;
  const s = t("playerprofile.sheet.shotsN", { count: shots });
  return onTarget === null ? s : `${s}, ${t("playerprofile.sheet.onTargetN", { n: onTarget })}`;
}

/** «90′ · 1 gol · 3 tiros, 1 a puerta», «24′ desde el banquillo · 1 tiro» or, of a goalkeeper, «90′ · 3 paradas · 1 encajado». */
function matchLine(m: SheetMatch, position: PositionKey | null): string {
  const f = m.figures;
  return [
    [minuteMark(m.minutes), m.started === false ? t("playerprofile.fromBench") : null]
      .filter(Boolean)
      .join(" "),
    f.goals ? t("profiles.player.goalsN", { count: f.goals }) : null,
    f.assists ? t("playerprofile.assistsN", { count: f.assists }) : null,
    position === "Goalkeeper"
      ? keeperText(f.saves, f.goals_conceded)
      : shotsText(f.shots_total, f.shots_on_target),
  ]
    .filter(Boolean)
    .join(" · ");
}

function detailValue(line: DetailLine): string {
  if ("accuracy" in line && line.accuracy !== null)
    return `${fmtInt(line.value)} · ${localPct(line.accuracy / 100, 0)}`;
  if ("of" in line && line.of !== null)
    return t("playerprofile.sheet.ofN", { a: fmtInt(line.value), b: fmtInt(line.of) });
  return fmtInt(line.value);
}

/** The sheet that opens under a match: every measured figure, how he played and the link to the match. */
function MatchDetail({
  m,
  id,
  position,
}: {
  m: SheetMatch;
  id: string;
  position: PositionKey | null;
}) {
  const lines = detailLines(m, position);
  const her = useOfWomen();
  const how = [
    m.started === null
      ? null
      : m.started
        ? t("playerprofile.sheet.started")
        : t("playerprofile.sheet.bench"),
    m.captain ? her(t("playerprofile.sheet.captain")) : null,
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <div id={id} className="space-y-3 px-2 pb-3 pt-1" data-testid="sheet-detail">
      {lines.length > 0 ? (
        <dl className="grid grid-cols-2 gap-x-6 gap-y-1.5 text-sm sm:grid-cols-3 lg:grid-cols-4">
          {m.minutes !== null ? (
            <div className="flex items-baseline justify-between gap-2">
              <dt className="text-muted-foreground">{t("playerprofile.sheet.label.minutes")}</dt>
              <dd className="numeric font-semibold">{minuteMark(m.minutes)}</dd>
            </div>
          ) : null}
          {lines.map((l) => (
            <div key={l.key} className="flex items-baseline justify-between gap-2">
              <dt className="text-muted-foreground">{t(`playerprofile.sheet.label.${l.key}`)}</dt>
              <dd className="numeric font-semibold">{detailValue(l)}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="text-sm text-muted-foreground">{t("playerprofile.sheet.noDetail")}</p>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-caption text-muted-foreground">
          {[how, t("playerprofile.sheet.detailNote")].join(" · ")}
        </p>
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(m.fixture_id) }}
          className="inline-flex min-h-11 items-center text-sm font-semibold text-primary"
        >
          {t("playerprofile.sheet.seeMatch")}
        </Link>
      </div>
    </div>
  );
}

/** The cells of a row of the table: a player's or a goalkeeper's. */
function tableColumns(position: PositionKey | null): Array<FigureKey | "cards"> {
  return position === "Goalkeeper"
    ? ["saves", "goals_conceded", "penalties_saved", "passes_total", "cards"]
    : [
        "goals",
        "assists",
        "shots_total",
        "shots_on_target",
        "passes_key",
        "dribbles_success",
        "fouls_drawn",
        "cards",
      ];
}

/** His cards in a match as the timeline draws them, with their number for a screen reader; «—» without any. */
function Cards({ m }: { m: SheetMatch }) {
  const y = m.figures.yellow_cards ?? 0;
  const r = m.figures.red_cards ?? 0;
  if (y === 0 && r === 0) return <>—</>;
  return (
    <span className="inline-flex items-center gap-1">
      {y > 0 ? <CardIcon tone="yellow" /> : null}
      {r > 0 ? <CardIcon tone="red" /> : null}
      <span className="sr-only">
        {[
          y > 0 ? `${t("playerprofile.sheet.label.yellow_cards")}: ${y}` : null,
          r > 0 ? `${t("playerprofile.sheet.label.red_cards")}: ${r}` : null,
        ]
          .filter(Boolean)
          .join(", ")}
      </span>
    </span>
  );
}

function Cell({ m, k }: { m: SheetMatch; k: FigureKey | "cards" }) {
  if (k === "cards") return <Cards m={m} />;
  const v = m.figures[k];
  return <>{v === null || v === undefined ? "—" : fmtInt(v)}</>;
}

/** The column heads with a longer name on a tap. */
const LONG_HEAD = new Set([
  "result",
  "minutes",
  "assists",
  "fouls_drawn",
  "cards",
  "penalties_saved",
]);
/** The figures with a definition on a tap (J04): goals per shot and duels won. */
const DEFINED = new Set(["conversion_pct", "duels_won"]);

function ColHead({ k }: { k: string }) {
  const short = t(`playerprofile.sheet.col.${k}`);
  return LONG_HEAD.has(k) ? (
    <Hint text={t(`playerprofile.sheet.colLong.${k}`)} className="uppercase">
      {short}
    </Hint>
  ) : (
    <>{short}</>
  );
}

/**
 * Lámina J03: the competition season's matches, newest first, filtered by venue; ten at first and a button for the rest.
 * On a phone and a tablet a list whose rows open; from 1024 px a table with the figures of his position. `fallback` is the
 * list the profile had before (from the player's page) for when the sheets do not answer.
 */
export function SheetMatches({
  playerId,
  position,
  fallback,
  initialVenue = "all",
  initialOpen = [],
  initialChoice = "all",
}: {
  playerId: string;
  position: PositionKey | null;
  fallback: React.ReactNode;
  initialVenue?: Venue;
  /** Matches open from the start (a test draws the sheet that opens without a tap). */
  initialOpen?: readonly number[];
  /** «Todas las competiciones» (BE-133) until the reader chooses a competition season. */
  initialChoice?: ChoiceRef | "all";
}) {
  const [choice, setChoice] = useState<ChoiceRef | "all">(initialChoice);
  const [venue, setVenue] = useState<Venue>(initialVenue);
  const [all, setAll] = useState(false);
  const [open, setOpen] = useState<ReadonlySet<number>>(() => new Set(initialOpen));
  const wantsAll = choice === "all";
  const qa = usePlayerSheetAll(playerId, wantsAll);
  // without BE-133, or if it fails, the competition season the API gives by default; and where nobody knows which were his last (UX-385)
  const allView = wantsAll && !qa.isError && qa.data?.data?.matches.length !== 0;
  const qs = usePlayerSheet(playerId, choice === "all" ? null : choice, !allView);
  const q = allView ? qa : qs;
  if (q.isPending) return <SkeletonCards count={2} />;
  const out = q.data?.data ?? null;
  if (q.isError || !out || out.matches.length === 0) return <>{fallback}</>;
  const every = isAll(out);
  const known = whole(out);
  const rows = venueMatches(out.matches, venue);
  const shown = all ? rows : rows.slice(0, FIRST_PAGE);
  const sum = sheetSum(rows);
  const toggle = (id: number) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  // a column that most of these matches do not measure is left out (UX-379, UX-558): each match says its own under its row
  const cols = tableColumns(position).filter(
    (k) => k === "cards" || mostSay(rows, (m) => m.figures[k]),
  );
  const rated = mostSay(rows, (m) => m.rating);
  const line = [
    known ? t("playerprofile.matchesN", { count: sum.matches }) : null,
    known ? t("playerprofile.minutesN", { n: fmtInt(sum.minutes) }) : null,
    ...(position === "Goalkeeper"
      ? [keeperText(sum.saves, sum.conceded, sum.cleanSheets)]
      : [
          sum.goals !== null ? t("profiles.player.goalsN", { count: sum.goals }) : null,
          sum.assists !== null ? t("playerprofile.assistsN", { count: sum.assists }) : null,
          shotsText(sum.shots, sum.onTarget),
        ]),
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <Card className="space-y-3 p-3 sm:p-4" data-testid="sheet-matches">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <SheetPicker
          out={out}
          withAll
          onChange={(c) => {
            setChoice(c);
            setAll(false);
            setOpen(new Set());
          }}
        />
        <Segmented<Venue>
          value={venue}
          onChange={(v) => {
            setVenue(v);
            setAll(false);
          }}
          label={t("playerprofile.sheet.venueLabel")}
          options={VENUES.map((v) => ({ value: v, label: t(`playerprofile.sheet.venue.${v}`) }))}
          testId="sheet-venue"
        />
      </div>
      <p className="text-sm text-muted-foreground" data-testid="sheet-sum">
        {line}
      </p>
      {known ? null : (
        <p className="text-caption text-muted-foreground">{t("playerprofile.sheet.partly")}</p>
      )}
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("playerprofile.sheet.noneVenue")}</p>
      ) : (
        <>
          <ul className="divide-y divide-border lg:hidden" data-testid="sheet-list">
            {shown.map((m) => {
              const s = scoreLine(m);
              const rating = m.rating;
              const isOpen = open.has(m.fixture_id);
              const id = `sheet-l-${m.fixture_id}`;
              return (
                <li key={m.fixture_id}>
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={id}
                    onClick={() => toggle(m.fixture_id)}
                    className="flex min-h-14 w-full items-center gap-3 px-1 py-2.5 text-left"
                  >
                    <ResultChip result={m.result} />
                    <span className="min-w-0 flex-1">
                      <span className="block text-caption text-muted-foreground">
                        {[
                          formatDate(m.kickoff_at),
                          every ? (m.competition?.name ?? null) : null,
                          t(`playerprofile.sheet.venue.${m.venue}`),
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </span>
                      <span className="block text-sm font-semibold">
                        {s.score ? `${s.home} ${s.score} ${s.away}` : `${s.home} – ${s.away}`}
                      </span>
                      <span className="block text-caption text-muted-foreground">
                        {matchLine(m, position)}
                      </span>
                    </span>
                    {rating !== null ? <RatingBadge value={rating} /> : null}
                    <ChevronDown
                      aria-hidden
                      className={cn(
                        "h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
                        isOpen && "rotate-180",
                      )}
                    />
                    <span className="sr-only">{t("playerprofile.sheet.open")}</span>
                  </button>
                  {isOpen ? <MatchDetail m={m} id={id} position={position} /> : null}
                </li>
              );
            })}
          </ul>
          <div className="relative hidden overflow-x-auto lg:block">
            <table className="w-full text-sm" data-testid="sheet-table">
              <thead>
                <tr className="text-left text-label text-subtle-foreground">
                  <th scope="col" className="py-1 pr-2 font-medium">
                    {t("playerprofile.sheet.col.date")}
                  </th>
                  <th scope="col" className="py-1 pr-2 font-medium">
                    {t("playerprofile.sheet.col.match")}
                  </th>
                  <th scope="col" className="px-1 py-1 text-center font-medium">
                    <ColHead k="result" />
                  </th>
                  <th scope="col" className="px-1 py-1 text-right font-medium">
                    <ColHead k="minutes" />
                  </th>
                  {cols.map((c) => (
                    <th key={c} scope="col" className="px-1 py-1 text-right font-medium">
                      <ColHead k={c} />
                    </th>
                  ))}
                  {rated ? (
                    <th scope="col" className="px-1 py-1 text-right font-medium">
                      {t("playerprofile.sheet.col.rating")}
                    </th>
                  ) : null}
                  <th scope="col" className="py-1 pl-1 text-right font-medium">
                    <span className="sr-only">{t("playerprofile.sheet.col.detail")}</span>
                  </th>
                </tr>
              </thead>
              {shown.map((m) => {
                const s = scoreLine(m);
                const isOpen = open.has(m.fixture_id);
                const id = `sheet-t-${m.fixture_id}`;
                return (
                  <tbody key={m.fixture_id} className="numeric border-t border-border">
                    <tr>
                      <td className="whitespace-nowrap py-2 pr-2 text-muted-foreground">
                        {formatDate(m.kickoff_at)}
                      </td>
                      <td className="py-2 pr-2">
                        <span className="block font-semibold">
                          {s.score ? `${s.home} ${s.score} ${s.away}` : `${s.home} – ${s.away}`}
                        </span>
                        <span className="block text-caption text-muted-foreground">
                          {[
                            every ? (m.competition?.name ?? null) : null,
                            t(`playerprofile.sheet.venue.${m.venue}`),
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </span>
                      </td>
                      <td className="px-1 py-2">
                        <span className="flex justify-center">
                          <ResultChip result={m.result} />
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-1 py-2 text-right">
                        {minuteMark(m.minutes) ?? "—"}
                        {m.started !== null ? (
                          <span className="block text-caption text-muted-foreground">
                            {m.started ? t("playerprofile.starter") : t("playerprofile.fromBench")}
                          </span>
                        ) : null}
                      </td>
                      {cols.map((c) => (
                        <td key={c} className="whitespace-nowrap px-1 py-2 text-right">
                          <Cell m={m} k={c} />
                        </td>
                      ))}
                      {rated ? (
                        <td className="px-1 py-2 text-right">
                          {m.rating !== null ? (
                            <span className="flex justify-end">
                              <RatingBadge value={m.rating} />
                            </span>
                          ) : (
                            "—"
                          )}
                        </td>
                      ) : null}
                      <td className="py-2 pl-1 text-right">
                        <button
                          type="button"
                          aria-expanded={isOpen}
                          aria-controls={id}
                          onClick={() => toggle(m.fixture_id)}
                          className="inline-flex h-11 w-11 items-center justify-center rounded-lg hover:bg-elevated"
                        >
                          <ChevronDown
                            aria-hidden
                            className={cn("h-4 w-4 transition-transform", isOpen && "rotate-180")}
                          />
                          <span className="sr-only">{t("playerprofile.sheet.open")}</span>
                        </button>
                      </td>
                    </tr>
                    {isOpen ? (
                      <tr>
                        <td colSpan={cols.length + (rated ? 6 : 5)} className="bg-elevated/40">
                          <MatchDetail m={m} id={id} position={position} />
                        </td>
                      </tr>
                    ) : null}
                  </tbody>
                );
              })}
            </table>
          </div>
          {!all && rows.length > FIRST_PAGE ? (
            <button
              type="button"
              onClick={() => setAll(true)}
              className="inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-border text-sm font-semibold hover:border-primary hover:text-primary"
              data-testid="sheet-more"
            >
              {t("playerprofile.sheet.more", { count: rows.length - FIRST_PAGE })}
            </button>
          ) : null}
        </>
      )}
      {rows.some((m) => m.rating !== null) ? (
        <p className="text-caption text-muted-foreground">{t("playerprofile.matchesHint")}</p>
      ) : null}
    </Card>
  );
}

function CellValue({ v, mode }: { v: CellView; mode: Mode }) {
  if (v.cell.kind === "ratio")
    return <>{v.cell.asRate ? localFixed(v.value / 100, 2) : localPct(v.value / 100, 0)}</>;
  if (v.cell.totalOnly || mode === "total") return <>{fmtInt(v.value)}</>;
  return <>{rate(v.value)}</>;
}

function cellUnder(v: CellView, mode: Mode): string | null {
  if (v.of)
    return t("playerprofile.sheet.ofN", { a: fmtInt(v.of.numerator), b: fmtInt(v.of.denominator) });
  // among rates, a count says that it is one; among counts, «0 · 0 en total» said it twice (UX-511)
  if (v.cell.kind === "count" && v.cell.totalOnly)
    return mode === "total" ? null : t("playerprofile.sheet.inTotal", { n: fmtInt(v.value) });
  if (v.total !== null) return t("playerprofile.sheet.inTotal", { n: fmtInt(v.total) });
  return null;
}

function CellLabel({ v }: { v: CellView }) {
  const label =
    v.cell.kind === "ratio"
      ? t(`playerprofile.sheet.ratio.${v.cell.key}`)
      : t(`playerprofile.sheet.label.${v.cell.key}`);
  return DEFINED.has(v.cell.key) ? (
    <Hint text={t(`playerprofile.sheet.define.${v.cell.key}`)}>{label}</Hint>
  ) : (
    <>{label}</>
  );
}

function DivisionsTable({
  out,
  position,
}: {
  out: PlayerMatchesOut;
  position: PositionKey | null;
}) {
  const rows = divisionRows(out);
  const cols = divisionColumns(position).filter((c) =>
    rows.some((s) => {
      const f = figureOf(s, c);
      return (f?.total ?? f?.per90 ?? null) !== null;
    }),
  );
  if (rows.length === 0) return null;
  return (
    <Card className="space-y-3 p-4 sm:p-5" data-testid="sheet-divisions">
      <h2 className="text-subheading">{t("playerprofile.sheet.divisions")}</h2>
      <div className="relative -mx-1 overflow-x-auto px-1">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-label text-subtle-foreground">
              <th scope="col" className="py-1 font-medium">
                {t("playerprofile.sheet.divCol.split")}
              </th>
              <th scope="col" className="py-1 text-right font-medium">
                {t("playerprofile.sheet.divCol.minutes")}
              </th>
              {cols.map((c) => (
                <th key={c} scope="col" className="py-1 pl-2 text-right font-medium">
                  {t(`playerprofile.sheet.col.${c}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="numeric">
            {rows.map((s) => {
              const short = (s.minutes ?? 0) < out.min_minutes;
              return (
                <tr
                  key={s.key}
                  className={cn("border-t border-border", short && "text-subtle-foreground")}
                  data-short={short ? "1" : undefined}
                >
                  <th scope="row" className="py-1.5 pr-2 text-left font-semibold">
                    {t(`playerprofile.sheet.split.${s.key}`)}
                    <span className="block text-caption font-normal text-muted-foreground">
                      {[
                        t("playerprofile.matchesN", { count: s.matches ?? 0 }),
                        short ? t("playerprofile.sheet.shortSample") : null,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  </th>
                  <td className="py-1.5 text-right">{fmtInt(s.minutes)}</td>
                  {cols.map((c) => {
                    const f = figureOf(s, c);
                    return (
                      <td key={c} className="py-1.5 pl-2 text-right">
                        {f?.per90 !== null && f?.per90 !== undefined ? rate(f.per90) : "—"}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-caption text-muted-foreground">
        {t("playerprofile.sheet.divNote", { min: fmtInt(out.min_minutes) })}
      </p>
    </Card>
  );
}

const allZero = (cells: readonly CellView[]): boolean => cells.every((v) => v.value === 0);

function Families({
  split,
  position,
  mode,
}: {
  split: SheetSplit;
  position: PositionKey | null;
  mode: Mode;
}) {
  const her = useOfWomen();
  const families = familiesFor(position)
    .map((f) => ({ f, cells: familyCells(split, f, mode) }))
    // a player who has nothing to do with penalties is not told four zeros of them
    .filter((x) => x.cells.length > 0 && !(x.f.key === "penalties" && allZero(x.cells)));
  if (families.length === 0)
    return (
      <Card className="p-4">
        <p className="text-sm text-muted-foreground">{t("playerprofile.sheet.empty")}</p>
      </Card>
    );
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" data-testid="sheet-families">
      {families.map(({ f, cells }) => (
        <Card key={f.key} className="space-y-2 p-4" data-testid={`sheet-family-${f.key}`}>
          <h2 className="text-subheading">{her(t(`playerprofile.sheet.family.${f.key}`))}</h2>
          {/* two by two: one figure per line was three screens of a phone (UX-511) */}
          <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5">
            {cells.map((v) => {
              const under = cellUnder(v, mode);
              return (
                <div key={v.cell.key} className="min-w-0">
                  <dt className="break-words text-caption text-muted-foreground">
                    <CellLabel v={v} />
                  </dt>
                  <dd className="flex flex-wrap items-baseline gap-x-1.5">
                    <span
                      className={cn(
                        "numeric font-display text-lg font-semibold",
                        v.short && "text-subtle-foreground",
                      )}
                      data-short={v.short ? "1" : undefined}
                    >
                      <CellValue v={v} mode={mode} />
                    </span>
                    {under ? (
                      <span className="numeric text-caption text-muted-foreground">{under}</span>
                    ) : null}
                  </dd>
                </div>
              );
            })}
          </dl>
        </Card>
      ))}
    </div>
  );
}

/**
 * Lámina J04: a competition season of his, in total (first, UX-511), per match or per 90, for the season or his last 5 or 10;
 * the families of his position and the splits. Nothing when the sheets do not answer (the tab keeps its other blocks).
 */
export function SheetStats({
  playerId,
  position,
  initialMode = "total",
  initialWindow = "season",
  view = "figures",
}: {
  playerId: string;
  position: PositionKey | null;
  /** Whole counts first (UX-511): «15 goles» is what a reader looks for; the rates, one tap away. */
  initialMode?: Mode;
  initialWindow?: SheetWindow;
  /** The part on screen on a phone and a tablet, where they go one at a time; at the desk, both. */
  view?: "figures" | "splits" | null;
}) {
  const [choice, setChoice] = useState<ChoiceRef | null>(null);
  const [mode, setMode] = useState<Mode>(initialMode);
  const [span, setSpan] = useState<SheetWindow>(initialWindow);
  const q = usePlayerSheet(playerId, choice);
  if (q.isPending) return <SkeletonCards count={2} />;
  const out = q.data?.data ?? null;
  if (q.isError || !out || out.matches.length === 0) return null;
  // where nobody knows how many he played (UX-385) there is neither a mean nor a window to choose
  const known = whole(out);
  const shown = known ? mode : "total";
  const split = splitOf(out, known ? span : "season");
  const meta = split?.matches
    ? [
        t("playerprofile.matchesN", { count: split.matches }),
        t("playerprofile.minutesN", { n: fmtInt(split.minutes) }),
        t("playerprofile.sheet.startsN", { n: startsIn(out, span) }),
      ].join(" · ")
    : null;
  return (
    <section
      className={cn("flex min-w-0 flex-col gap-4", view === null && "max-lg:hidden")}
      data-testid="sheet-stats"
    >
      <Card className="space-y-3 p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <SheetPicker out={out} onChange={(c) => c !== "all" && setChoice(c)} />
        </div>
        {known ? (
          <div
            className={cn(
              "flex flex-wrap items-center gap-2",
              view !== "figures" && "max-lg:hidden",
            )}
          >
            <Segmented<Mode>
              value={mode}
              onChange={setMode}
              label={t("playerprofile.sheet.modeLabel")}
              options={MODES.map((m) => ({ value: m, label: t(`playerprofile.sheet.mode.${m}`) }))}
              testId="sheet-mode"
            />
            <Segmented<SheetWindow>
              full
              className="w-full sm:w-72"
              value={span}
              onChange={setSpan}
              label={t("playerprofile.sheet.windowLabel")}
              options={WINDOWS.map((w) => ({
                value: w,
                label: t(`playerprofile.sheet.window.${w}`),
              }))}
              testId="sheet-window"
            />
          </div>
        ) : null}
        <div className={cn("space-y-1", view !== "figures" && "max-lg:hidden")}>
          {meta ? (
            <p className="text-sm text-muted-foreground" data-testid="sheet-meta">
              {meta}
            </p>
          ) : null}
          {!known || shown !== "total" ? (
            <p className="text-caption text-muted-foreground">
              {t(known ? `playerprofile.sheet.note.${shown}` : "playerprofile.sheet.partly")}{" "}
              {shown !== "total" && (split?.minutes ?? 0) < out.min_minutes
                ? t("playerprofile.sheet.shortNote", { min: fmtInt(out.min_minutes) })
                : null}
            </p>
          ) : null}
        </div>
      </Card>
      {split ? (
        <div className={cn("min-w-0", view !== "figures" && "max-lg:hidden")}>
          <Families split={split} position={position} mode={shown} />
        </div>
      ) : null}
      <div className={cn("min-w-0 empty:hidden", view !== "splits" && "max-lg:hidden")}>
        <DivisionsTable out={out} position={position} />
      </div>
      {/* how the figures are counted, for who asks: it was three lines of method under every player */}
      <details className="group text-caption text-muted-foreground">
        <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 font-semibold focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
          <ChevronDown aria-hidden className="h-4 w-4 transition-transform group-open:rotate-180" />
          {t("playerprofile.sheet.howCounted")}
        </summary>
        <p className="pt-1">
          <ApiText said={out.rule} /> <ApiText said={out.rating_label} />
        </p>
      </details>
    </section>
  );
}

/** Whose match each bar is, as lámina J02 says it under the strip of minutes: the rival's crest, at the step of the bars. */
function Rivals({
  points,
}: {
  points: ReadonlyArray<Pick<ShotPoint, "fixtureId" | "opponent" | "opponentLogo">>;
}) {
  return (
    <div
      aria-hidden
      className="mt-1.5 grid"
      style={{ gridTemplateColumns: `repeat(${points.length}, minmax(0, 1fr))` }}
      data-testid="player-form-rivals"
    >
      {points.map((p) => (
        <span key={p.fixtureId} title={p.opponent} className="flex justify-center">
          <TeamLogo src={p.opponentLogo} name={p.opponent} size={18} />
        </span>
      ))}
    </div>
  );
}

/**
 * Lámina J02 «Forma» with his shots (BE-133, every competition): a bar of shots per match with the ones on target inside it
 * in green, a dot per goal above it, his minutes in a strip below (darker: from the bench) and the rival's crest; the oldest
 * on the left. A match without player figures has no bar, only its minutes. Drawn at its box's width and always 160 px high
 * (UX-329).
 */
export function ShotsFormChart({ points, label }: { points: readonly ShotPoint[]; label: string }) {
  const [box, W] = useBoxWidth<HTMLDivElement>(320);
  const H = 160;
  const slot = W / Math.max(points.length, 1);
  const bar = Math.min(28, slot * 0.6);
  const base = 118;
  const tall = 78;
  const most = Math.max(4, ...points.map((p) => p.shots ?? 0));
  const strip = 156;
  const stripTall = 28;
  return (
    <div ref={box} className="w-full">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width="100%"
        height={H}
        className="block"
        role="img"
        aria-label={label}
        data-testid="player-form-shots"
      >
        <line x1="0" y1={base} x2={W} y2={base} className="stroke-border" strokeWidth="1" />
        {points.map((p, i) => {
          const x = i * slot + (slot - bar) / 2;
          const shots = p.shots ?? 0;
          const h = shots > 0 ? Math.max(4, (shots / most) * tall) : 0;
          const on = p.onTarget ?? 0;
          const hOn = on > 0 ? Math.max(4, (Math.min(on, shots || on) / most) * tall) : 0;
          const minutes = minutesBar(p.minutes, stripTall);
          return (
            <g key={p.fixtureId}>
              <title>
                {[
                  t("profiles.player.against", { team: p.opponent }),
                  p.competition,
                  minuteMark(p.minutes),
                  p.bench ? t("playerprofile.fromBench") : t("playerprofile.starter"),
                  p.goals > 0 ? t("profiles.player.goalsN", { count: p.goals }) : null,
                  shotsText(p.shots, p.onTarget),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </title>
              {h > 0 ? (
                <rect
                  x={x}
                  y={base - h}
                  width={bar}
                  height={h}
                  rx="4"
                  className="fill-muted-foreground/40"
                />
              ) : null}
              {hOn > 0 ? (
                <rect
                  x={x}
                  y={base - hOn}
                  width={bar}
                  height={hOn}
                  rx="4"
                  className="fill-positive"
                />
              ) : null}
              {Array.from({ length: Math.min(p.goals, 3) }, (_, k) => (
                <circle
                  key={k}
                  cx={x + bar / 2}
                  cy={base - h - 9 - k * 12}
                  r="5"
                  className="fill-foreground stroke-card"
                  strokeWidth="2"
                />
              ))}
              <rect
                x={x}
                y={strip - minutes}
                width={bar}
                height={minutes}
                rx="3"
                className={p.bench ? "fill-border" : "fill-muted-foreground/70"}
              />
            </g>
          );
        })}
      </svg>
      <Rivals points={points} />
    </div>
  );
}

/**
 * A goalkeeper's form (UX-358), drawn as the one of the rest: a bar per match with what came to his goal - the saves in green and, above
 * them, the goals in white, as his board says it («49 parados · 14 goles») - and his minutes in the strip below. A match that does not
 * say what he saved has only its goals; one that says neither, only its minutes.
 */
export function KeeperFormChart({
  points,
  label,
}: {
  points: readonly KeeperPoint[];
  label: string;
}) {
  const [box, W] = useBoxWidth<HTMLDivElement>(320);
  const H = 160;
  const slot = W / Math.max(points.length, 1);
  const bar = Math.min(28, slot * 0.6);
  const base = 118;
  const tall = 104;
  const most = Math.max(4, ...points.map((p) => (p.saves ?? 0) + (p.conceded ?? 0)));
  const strip = 156;
  const stripTall = 28;
  const unit = tall / most;
  return (
    <div ref={box} className="w-full">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width="100%"
        height={H}
        className="block"
        role="img"
        aria-label={label}
        data-testid="player-form-keeper"
      >
        <line x1="0" y1={base} x2={W} y2={base} className="stroke-border" strokeWidth="1" />
        {points.map((p, i) => {
          const x = i * slot + (slot - bar) / 2;
          const saved = (p.saves ?? 0) * unit;
          const goals = (p.conceded ?? 0) * unit;
          const gap = saved > 0 && goals > 0 ? 2 : 0;
          const minutes = minutesBar(p.minutes, stripTall);
          return (
            <g key={p.fixtureId}>
              <title>
                {[
                  t("profiles.player.against", { team: p.opponent }),
                  p.competition,
                  minuteMark(p.minutes),
                  p.bench ? t("playerprofile.fromBench") : t("playerprofile.starter"),
                  keeperText(p.saves, p.conceded),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </title>
              {saved > 0 ? (
                <rect
                  x={x}
                  y={base - saved}
                  width={bar}
                  height={saved}
                  rx="4"
                  className="fill-positive"
                />
              ) : null}
              {goals > 0 ? (
                <rect
                  x={x}
                  y={base - saved - goals}
                  width={bar}
                  height={goals - gap}
                  rx="4"
                  className="fill-foreground"
                />
              ) : null}
              <rect
                x={x}
                y={strip - minutes}
                width={bar}
                height={minutes}
                rx="3"
                className={p.bench ? "fill-border" : "fill-muted-foreground/70"}
              />
            </g>
          );
        })}
      </svg>
      <Rivals points={points} />
    </div>
  );
}
