/**
 * The two charts of «Tu recapitulación» (Recap.tsx): the units day by day and their running total. They come with the charts' library
 * only when the reader has enough settled records to see them (UX-364): the page does not download it for anyone else.
 */
import { useId, type ReactNode } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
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
const GRID = "var(--color-border)";
const TICK = { fill: "var(--color-subtle-foreground)", fontSize: 12 };
const TOOLTIP = {
  contentStyle: {
    background: "var(--color-card)",
    border: "1px solid var(--color-border-strong)",
    borderRadius: 8,
    fontSize: 12,
  },
  labelStyle: { color: "var(--color-muted-foreground)" },
  itemStyle: { color: "var(--color-foreground)" },
  cursor: { fill: "var(--color-elevated)", opacity: 0.4 },
};
const DRAW_MS = 900;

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
  const data = r.days.map((d) => ({ ...d, label: shortDay(d.day) }));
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
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={`cum-${id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.35} />
              <stop offset="100%" stopColor={color} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="label" tick={TICK} tickLine={false} axisLine={false} minTickGap={16} />
          <YAxis
            tick={TICK}
            tickLine={false}
            axisLine={false}
            width={38}
            tickFormatter={(v: number) => localFixed(v, 1)}
          />
          <ReferenceLine y={0} stroke="var(--color-border-strong)" />
          <Tooltip
            {...TOOLTIP}
            formatter={(v) => [units(Number(v)), t("records.recap.cumulative.total")]}
          />
          <Area
            type="monotone"
            dataKey="total"
            stroke={color}
            strokeWidth={2}
            fill={`url(#cum-${id})`}
            isAnimationActive={animate}
            animationDuration={DRAW_MS}
            animationEasing="ease-out"
          />
        </AreaChart>
      </ResponsiveContainer>
    </RecapChart>
  );
}

function PerDay({ r, animate }: { r: RecapData; animate: boolean }) {
  const data = r.days.map((d) => ({ ...d, label: shortDay(d.day) }));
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
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="label" tick={TICK} tickLine={false} axisLine={false} minTickGap={16} />
          <YAxis
            tick={TICK}
            tickLine={false}
            axisLine={false}
            width={38}
            tickFormatter={(v: number) => localFixed(v, 1)}
          />
          <ReferenceLine y={0} stroke="var(--color-border-strong)" />
          <Tooltip
            {...TOOLTIP}
            formatter={(v, _n, item) => [
              `${units(Number(v))} · ${t("records.recap.daily.count", { count: item.payload?.count ?? 0 })}`,
              t("records.recap.daily.profit"),
            ]}
          />
          <Bar
            dataKey="profit"
            radius={[3, 3, 0, 0]}
            isAnimationActive={animate}
            animationDuration={DRAW_MS}
            animationEasing="ease-out"
          >
            {data.map((d) => (
              <Cell key={d.day} fill={d.profit >= 0 ? POSITIVE : NEGATIVE} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </RecapChart>
  );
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
