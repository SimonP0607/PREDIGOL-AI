/**
 * Six fixed axes in percentile (plan EA, catalogue n.º 7; V2·3): a radar or bars, the SAME numbers either way - the reader picks the
 * shape. The axes never move (Ataque, Pegada, Volumen, Presencia, Defensa, Disciplina) and are oriented so that more is better; the
 * league's median (p50) is the grey ring. An axis nobody has is not an empty line (UX-557). Drawn by hand (UX-573): the numbers
 * are written under it, for everyone, so the drawing itself is hidden from a screen reader.
 */
import { useState } from "react";
import { corner, type Point } from "@/components/charts/geometry";
import { useSize } from "@/components/charts/Plot";
import { t } from "@/lib/i18n";
import { localInt } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { isMissing } from "@/lib/api/v1/types_intelligence";
import type { RadarAxis } from "@/lib/api/v1/types_stats";
import { toldAxes } from "./format";
import { placeInWords } from "./howToRead";
import { ChipChoice } from "./ChartCard";

export interface RadarSide {
  name: string;
  axes: RadarAxis[];
  color: string;
}

interface ShapeProps {
  sides: readonly RadarSide[];
  /** The axes by their name, in their order. */
  names: readonly string[];
  /** Where a side is on an axis, from 0 to 100; null when nobody knows. */
  reach: (axis: number, side: number) => number | null;
}

const MARKS = [0, 25, 50, 75, 100];

/** A bar for each side on every axis, from 0 to 100, over the league's middle. */
function AxisBars({ sides, names, reach }: ShapeProps) {
  return (
    <div className="flex h-full flex-col pl-20 pr-3 text-xs">
      <div
        className="relative grid flex-1 border-b border-l border-border-strong"
        style={{ gridTemplateRows: `repeat(${names.length}, minmax(0, 1fr))` }}
      >
        <span className="absolute inset-y-0 left-1/2 border-l border-dashed border-subtle-foreground" />
        {names.map((name, axis) => (
          <div key={name} className="relative flex flex-col justify-center gap-0.5">
            <span className="absolute right-full top-1/2 -translate-y-1/2 pr-2 text-muted-foreground">
              {name}
            </span>
            {sides.map((s, side) => (
              <span
                key={s.name}
                className="h-2.5 rounded-r-[6px]"
                style={{ width: `${reach(axis, side) ?? 0}%`, background: s.color }}
              />
            ))}
          </div>
        ))}
      </div>
      <div className="relative h-6 text-subtle-foreground">
        {MARKS.map((v) => (
          <span key={v} className="absolute top-1.5 -translate-x-1/2" style={{ left: `${v}%` }}>
            {v}
          </span>
        ))}
      </div>
    </div>
  );
}

const polygon = (points: readonly Point[]): string =>
  points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");

/** The same numbers as a shape: the first axis up, the rest with the clock, and the league's middle as a dashed ring. */
function RadarShape({ sides, names, reach }: ShapeProps) {
  const [box, { width, height }] = useSize<HTMLDivElement>();
  const radius = 0.36 * Math.min(width, height);
  const at = (axis: number, share: number): Point =>
    corner(axis, names.length, [width / 2, height / 2], radius, share);
  const ring = (share: number) => polygon(names.map((_, i) => at(i, share)));
  return (
    <div ref={box} className="h-full w-full">
      {radius > 0 ? (
        <svg width={width} height={height} className="overflow-visible">
          {MARKS.slice(1).map((v) => (
            <polygon key={v} points={ring(v / 100)} fill="none" stroke="var(--color-border)" />
          ))}
          {names.map((name, i) => {
            const [x, y] = at(i, 1);
            const [lx, ly] = at(i, 1 + 10 / radius);
            const side = lx - width / 2;
            return (
              <g key={name}>
                <line x1={width / 2} y1={height / 2} x2={x} y2={y} stroke="var(--color-border)" />
                <text
                  x={lx}
                  y={ly}
                  dy={Math.abs(side) > 1 ? "0.32em" : ly < height / 2 ? "0" : "0.71em"}
                  textAnchor={Math.abs(side) < 1 ? "middle" : side > 0 ? "start" : "end"}
                  fontSize={12}
                  fill="var(--color-muted-foreground)"
                >
                  {name}
                </text>
              </g>
            );
          })}
          <polygon
            points={ring(0.5)}
            fill="none"
            stroke="var(--color-subtle-foreground)"
            strokeDasharray="4 4"
          />
          {sides.map((s, side) => (
            <polygon
              key={s.name}
              points={polygon(names.map((_, i) => at(i, (reach(i, side) ?? 0) / 100)))}
              fill={s.color}
              fillOpacity={side === 0 ? 0.22 : 0.12}
              stroke={s.color}
              strokeWidth={2}
              strokeLinejoin="round"
            />
          ))}
        </svg>
      ) : null}
    </div>
  );
}

export function RadarBars({ sides, testId }: { sides: RadarSide[]; testId?: string }) {
  const [picked, setPicked] = useState<"radar" | "bars">("bars");
  const axes = toldAxes(sides);
  // two axes make a line, not a shape
  const shaped = axes.length > 2;
  const view = shaped ? picked : "bars";
  const rows = axes.map((key) => ({
    axis: t(`stats.axis.${key}`),
    values: sides.map((s) => {
      const a = s.axes.find((x) => x.key === key);
      return a && !isMissing(a.percentile) ? a.percentile : null;
    }),
  }));
  const reach = (axis: number, side: number) => rows[axis]!.values[side] ?? null;
  return (
    <div className="space-y-2" data-testid={testId}>
      {shaped ? (
        <ChipChoice
          value={view}
          onChange={setPicked}
          label={t("stats.radarTitle")}
          options={[
            { value: "radar", label: t("stats.radarView") },
            { value: "bars", label: t("stats.barsView") },
          ]}
        />
      ) : null}
      <div className="h-64 w-full" aria-hidden>
        {view === "radar" ? (
          <RadarShape sides={sides} names={rows.map((r) => r.axis)} reach={reach} />
        ) : (
          <AxisBars sides={sides} names={rows.map((r) => r.axis)} reach={reach} />
        )}
      </div>
      {/* with two sides, the numbers of the bars, a line each (UX-505); the place in words is for one team's own page and a screen reader */}
      <ul
        className={cn("grid text-small", sides.length > 1 ? "divide-y divide-border" : "gap-y-1")}
      >
        {rows.map((r) => (
          <li key={r.axis} className={cn("flex justify-between gap-2", sides.length > 1 && "py-1")}>
            <span className="text-muted-foreground">{r.axis}</span>
            <span className={cn("numeric", sides.length > 1 && "flex gap-4 font-semibold")}>
              {sides.map((s, i) => {
                const v = r.values[i];
                const words = typeof v === "number" ? placeInWords(v) : "—";
                return sides.length > 1 ? (
                  <span key={s.name} className="min-w-6 text-right" style={{ color: s.color }}>
                    <span aria-hidden>{typeof v === "number" ? localInt(Math.round(v)) : "—"}</span>
                    <span className="sr-only">{`${s.name}: ${words}`}</span>
                  </span>
                ) : (
                  <span key={s.name}>{words}</span>
                );
              })}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
