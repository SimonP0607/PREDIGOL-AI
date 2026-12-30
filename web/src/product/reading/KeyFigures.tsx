/**
 * AP-P07 (a): the Análisis opens with its key figures - for each side the position, the points to its zone, the form in
 * coloured chips, the xG for and against and the days of rest - and «Cómo quedaría la tabla» (if one side wins, if they
 * draw, if the other wins). Everything is read from the facts the reading already carries (`keyFigures`): nothing is
 * calculated or written here, and a figure the reading lacks leaves its row out.
 */
import { useId, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { hasKey, t } from "@/lib/i18n";
import { localFixed, localInt } from "@/lib/i18n/format";
import {
  keyFigures,
  type FormLetter,
  type KeyFigures as Figures,
  type SideFigures,
  type TableScenario,
} from "./figuresModel";
import type { MatchReading } from "@/lib/api/v1/types_reading";
import { TeamLogo } from "@/components/football/Logos";
import { NO_SPOTS, type SpotMap, type TablePlaces } from "./spots";
import { placeKey } from "./places";

interface Crests {
  homeLogo?: string | null | undefined;
  awayLogo?: string | null | undefined;
  /** The table's international spots (second audit): «Europa League» instead of «plazas internacionales». */
  spots?: SpotMap | undefined;
  /** Each side's place in that table, for the one the reading does not say (UX-600). */
  places?: TablePlaces | undefined;
}

const CHIP: Record<FormLetter, string> = {
  W: "border-positive/40 bg-positive-soft text-positive",
  D: "border-border bg-elevated text-muted-foreground",
  L: "border-negative/40 bg-negative-soft text-negative",
};

function FormChips({ letters }: { letters: FormLetter[] }) {
  // lámina P04: the form in one line of small marks per side, never wrapped into two rows; on a phone of 360 px a bit smaller, so that
  // «Forma» is whole between them (UX-407)
  return (
    <span className="inline-flex flex-nowrap justify-center gap-0.5 max-[379px]:gap-px">
      {letters.map((l, i) => (
        <span
          key={i}
          className={cn(
            "inline-flex h-[1.125rem] min-w-[1.125rem] items-center justify-center rounded-full border px-0.5 text-xs font-semibold leading-none max-[379px]:h-4 max-[379px]:min-w-4 max-[379px]:px-0",
            CHIP[l],
          )}
        >
          {t(`match.facts.formLetters.${l}`)}
        </span>
      ))}
    </span>
  );
}

/**
 * What a distance is counted from, with its preposition («de Europa League», «del descenso directo», «de la siguiente fase»), or null for
 * a zone the page does not know: never the raw code. First the concrete place of the reading (FBI_CONTEXT_PLACES on), then the one the
 * table names, and last the zone.
 */
function from(place: string | null, spot: string | null, zone: string): string | null {
  const key = placeKey(place, zone);
  if (key && hasKey(`match.keyFigures.fromPlace.${key}`))
    return t(`match.keyFigures.fromPlace.${key}`);
  if (spot) return t("match.keyFigures.fromName", { name: spot });
  return hasKey(`match.keyFigures.fromZone.${zone}`)
    ? t(`match.keyFigures.fromZone.${zone}`)
    : null;
}

/** Whole days, as the reader counts them and as the rest of the page says them (UX-505): «5 días», not «4,7 días». */
function days(d: number): string {
  const n = Math.round(d);
  return t("match.keyFigures.days", { count: n, days: localInt(n) });
}

interface Row {
  key: string;
  label: string;
  home: ReactNode;
  away: ReactNode;
}

function rows(
  h: SideFigures,
  a: SideFigures,
  spots: SpotMap = NO_SPOTS,
  places?: TablePlaces | undefined,
): Row[] {
  const out: Row[] = [];
  const dash = t("match.keyFigures.none");
  const add = (key: string, label: string, home: ReactNode | null, away: ReactNode | null) => {
    if (home === null && away === null) return;
    out.push({ key, label, home: home ?? dash, away: away ?? dash });
  };
  // the two places or none (UX-600): the one the reading does not say is in the table of this same page - Hearts, 3.º, read «—»
  const placed = h.rank !== null || a.rank !== null;
  const rank = (said: number | null, table: number | null | undefined) => {
    const place = said ?? (placed ? table : null) ?? null;
    return place === null ? null : t("match.keyFigures.rankValue", { rank: place });
  };
  add("rank", t("match.keyFigures.rank"), rank(h.rank, places?.home), rank(a.rank, places?.away));
  const gap = (s: SideFigures) => {
    if (!s.gap) return null;
    // a general «plazas internacionales» says which one when the table does: the team's own spot or the nearest above it
    const spot = s.gap.zone === "europe" && s.rank !== null ? spots.toward(s.rank) : null;
    const where = from(s.gap.place, spot, s.gap.zone);
    if (where === null) return null;
    // UX-325: level on points, not «0 a título»
    if (s.gap.points === 0) return t("match.keyFigures.gapTied", { from: where });
    return t(s.gap.direction === "up" ? "match.keyFigures.gapUp" : "match.keyFigures.gapDown", {
      count: s.gap.points,
      from: where,
    });
  };
  add("gap", t("match.keyFigures.gap"), gap(h), gap(a));
  const form = (s: SideFigures) =>
    s.form ? (
      <span className="inline-flex flex-col items-center gap-0.5">
        <FormChips letters={s.form.letters} />
        <span className="text-micro font-normal text-subtle-foreground">
          {t("match.keyFigures.formLast", { count: s.form.matches })}
        </span>
      </span>
    ) : null;
  add("form", t("match.keyFigures.form"), form(h), form(a));
  const xg = (s: SideFigures) =>
    s.xg ? `${localFixed(s.xg.for, 2)} / ${localFixed(s.xg.against, 2)}` : null;
  add("xg", t("match.keyFigures.xg"), xg(h), xg(a));
  const rest = (s: SideFigures) =>
    s.rest
      ? s.rest.atMost
        ? t("match.keyFigures.restAtMost", { days: days(s.rest.days) })
        : days(s.rest.days)
      : null;
  add("rest", t("match.keyFigures.rest"), rest(h), rest(a));
  return out;
}

/** Under 360 px the crest gives its room to the name, as in the match's tables: «Independiente» was cut in two (UX-430). */
const YIELDS = "max-[359px]:hidden";

function Names({ f, crests }: { f: Figures; crests: Crests }) {
  return (
    // half the width each: the figures leave a column between them, the names need it
    <div className="grid grid-cols-2 items-end gap-x-3 pb-1.5 text-xs font-semibold">
      <span className="flex min-w-0 items-center gap-1.5">
        <TeamLogo src={crests.homeLogo} name={f.home.team} size={20} className={YIELDS} />
        <span className="min-w-0 break-words">{f.home.team}</span>
      </span>
      <span className="flex min-w-0 items-center justify-end gap-1.5 text-right">
        <span className="min-w-0 break-words">{f.away.team}</span>
        <TeamLogo src={crests.awayLogo} name={f.away.team} size={20} className={YIELDS} />
      </span>
    </div>
  );
}

/** A side at the head of its column: its crest beside its name. */
function ColumnHead({ name, logo }: { name: string; logo: string | null | undefined }) {
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <TeamLogo src={logo} name={name} size={18} className={YIELDS} />
      <span className="min-w-0 break-words">{name}</span>
    </span>
  );
}

function scenarioLabel(s: TableScenario, f: Figures): string {
  if (s.result === "draw") return t("match.keyFigures.ifDraw");
  return t(s.result === "home_win" ? "match.keyFigures.ifHomeWin" : "match.keyFigures.ifAwayWin", {
    team: s.result === "home_win" ? f.home.team : f.away.team,
  });
}

/**
 * What a result would leave a side with (lámina P04): its points, its place, and the spot that place is (Champions, Europa,
 * Conference...) only when the whole range is the same one - under them on a phone, where a line of the three broke anywhere.
 */
function Outcome({
  points,
  places,
  spots,
}: {
  points: number;
  places: { best: number; worst: number } | null;
  spots: SpotMap;
}) {
  const spot = places && spots.at(places.best);
  return (
    <>
      <span className="whitespace-nowrap font-semibold">
        {t("match.keyFigures.points", { points })}
      </span>
      {places ? (
        <>
          {" · "}
          <span className="whitespace-nowrap">
            {places.best === places.worst
              ? t("match.keyFigures.rankValue", { rank: places.best })
              : t("match.keyFigures.rankRange", { best: places.best, worst: places.worst })}
          </span>
        </>
      ) : null}
      {places && spot && spot === spots.at(places.worst) ? (
        <span className="max-sm:block max-sm:text-xs max-sm:text-muted-foreground">
          <span className="max-sm:hidden"> · </span>
          {spot}
        </span>
      ) : null}
    </>
  );
}

/**
 * Under 390 px a row of the table is its result on a line and the two sides under it, half the width each: three columns left the away
 * side past the edge at 360 px (UX-463). The roles keep it a table for a screen reader when its boxes are not a table's.
 */
const STACKED =
  "max-[389px]:grid max-[389px]:grid-cols-2 max-[389px]:gap-x-3 max-[389px]:px-3 max-[389px]:py-2";
const HALF = "max-[389px]:p-0";

export function KeyFiguresView({
  reading,
  teams,
}: {
  reading: MatchReading;
  teams?: ({ home: string; away: string } & Crests) | undefined;
}) {
  const figures = keyFigures(reading, teams);
  const titleId = useId();
  const tableId = useId();
  if (!figures) return null;
  const list = rows(figures.home, figures.away, teams?.spots, teams?.places);
  return (
    <div className="space-y-3" data-testid="key-figures">
      {list.length ? (
        <section aria-labelledby={titleId} className="space-y-1.5">
          <h3
            id={titleId}
            className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground"
          >
            {t("match.keyFigures.title")}
          </h3>
          <div className="rounded-lg border border-border/70 bg-elevated/40 px-3 py-2">
            <Names f={figures} crests={teams ?? {}} />
            <dl>
              {list.map((r) => (
                <div
                  key={r.key}
                  data-testid={`key-figure-${r.key}`}
                  className={cn(
                    "grid min-h-11 items-center gap-x-2 max-[299px]:gap-x-1 border-t border-border/60 py-1.5",
                    // the form's marks take what they need on each side; its name, the middle - or a line of its own on the
                    // narrowest phones, where the marks leave it no room (UX-427)
                    r.key === "form"
                      ? "grid-cols-[auto_minmax(0,1fr)_auto] max-[359px]:grid-cols-2 max-[359px]:gap-y-1 max-[359px]:[&>dt]:order-first max-[359px]:[&>dt]:col-span-2"
                      : // a side is never narrower than its longest word: «internacionales» went past the card at 360 px (UX-427)
                        "grid-cols-[minmax(min-content,1fr)_minmax(0,1.1fr)_minmax(min-content,1fr)]",
                  )}
                >
                  <dd className="numeric min-w-0 break-words text-sm font-semibold">{r.home}</dd>
                  <dt className="min-w-0 break-words text-center text-caption text-subtle-foreground">
                    {r.label}
                  </dt>
                  <dd className="numeric min-w-0 break-words text-right text-sm font-semibold">
                    <span className="inline-block text-right">{r.away}</span>
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </section>
      ) : null}
      {figures.table.length ? (
        <section aria-labelledby={tableId} className="space-y-1.5" data-testid="key-figures-table">
          <h3
            id={tableId}
            className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground"
          >
            {t("match.keyFigures.tableTitle")}
          </h3>
          <div className="relative overflow-x-auto rounded-lg border border-border/70 bg-elevated/40">
            <table
              role="table"
              className="w-full text-left text-[0.8125rem] leading-snug max-[389px]:block"
            >
              <thead role="rowgroup" className="max-[389px]:block">
                <tr role="row" className={cn("align-bottom text-xs", STACKED)}>
                  <th
                    role="columnheader"
                    scope="col"
                    className="w-[26%] px-3 py-2 max-[389px]:sr-only"
                  >
                    <span className="sr-only">{t("match.keyFigures.tableTitle")}</span>
                  </th>
                  <th
                    role="columnheader"
                    scope="col"
                    className={cn("px-2 py-2 font-semibold", HALF)}
                  >
                    <ColumnHead name={figures.home.team} logo={teams?.homeLogo} />
                  </th>
                  <th
                    role="columnheader"
                    scope="col"
                    className={cn("px-3 py-2 font-semibold", HALF)}
                  >
                    <ColumnHead name={figures.away.team} logo={teams?.awayLogo} />
                  </th>
                </tr>
              </thead>
              <tbody role="rowgroup" className="max-[389px]:block">
                {figures.table.map((s) => (
                  <tr
                    key={s.result}
                    role="row"
                    data-result={s.result}
                    className={cn("border-t border-border/60", STACKED)}
                  >
                    <th
                      role="rowheader"
                      scope="row"
                      className={cn(
                        "min-h-11 px-3 py-2 font-semibold",
                        HALF,
                        "max-[389px]:col-span-2 max-[389px]:min-h-0 max-[389px]:pb-1",
                      )}
                    >
                      {scenarioLabel(s, figures)}
                    </th>
                    <td role="cell" className={cn("numeric px-2 py-2", HALF)}>
                      <Outcome
                        points={s.homePoints}
                        places={s.homePlaces}
                        spots={teams?.spots ?? NO_SPOTS}
                      />
                    </td>
                    <td role="cell" className={cn("numeric px-3 py-2", HALF)}>
                      <Outcome
                        points={s.awayPoints}
                        places={s.awayPlaces}
                        spots={teams?.spots ?? NO_SPOTS}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-caption text-subtle-foreground">{t("match.keyFigures.note")}</p>
        </section>
      ) : null}
    </div>
  );
}
