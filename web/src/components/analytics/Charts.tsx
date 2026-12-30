/**
 * The console's charts, on the frame of the reader's (`components/charts/Plot`): lines over names, bars, and a cloud against its diagonal.
 * Until UX-587 a library of 105 KB drew them, the largest file of the web, for a dozen lines and bars that only the owner sees.
 */
import { Fragment, useId, type ReactNode } from "react";
import {
  decimalsIn,
  linePath,
  namesUnder,
  stretches,
  ticksAround,
  type Point,
} from "@/components/charts/geometry";
import { AXIS, Plot, TipRow, type Margin, type YAxis } from "@/components/charts/Plot";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { timeOf } from "@/lib/format";
import { t } from "@/lib/i18n";
import { fmtInt, localFixed, localPct } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import type { CalibrationBin, LineMovementSeries, SeriesPoint } from "@/types/domain";

const MARGIN: Margin = { top: 8, right: 12, bottom: 24, left: 4 };
const COLORS = [
  "var(--color-primary)",
  "var(--color-info)",
  "var(--color-warning)",
  "var(--color-muted-foreground)",
];

export function ChartContainer({
  title,
  subtitle,
  demo = false,
  height = 220,
  actions,
  children,
  className,
}: {
  title: string;
  subtitle?: string;
  demo?: boolean;
  height?: number;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("surface-panel overflow-hidden", className)}>
      <header className="flex flex-wrap items-start justify-between gap-2 border-b border-border px-4 py-3">
        <div className="min-w-0">
          <h3 className="text-title">{title}</h3>
          {subtitle ? (
            <p className="mt-0.5 text-caption text-muted-foreground">{subtitle}</p>
          ) : null}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {actions}
          {demo ? <StatusBadge tone="warning">{t("admin.shell.demoData")}</StatusBadge> : null}
        </div>
      </header>
      <div className="px-2 py-3" style={{ height }}>
        {children}
      </div>
    </section>
  );
}

/** An axis of round numbers that hold what is drawn, as wide as the longest of them. */
function axisOf(values: readonly number[], format?: ((v: number) => string) | undefined): YAxis {
  const ticks = ticksAround(values);
  const digits = decimalsIn(ticks);
  const say = format ?? ((v: number) => localFixed(v, digits));
  return {
    domain: [ticks[0]!, ticks.at(-1)!],
    ticks,
    format: say,
    width: 14 + 7 * Math.max(...ticks.map((v) => say(v).length)),
  };
}

export interface Line {
  name: string;
  /** One for each name under the chart; null where there is none, and the line stops there. */
  values: readonly (number | null)[];
  color?: string;
  dashed?: boolean;
  strong?: boolean;
  /** A mark on each point: few of them, each worth looking at. */
  dots?: boolean;
  /** Filled down to the zero: a total that grows, or a fall. */
  filled?: boolean;
}

/** One or several lines over names - dates, months - and what each says at one of them. */
export function LinesChart({
  label,
  names,
  lines,
  format,
  axis,
  zero = false,
}: {
  /** Its name for whoever goes over it with the keyboard, or hears the page. */
  label: string;
  names: readonly string[];
  lines: readonly Line[];
  /** How a value is said. */
  format: (v: number) => string;
  /** How the axis says one, when it is not a plain number. */
  axis?: (v: number) => string;
  /** The axis holds the zero, and marks it. */
  zero?: boolean;
}) {
  const id = useId().replace(/:/g, "");
  const color = (line: Line, i: number) => line.color ?? COLORS[i % COLORS.length]!;
  const at = (i: number) => (names.length > 1 ? i / (names.length - 1) : 0.5);
  const known = lines.flatMap((l) => l.values.filter((v): v is number => v !== null));
  if (known.length === 0) return null;
  return (
    <Plot
      label={label}
      margin={MARGIN}
      y={axisOf(zero ? [0, ...known] : known, axis)}
      xTicks={(width) => namesUnder(names, at, width)}
      spots={names.map((_, i) => at(i))}
      tip={(i) => (
        <>
          <p className="text-muted-foreground">{names[i]}</p>
          {lines.map((line, k) => {
            const v = line.values[i];
            return v === null || v === undefined ? null : (
              <TipRow key={line.name} color={color(line, k)} name={line.name} value={format(v)} />
            );
          })}
        </>
      )}
    >
      {(scale, spot) => (
        <>
          {zero ? (
            <line
              x1={scale.left}
              x2={scale.right}
              y1={scale.y(0)}
              y2={scale.y(0)}
              stroke={AXIS}
              strokeDasharray="4 4"
            />
          ) : null}
          {lines.map((line, k) => {
            const points = names.map((_, i): Point | null => {
              const v = line.values[i];
              return v === null || v === undefined ? null : [scale.x(at(i)), scale.y(v)];
            });
            const here = spot === null ? null : points[spot];
            return (
              <Fragment key={line.name}>
                {line.filled ? (
                  <linearGradient id={`${id}-${k}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={color(line, k)} stopOpacity={0.26} />
                    <stop offset="100%" stopColor={color(line, k)} stopOpacity={0.02} />
                  </linearGradient>
                ) : null}
                {stretches(points).map((s) => {
                  const d = linePath(s, true);
                  return (
                    <Fragment key={s[0]![0]}>
                      {line.filled ? (
                        <path
                          d={`${d}L${s.at(-1)![0]},${scale.y(0)}L${s[0]![0]},${scale.y(0)}Z`}
                          fill={`url(#${id}-${k})`}
                        />
                      ) : null}
                      <path
                        d={d}
                        fill="none"
                        stroke={color(line, k)}
                        strokeWidth={line.strong ? 2 : 1.6}
                        strokeLinejoin="round"
                        strokeLinecap="round"
                        {...(line.dashed ? { strokeDasharray: "4 3" } : {})}
                      />
                    </Fragment>
                  );
                })}
                {line.dots
                  ? points.map((p, i) =>
                      p ? (
                        <circle key={names[i]} cx={p[0]} cy={p[1]} r={2.5} fill={color(line, k)} />
                      ) : null,
                    )
                  : null}
                {here ? <circle cx={here[0]} cy={here[1]} r={3.5} fill={color(line, k)} /> : null}
              </Fragment>
            );
          })}
        </>
      )}
    </Plot>
  );
}

/** A bar for each name, from the zero, and what it says. */
export function BarsChart({
  label,
  name,
  names,
  values,
  color = COLORS[0]!,
  format,
}: {
  label: string;
  /** What each bar is. */
  name: string;
  names: readonly string[];
  values: readonly number[];
  color?: string;
  format: (v: number) => string;
}) {
  if (values.length === 0) return null;
  const at = (i: number) => (i + 0.5) / values.length;
  return (
    <Plot
      label={label}
      margin={MARGIN}
      y={axisOf([0, ...values])}
      xTicks={(width) => namesUnder(names, at, width)}
      spots={values.map((_, i) => at(i))}
      cursor="band"
      tip={(i) => (
        <>
          <p className="text-muted-foreground">{names[i]}</p>
          <TipRow color={color} name={name} value={format(values[i]!)} />
        </>
      )}
    >
      {(scale) => {
        const wide = Math.min(48, ((scale.right - scale.left) / values.length) * 0.7);
        return (
          <>
            {values.map((v, i) => (
              <rect
                key={names[i]}
                x={scale.x(at(i)) - wide / 2}
                y={Math.min(scale.y(v), scale.y(0))}
                width={wide}
                height={Math.abs(scale.y(v) - scale.y(0))}
                rx={2}
                fill={color}
              />
            ))}
            <line x1={scale.left} x2={scale.right} y1={scale.y(0)} y2={scale.y(0)} stroke={AXIS} />
          </>
        );
      }}
    </Plot>
  );
}

const QUARTERS = [0, 0.25, 0.5, 0.75, 1];

/**
 * What was said against what happened: a point for each group of forecasts and the diagonal, where both are the same. Over it, it happened
 * more than was said; under it, less.
 */
export function CalibrationChart({
  bins,
  label,
  sample,
  axis,
}: {
  bins: readonly CalibrationBin[];
  label: string;
  /** What the size of each group is called. */
  sample: string;
  /** What the numbers under it are, written there. */
  axis?: string;
}) {
  const points = [...bins].sort((a, b) => a.predicted - b.predicted);
  return (
    <Plot
      label={label}
      margin={axis ? { ...MARGIN, bottom: 44 } : MARGIN}
      y={{ domain: [0, 1], ticks: QUARTERS, format: (v) => localPct(v, 0), width: 48 }}
      xTicks={() => QUARTERS.map((q) => ({ at: q, label: localPct(q, 0) }))}
      verticals
      spots={points.map((p) => p.predicted)}
      heights={points.map((p) => p.observed)}
      cursor="none"
      tip={(i) => (
        <>
          <TipRow name={t("admin.ui.predicted")} value={localPct(points[i]!.predicted, 1)} />
          <TipRow
            color={COLORS[0]!}
            name={t("admin.ui.observed")}
            value={localPct(points[i]!.observed, 1)}
          />
          <TipRow name={sample} value={fmtInt(points[i]!.sample)} />
        </>
      )}
    >
      {(scale, spot) => (
        <>
          <line
            x1={scale.x(0)}
            y1={scale.y(0)}
            x2={scale.x(1)}
            y2={scale.y(1)}
            stroke={AXIS}
            strokeDasharray="4 4"
          />
          {points.map((p, i) => (
            <circle
              key={p.predicted}
              cx={scale.x(p.predicted)}
              cy={scale.y(p.observed)}
              r={i === spot ? 6 : 4}
              fill={COLORS[0]}
            />
          ))}
          {axis ? (
            <text
              x={(scale.left + scale.right) / 2}
              y={scale.bottom + 38}
              textAnchor="middle"
              fontSize={12}
              fill="var(--color-subtle-foreground)"
            >
              {axis}
            </text>
          ) : null}
        </>
      )}
    </Plot>
  );
}

export function LineMovementChart({
  series,
  label,
}: {
  series: readonly LineMovementSeries[];
  label: string;
}) {
  return (
    <LinesChart
      label={label}
      names={(series[0]?.points ?? []).map((p) => timeOf(p.at))}
      lines={series.map((s) => ({
        name: s.bookmaker,
        values: (series[0]?.points ?? []).map((_, i) => s.points[i]?.odds ?? null),
        strong: s.bookmaker === "Consensus",
        dashed: s.bookmaker === "Consensus",
      }))}
      format={(v) => localFixed(v, 2)}
    />
  );
}

/** A total over time, filled down to the zero: green while it grows, red for a fall. */
export function TotalChart({
  points,
  label,
  name,
  falls = false,
}: {
  points: readonly SeriesPoint[];
  label: string;
  name: string;
  falls?: boolean;
}) {
  return (
    <LinesChart
      label={label}
      zero
      names={points.map((p) => p.at)}
      lines={[
        {
          name,
          values: points.map((p) => p.value),
          color: falls ? "var(--color-negative)" : "var(--color-primary)",
          filled: true,
        },
      ]}
      format={(v) => localFixed(v, 2)}
    />
  );
}
