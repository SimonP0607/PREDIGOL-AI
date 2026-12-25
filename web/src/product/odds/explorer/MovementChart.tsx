/**
 * The movement charts, loaded only when a reader opens «Movimiento» (React.lazy): recharts never travels in the explorer's
 * own bundle (plan Cuotas, E17). One small chart per selection on a shared time axis, each with its own price range (a
 * favourite at 1,20 and an outsider at 19,50 cannot share one); the summary with its arrow is drawn by the panel, outside.
 */
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { dayKey, formatDate, formatDay, formatTime } from "@/lib/time";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import { READER_REVIEW } from "@/components/analytics/readerReview";
import { t as r } from "@/components/analytics/stats/readText";
import { oddsDomain, oddsTicks, type MovePoint } from "../movement";
import { movementReading } from "../movementReading";

const LINE = "var(--color-info)";
const SURFACE = "var(--color-card)";

const stamp = (v: number) => `${formatDate(v)} ${formatTime(v)}`;

/** Under this width the two dates with their weekday run into each other, and go without it (a phone's large letters, UX-484). */
const ROOM_FOR_WEEKDAYS = 150;

/** The first and the last instant, each inside its end of the axis: centred on it, the chart cut the last one in half (UX-436). */
function EndTick({
  x,
  y,
  index,
  payload,
  width,
  sameDay,
}: {
  x?: number;
  y?: number;
  index?: number;
  payload?: { value: number };
  /** The axis' own, from the chart. */
  width?: number;
  sameDay: boolean;
}) {
  if (!payload) return null;
  const date = width !== undefined && width < ROOM_FOR_WEEKDAYS ? formatDay : formatDate;
  return (
    <text
      x={x}
      y={y}
      dy="0.71em"
      textAnchor={index === 0 ? "start" : "end"}
      fontSize={12}
      fill="var(--color-subtle-foreground)"
    >
      {sameDay ? formatTime(payload.value) : date(payload.value)}
    </text>
  );
}

export interface ChartLine {
  key: string;
  title: string;
  points: MovePoint[];
}

export default function MovementChart({
  lines,
  extent,
}: {
  lines: readonly ChartLine[];
  extent: [number, number];
}) {
  const sameDay = dayKey(extent[0]) === dayKey(extent[1]);
  const reading = movementReading(lines);
  const grid = (
    <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3" data-testid="explorer-chart">
      {lines.map((l) => {
        const domain = oddsDomain(l.points.map((p) => p.odds));
        return (
          <figure
            key={l.key}
            className="min-w-0 rounded-md border border-border/70 bg-card px-2.5 pb-1 pt-2"
          >
            <figcaption className="truncate text-small font-semibold">{l.title}</figcaption>
            <div aria-hidden className="mt-1 h-24">
              <ResponsiveContainer width="100%" height="100%">
                {/* hidden from a screen reader, which has the table below: the keyboard does not stop on it either */}
                <LineChart
                  data={l.points}
                  margin={{ top: 8, right: 6, bottom: 0, left: 0 }}
                  accessibilityLayer={false}
                >
                  <CartesianGrid vertical={false} stroke="var(--color-border)" />
                  <XAxis
                    dataKey="t"
                    type="number"
                    scale="time"
                    domain={extent}
                    ticks={extent}
                    interval={0}
                    height={18}
                    tickLine={false}
                    axisLine={{ stroke: "var(--color-border-strong)" }}
                    tick={<EndTick sameDay={sameDay} />}
                  />
                  <YAxis
                    dataKey="odds"
                    type="number"
                    domain={domain}
                    ticks={oddsTicks(domain)}
                    allowDataOverflow
                    width={42}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(v: number) => formatOdds(v)}
                    tick={{ fill: "var(--color-subtle-foreground)", fontSize: 12 }}
                  />
                  <Tooltip
                    content={<PointTip />}
                    cursor={{ stroke: "var(--color-border-strong)", strokeWidth: 1 }}
                    isAnimationActive={false}
                  />
                  <Line
                    type="linear"
                    dataKey="odds"
                    stroke={LINE}
                    strokeWidth={2}
                    isAnimationActive={false}
                    dot={l.points.length <= 8 ? { r: 3, fill: LINE, stroke: SURFACE } : false}
                    activeDot={{ r: 4, fill: LINE, stroke: SURFACE, strokeWidth: 2 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
            {/* What the chart draws, as a table for a screen reader. */}
            <div className="sr-only">
              <table>
                <caption>{l.title}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t("explorer.movement.time")}</th>
                    <th scope="col">{t("explorer.price.best")}</th>
                    <th scope="col">{t("explorer.price.bookmaker")}</th>
                  </tr>
                </thead>
                <tbody>
                  {l.points.map((p) => (
                    <tr key={p.t}>
                      <td>{stamp(p.t)}</td>
                      <td>{formatOdds(p.odds)}</td>
                      <td>{p.bookmaker}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </figure>
        );
      })}
    </div>
  );
  if (!reading) return grid;
  return (
    <EvidenceChart
      evidence="E1"
      review={READER_REVIEW}
      title={r("readchart.movement.title")}
      axes={r("readchart.movement.axis")}
      reading={reading}
    >
      {grid}
    </EvidenceChart>
  );
}

function PointTip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: readonly { payload?: unknown }[];
}) {
  const point = payload?.[0]?.payload as MovePoint | undefined;
  if (!active || !point) return null;
  return (
    <div className="rounded-md border border-border-strong bg-popover px-2.5 py-1.5 shadow-lg">
      <div className="numeric text-sm font-semibold text-foreground">{formatOdds(point.odds)}</div>
      <div className="text-small text-muted-foreground">{point.bookmaker}</div>
      <div className="numeric text-small text-muted-foreground">{stamp(point.t)}</div>
    </div>
  );
}
