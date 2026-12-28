/**
 * Six fixed axes in percentile (plan EA, catalogue n.º 7; V2·3): a radar or bars, the SAME numbers either way - the reader picks the
 * shape. The axes never move (Ataque, Pegada, Volumen, Presencia, Defensa, Disciplina) and are oriented so that more is better; the
 * league's median (p50) is the grey ring. An axis nobody has is not an empty line (UX-557). Recharts 3 with its accessibility layer.
 */
import { useState } from "react";
import {
  Bar,
  BarChart,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ReferenceLine,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from "recharts";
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

export function RadarBars({ sides, testId }: { sides: RadarSide[]; testId?: string }) {
  const [picked, setPicked] = useState<"radar" | "bars">("bars");
  const axes = toldAxes(sides);
  // two axes make a line, not a shape
  const shaped = axes.length > 2;
  const view = shaped ? picked : "bars";
  const rows = axes.map((key) => {
    const row: Record<string, string | number | null> = {
      axis: t(`stats.axis.${key}`),
      league: 50,
    };
    sides.forEach((s, i) => {
      const a = s.axes.find((x) => x.key === key);
      row[`s${i}`] = a && !isMissing(a.percentile) ? a.percentile : null;
    });
    return row;
  });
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
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {view === "radar" ? (
            <RadarChart data={rows} outerRadius="72%" accessibilityLayer>
              <PolarGrid stroke="var(--color-border)" />
              <PolarAngleAxis
                dataKey="axis"
                tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
              />
              <PolarRadiusAxis domain={[0, 100]} tick={false} axisLine={false} />
              <Radar
                dataKey="league"
                stroke="var(--color-subtle-foreground)"
                strokeDasharray="4 4"
                fill="none"
                isAnimationActive={false}
              />
              {sides.map((s, i) => (
                <Radar
                  key={s.name}
                  name={s.name}
                  dataKey={`s${i}`}
                  stroke={s.color}
                  fill={s.color}
                  fillOpacity={i === 0 ? 0.22 : 0.12}
                  isAnimationActive={false}
                  strokeWidth={2}
                />
              ))}
            </RadarChart>
          ) : (
            <BarChart
              data={rows}
              layout="vertical"
              margin={{ left: 8, right: 12 }}
              accessibilityLayer
            >
              <XAxis
                type="number"
                domain={[0, 100]}
                tick={{ fill: "var(--color-subtle-foreground)", fontSize: 12 }}
              />
              <YAxis
                type="category"
                dataKey="axis"
                width={78}
                tick={{ fill: "var(--color-muted-foreground)", fontSize: 12 }}
              />
              <ReferenceLine x={50} stroke="var(--color-subtle-foreground)" strokeDasharray="4 4" />
              {sides.map((s, i) => (
                <Bar
                  key={s.name}
                  name={s.name}
                  dataKey={`s${i}`}
                  fill={s.color}
                  radius={[0, 6, 6, 0]}
                  barSize={10}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
      {/* with two sides, the numbers of the bars, a line each (UX-505); the place in words is for one team's own page and a screen reader */}
      <ul
        className={cn("grid text-small", sides.length > 1 ? "divide-y divide-border" : "gap-y-1")}
      >
        {rows.map((r) => (
          <li
            key={String(r["axis"])}
            className={cn("flex justify-between gap-2", sides.length > 1 && "py-1")}
          >
            <span className="text-muted-foreground">{r["axis"]}</span>
            <span className={cn("numeric", sides.length > 1 && "flex gap-4 font-semibold")}>
              {sides.map((s, i) => {
                const v = r[`s${i}`];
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
