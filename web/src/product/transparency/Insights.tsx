/**
 * The pieces of sheets T01 and T07 that need published picks (plan maestro unificado, UX-144; data from BE-044):
 *
 * - «Unidades, día a día»: the running units of the published picks as a line over the zero - its lowest point marked and said
 *   in words as well as its last one, and the same points as a table for whoever does not read charts.
 * - «Por tipo de apuesta»: the kinds of bet as one table - picks, won and lost, units, return.
 *
 * Below the minimum sample the server sends no units and the piece is not drawn: the page's summary says why, once.
 */
import { BarChart3, ChevronDown, Layers } from "lucide-react";
import { useEffect, useId, useRef, useState, type RefObject } from "react";
import { t } from "@/lib/i18n";
import { toNumber } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { fmtUnits } from "@/product/records/units";
import type {
  Transparency,
  TransparencyMarketTally,
  UnitsPoint,
} from "@/lib/api/v1/types_transparency";
import { Block, Note } from "./parts";
import { dayText, intText, roiText } from "./model";

// ---- the running units ------------------------------------------------------------------------------------------------

const WIDE = 640;
const PAD = { top: 22, right: 18, bottom: 26, left: 40 };

/** The ticks of the units' axis: whole units, the zero always among them, at most five. */
export function unitTicks(lo: number, hi: number): number[] {
  const low = Math.min(0, Math.floor(lo));
  const high = Math.max(0, Math.ceil(hi));
  const span = Math.max(1, high - low);
  const step = Math.max(1, Math.ceil(span / 4));
  const out: number[] = [];
  for (let v = Math.floor(low / step) * step; v <= high + step / 2; v += step) out.push(v);
  if (!out.includes(0)) out.push(0);
  return out.sort((a, b) => a - b);
}

export interface ChartGeometry {
  points: { x: number; y: number; units: number; day: string }[];
  ticks: { y: number; value: number }[];
  zero: number;
  lowest: number;
}

/** Where each point of the series sits in the chart (pure). The days are spread by their date, not by their index. */
export function geometry(
  series: readonly UnitsPoint[],
  W: number = WIDE,
  H: number = chartHeight(W),
): ChartGeometry | null {
  if (series.length === 0) return null;
  const values = series.map((p) => toNumber(p.units) ?? 0);
  const ticks = unitTicks(Math.min(...values), Math.max(...values));
  const yLo = ticks[0]!;
  const yHi = ticks[ticks.length - 1]!;
  const times = series.map((p) => Date.parse(`${p.day}T12:00:00Z`));
  const t0 = times[0]!;
  const t1 = times[times.length - 1]!;
  const x = (tm: number) =>
    PAD.left +
    (t1 === t0
      ? (W - PAD.left - PAD.right) / 2
      : ((tm - t0) / (t1 - t0)) * (W - PAD.left - PAD.right));
  const y = (v: number) => PAD.top + ((yHi - v) / (yHi - yLo || 1)) * (H - PAD.top - PAD.bottom);
  const points = series.map((p, i) => ({
    x: x(times[i]!),
    y: y(values[i]!),
    units: values[i]!,
    day: p.day,
  }));
  let lowest = 0;
  values.forEach((v, i) => {
    if (v < values[lowest]!) lowest = i;
  });
  return { points, ticks: ticks.map((v) => ({ y: y(v), value: v })), zero: y(0), lowest };
}

/** A phone's chart is a little shorter; the type stays at its size because the drawing is as wide as its box. */
export function chartHeight(width: number): number {
  return width < 480 ? 190 : 220;
}

/** The width the chart's box has, so the drawing is made at that size and its 12 px labels stay 12 px. */
function useBoxWidth(): [RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement | null>(null);
  const [width, setWidth] = useState(WIDE);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => {
      const w = Math.round(entry?.contentRect.width ?? WIDE);
      if (w > 0) setWidth(Math.max(200, w));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

function axisUnits(v: number): string {
  return v === 0
    ? "0"
    : t("transparency.units.axis", { value: `${v > 0 ? "+" : "−"}${Math.abs(v)}` });
}

/** The days with a settlement, or none while the server withholds the units (too few picks, or an older API). */
export function unitsOf(data: Transparency): readonly UnitsPoint[] {
  return data.series ?? [];
}

export function UnitsBlock({ data, className }: { data: Transparency; className?: string }) {
  const series = unitsOf(data);
  return series.length > 0 ? <UnitsChart series={series} className={className} /> : null;
}

function UnitsChart({
  series,
  className,
}: {
  series: readonly UnitsPoint[];
  className?: string | undefined;
}) {
  const tableId = useId();
  const [box, W] = useBoxWidth();
  const H = chartHeight(W);
  const g = geometry(series, W, H);
  if (!g) return null;
  return (
    <Block
      id="units"
      title={t("transparency.units.title")}
      subtitle={t("transparency.units.subtitle")}
      icon={<BarChart3 className="h-4 w-4" />}
      className={className}
    >
      <figure className="m-0" ref={box}>
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="h-auto w-full"
          role="img"
          aria-label={t("transparency.units.summary", {
            from: dayText(series[0]!.day),
            to: dayText(series[series.length - 1]!.day),
            last: fmtUnits(g.points[g.points.length - 1]!.units),
            low: fmtUnits(g.points[g.lowest]!.units),
            lowDay: dayText(g.points[g.lowest]!.day),
          })}
          data-testid="transparency-units-chart"
        >
          {g.ticks.map((tk) => (
            <g key={tk.value}>
              <line
                x1={PAD.left}
                x2={W - PAD.right}
                y1={tk.y}
                y2={tk.y}
                className={tk.value === 0 ? "stroke-muted-foreground/60" : "stroke-border"}
                strokeWidth={1}
              />
              <text
                x={PAD.left - 8}
                y={tk.y + 4}
                textAnchor="end"
                className="fill-subtle-foreground text-[12px]"
              >
                {axisUnits(tk.value)}
              </text>
            </g>
          ))}
          <path
            d={`M ${g.points.map((p) => `${p.x} ${p.y}`).join(" L ")} L ${g.points[g.points.length - 1]!.x} ${g.zero} L ${g.points[0]!.x} ${g.zero} Z`}
            className="fill-positive/10"
          />
          <polyline
            points={g.points.map((p) => `${p.x},${p.y}`).join(" ")}
            fill="none"
            className="stroke-positive"
            strokeWidth={2.5}
            strokeLinejoin="round"
            strokeLinecap="round"
          />
          {g.points[g.lowest]!.units < 0 ? (
            <circle
              cx={g.points[g.lowest]!.x}
              cy={g.points[g.lowest]!.y}
              r={5}
              className="fill-negative"
            />
          ) : null}
          <circle
            cx={g.points[g.points.length - 1]!.x}
            cy={g.points[g.points.length - 1]!.y}
            r={5}
            className="fill-positive"
          />
          {[0, Math.floor((g.points.length - 1) / 2), g.points.length - 1]
            .filter((i, k, arr) => arr.indexOf(i) === k)
            // on the narrowest page the three days ran into each other: the first and the last (UX-482)
            .filter((i) => W >= 260 || i === 0 || i === g.points.length - 1)
            .map((i) => (
              <text
                key={i}
                x={g.points[i]!.x}
                y={H - 6}
                textAnchor={i === 0 ? "start" : i === g.points.length - 1 ? "end" : "middle"}
                className="fill-subtle-foreground text-[12px]"
              >
                {dayText(g.points[i]!.day)}
              </text>
            ))}
        </svg>
        <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
          <span>
            {t("transparency.units.now")}{" "}
            <strong className="numeric" data-testid="transparency-units-last">
              {fmtUnits(g.points[g.points.length - 1]!.units)}
            </strong>
          </span>
          {g.points[g.lowest]!.units < 0 ? (
            <span className="text-muted-foreground">
              {t("transparency.units.lowest", {
                value: fmtUnits(g.points[g.lowest]!.units),
                day: dayText(g.points[g.lowest]!.day),
              })}
            </span>
          ) : null}
        </figcaption>
      </figure>
      <details className="group">
        <summary className="tap-y relative inline-flex w-fit cursor-pointer list-none items-center gap-1 text-sm font-semibold text-primary [&::-webkit-details-marker]:hidden">
          {t("transparency.units.asTable")}
          <ChevronDown aria-hidden className="h-4 w-4 transition-transform group-open:rotate-180" />
        </summary>
        <table id={tableId} className="mt-2 w-full text-sm" data-testid="transparency-units-table">
          <thead>
            <tr className="text-left text-caption text-subtle-foreground">
              <th scope="col" className="py-1 font-medium">
                {t("transparency.units.day")}
              </th>
              <th scope="col" className="py-1 text-right font-medium">
                {t("transparency.units.settled")}
              </th>
              <th scope="col" className="py-1 text-right font-medium">
                {t("transparency.units.total")}
              </th>
            </tr>
          </thead>
          <tbody className="numeric">
            {series.map((p) => (
              <tr key={p.day} className="border-t border-border">
                <th scope="row" className="py-1 text-left font-normal">
                  {dayText(p.day)}
                </th>
                <td className="py-1 text-right">{intText(p.settled)}</td>
                <td className="py-1 text-right">{fmtUnits(p.units)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </Block>
  );
}

// ---- «Por tipo de apuesta» ----------------------------------------------------------------------------------------------------

function unitsTone(m: TransparencyMarketTally): string {
  const n = toNumber(m.units);
  return n === null || n === 0 ? "" : n > 0 ? "text-positive" : "text-negative";
}

/** The name of a kind of bet; one the page has no word for keeps its key. */
export function betName(key: string): string {
  const names: Record<string, string> = {
    "1X2": t("transparency.byMarket.names.1X2"),
    OU: t("transparency.byMarket.names.OU"),
    BTTS: t("transparency.byMarket.names.BTTS"),
    AH: t("transparency.byMarket.names.AH"),
    DC: t("transparency.byMarket.names.DC"),
    other: t("transparency.byMarket.names.other"),
  };
  return names[key] ?? key;
}

/** Drawn once a kind of bet has enough finished picks to stand on its own: «Otros» alone says nothing. */
export function MarketsBlock({ data }: { data: Transparency }) {
  if (!data.markets.some((m) => m.market !== "other")) return null;
  return (
    <Block
      id="markets"
      title={t("transparency.byMarket.title")}
      icon={<Layers className="h-4 w-4" />}
    >
      <MarketsTable data={data} />
      {data.markets.some((m) => m.market === "other") ? (
        <Note>{t("transparency.byMarket.others", { count: data.min_sample })}</Note>
      ) : null}
    </Block>
  );
}

function MarketsTable({ data }: { data: Transparency }) {
  return (
    <div className="relative @container -mx-1 overflow-x-auto px-1">
      <table
        className="w-full min-w-[17rem] text-sm max-[339px]:min-w-0 max-[339px]:text-[0.8125rem] max-[319px]:[&_:is(td,th):not(:first-child)]:pl-2 max-[319px]:[&_thead_th]:tracking-normal max-[299px]:text-xs max-[299px]:[&_:is(td,th):not(:first-child)]:pl-1"
        data-testid="transparency-markets-table"
      >
        <thead>
          <tr className="text-left text-label text-subtle-foreground">
            <th scope="col" className="py-1.5 font-medium">
              {t("transparency.byMarket.market")}
            </th>
            <th scope="col" className="py-1.5 pl-3 text-right font-medium">
              {t("transparency.byMarket.picks")}
            </th>
            <th scope="col" className="py-1.5 pl-3 text-right font-medium">
              {t("transparency.byMarket.wonLost")}
            </th>
            <th scope="col" className="py-1.5 pl-3 text-right font-medium">
              {t("transparency.byMarket.units")}
            </th>
            <th
              scope="col"
              className="hidden py-1.5 pl-3 text-right font-medium @[26rem]:table-cell"
            >
              {t("transparency.byMarket.roi")}
            </th>
          </tr>
        </thead>
        <tbody className="numeric">
          {data.markets.map((m) => (
            <tr
              key={m.market}
              className="border-t border-border"
              data-testid={`transparency-market-${m.market}`}
            >
              <th scope="row" className="py-2 pr-2 text-left font-sans font-semibold">
                {betName(m.market)}
                {m.pending > 0 ? (
                  <span className="block text-caption font-normal text-muted-foreground">
                    {t("transparency.byMarket.pending", { count: m.pending })}
                  </span>
                ) : null}
              </th>
              <td className="py-2 pl-3 text-right">{intText(m.published)}</td>
              <td className="whitespace-nowrap py-2 pl-3 text-right">
                {intText(m.won + m.half_won)} – {intText(m.lost + m.half_lost)}
              </td>
              <td
                className={cn("whitespace-nowrap py-2 pl-3 text-right font-semibold", unitsTone(m))}
              >
                {fmtUnits(m.units)}
              </td>
              <td className="hidden py-2 pl-3 text-right @[26rem]:table-cell">{roiText(m)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
