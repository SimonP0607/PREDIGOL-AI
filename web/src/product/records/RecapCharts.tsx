/**
 * The two charts of «Tu recapitulación» (Recap.tsx): the units day by day and their running total. They come only when the reader has enough
 * settled records to see them (UX-364): the page does not download them for anyone else.
 */
import { useId, type ReactNode } from "react";
import { linePath, namesUnder, niceTicks, type Point } from "@/components/charts/geometry";
import { AXIS, Plot, TipRow, type Margin, type YAxis } from "@/components/charts/Plot";
import { cn } from "@/lib/utils";
import { intlTag, t } from "@/lib/i18n";
import { fmtInt, localFixed } from "@/lib/i18n/format";
import { getTimeZone, zonedInstant } from "@/lib/time";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import type { TextReading } from "@/components/analytics/evidence";
import { READER_REVIEW } from "@/components/analytics/readerReview";
import { t as rt } from "@/components/analytics/stats/readText";
import type { Recap as RecapData } from "./recapData";
import { MIN_SAMPLE } from "./sample";
import { fmtUnits } from "./units";

const POSITIVE = "var(--color-positive)";
const NEGATIVE = "var(--color-negative)";
const MARGIN: Margin = { top: 6, right: 8, bottom: 24, left: 0 };

/** Its units, on an axis of round numbers with the zero in it. */
function unitsAxis(values: readonly number[]): YAxis {
  const ticks = niceTicks(values);
  return {
    domain: [ticks[0]!, ticks.at(-1)!],
    ticks,
    format: (v) => localFixed(v, 1),
    width: 44,
  };
}

const DAY_FMT = new Map<string, Intl.DateTimeFormat>();
/** "3 oct": a day of the axis, in the reader's zone and language. */
function shortDay(day: string): string {
  const key = `${intlTag()}|${getTimeZone()}`;
  let f = DAY_FMT.get(key);
  if (!f) {
    f = new Intl.DateTimeFormat(intlTag(), {
      timeZone: getTimeZone(),
      day: "numeric",
      month: "short",
    });
    DAY_FMT.set(key, f);
  }
  return f.format(new Date(zonedInstant(day, 12)));
}

/** The reading sentence of a recap chart: its sample is the settled records (the page shows charts from `MIN_SAMPLE`). */
const sentence = (text: string, settled: number): TextReading => ({
  kind: "text",
  sentence: text,
  n: settled,
  minSample: MIN_SAMPLE,
});

const units = (n: number) => fmtUnits(Math.round(n * 100) / 100);

/** A chart of the recap: the evidence card with its reading sentence, its axes in words and a table for a screen reader. */
function RecapChart({
  title,
  axes,
  reading,
  caption,
  rows,
  children,
  testId,
}: {
  title: string;
  axes: string;
  reading: TextReading;
  caption: string;
  rows: ReadonlyArray<{ day: string; value: string }>;
  children: ReactNode;
  testId: string;
}) {
  return (
    <EvidenceChart
      evidence="E1"
      review={READER_REVIEW}
      title={title}
      axes={axes}
      reading={reading}
      terms={["units"]}
    >
      <div className="h-52" data-testid={testId}>
        {children}
      </div>
      <div className="sr-only">
        <table>
          <caption>{caption}</caption>
          <tbody>
            {rows.map((x) => (
              <tr key={x.day}>
                <th scope="row">{shortDay(x.day)}</th>
                <td>{x.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </EvidenceChart>
  );
}

function Cumulative({ r, animate }: { r: RecapData; animate: boolean }) {
  const id = useId().replace(/:/g, "");
  const last = r.days[r.days.length - 1]?.total ?? 0;
  const color = last >= 0 ? POSITIVE : NEGATIVE;
  const days = r.days.map((d) => shortDay(d.day));
  const at = (i: number) => (days.length > 1 ? i / (days.length - 1) : 0.5);
  return (
    <RecapChart
      title={rt("readchart.recap.cumulative.title")}
      axes={rt("readchart.recap.cumulative.axis")}
      reading={sentence(
        rt("readchart.recap.cumulative.read", {
          total: units(last),
          n: fmtInt(r.settled),
          days: fmtInt(r.days.length),
        }),
        r.settled,
      )}
      caption={t("records.recap.cumulative.title")}
      rows={r.days.map((d) => ({ day: d.day, value: units(d.total) }))}
      testId="recap-cumulative"
    >
      <Plot
        label={rt("readchart.recap.cumulative.title")}
        margin={MARGIN}
        y={unitsAxis(r.days.map((d) => d.total))}
        xTicks={(width) => namesUnder(days, at, width)}
        spots={days.map((_, i) => at(i))}
        tip={(i) => (
          <>
            <p className="text-muted-foreground">{days[i]}</p>
            <TipRow
              color={color}
              name={t("records.recap.cumulative.total")}
              value={units(r.days[i]!.total)}
            />
          </>
        )}
      >
        {(scale, spot) => {
          const points = r.days.map((d, i): Point => [scale.x(at(i)), scale.y(d.total)]);
          const line = linePath(points, true);
          return (
            <>
              <defs>
                <linearGradient id={`cum-${id}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={color} stopOpacity={0.21} />
                  <stop offset="100%" stopColor={color} stopOpacity={0.01} />
                </linearGradient>
              </defs>
              <path
                d={`${line}L${points.at(-1)![0]},${scale.y(0)}L${points[0]![0]},${scale.y(0)}Z`}
                fill={`url(#cum-${id})`}
                className={cn(animate && "animate-[chart-fill_900ms_ease-out]")}
              />
              <line
                x1={scale.left}
                x2={scale.right}
                y1={scale.y(0)}
                y2={scale.y(0)}
                stroke={AXIS}
              />
              <path
                d={line}
                fill="none"
                stroke={color}
                strokeWidth={2}
                strokeLinejoin="round"
                {...(animate ? { pathLength: 1, strokeDasharray: 1 } : {})}
                className={cn(animate && "animate-[chart-line_900ms_ease-out]")}
              />
              {spot !== null ? (
                <circle
                  cx={points[spot]![0]}
                  cy={points[spot]![1]}
                  r={4}
                  fill={color}
                  stroke="var(--color-card)"
                  strokeWidth={2}
                />
              ) : null}
            </>
          );
        }}
      </Plot>
    </RecapChart>
  );
}

function PerDay({ r, animate }: { r: RecapData; animate: boolean }) {
  const days = r.days.map((d) => shortDay(d.day));
  const at = (i: number) => (i + 0.5) / days.length;
  return (
    <RecapChart
      title={rt("readchart.recap.daily.title")}
      axes={rt("readchart.recap.daily.axis")}
      reading={sentence(
        r.bestDay && r.worstDay
          ? rt("readchart.recap.daily.read", {
              best: shortDay(r.bestDay.day),
              bestProfit: units(r.bestDay.profit),
              worst: shortDay(r.worstDay.day),
              worstProfit: units(r.worstDay.profit),
              days: fmtInt(r.days.length),
            })
          : rt("readchart.recap.daily.one", { days: fmtInt(r.days.length) }),
        r.settled,
      )}
      caption={t("records.recap.daily.title")}
      rows={r.days.map((d) => ({ day: d.day, value: units(d.profit) }))}
      testId="recap-daily"
    >
      <Plot
        label={rt("readchart.recap.daily.title")}
        margin={MARGIN}
        y={unitsAxis(r.days.map((d) => d.profit))}
        xTicks={(width) => namesUnder(days, at, width)}
        spots={days.map((_, i) => at(i))}
        cursor="band"
        tip={(i) => (
          <>
            <p className="text-muted-foreground">{days[i]}</p>
            <TipRow
              name={t("records.recap.daily.profit")}
              value={`${units(r.days[i]!.profit)} · ${t("records.recap.daily.count", { count: r.days[i]!.count })}`}
            />
          </>
        )}
      >
        {(scale) => {
          const zero = scale.y(0);
          const wide = Math.min(48, ((scale.right - scale.left) / days.length) * 0.8);
          return (
            <>
              {r.days.map((d, i) => (
                <path
                  key={d.day}
                  d={barPath(scale.x(at(i)) - wide / 2, wide, zero, scale.y(d.profit))}
                  fill={d.profit >= 0 ? POSITIVE : NEGATIVE}
                  className={cn(animate && "animate-[chart-bar_900ms_ease-out]")}
                  style={{ transformOrigin: `0 ${zero}px` }}
                />
              ))}
              <line x1={scale.left} x2={scale.right} y1={zero} y2={zero} stroke={AXIS} />
            </>
          );
        }}
      </Plot>
    </RecapChart>
  );
}

/** A bar from the zero to its value, rounded at the end that is not on the zero, up or down. */
function barPath(x: number, width: number, zero: number, end: number): string {
  const up = end <= zero;
  const r = Math.min(3, width / 2, Math.abs(zero - end));
  const inner = up ? end + r : end - r;
  return `M${x},${zero}V${inner}Q${x},${end},${x + r},${end}H${x + width - r}Q${x + width},${end},${x + width},${inner}V${zero}Z`;
}

/** The two charts side by side; one under the other on a phone. */
export function RecapCharts({ r, animate }: { r: RecapData; animate: boolean }) {
  return (
    <div className="grid gap-3 lg:grid-cols-2">
      <Cumulative r={r} animate={animate} />
      <PerDay r={r} animate={animate} />
    </div>
  );
}
