/**
 * «Subidas y bajadas» of a market, loaded only when a reader opens it (React.lazy; plan Cuotas, E17). One selection a row: in words - what it
 * pays now, and from where it came - and its line beside them, on a shared time axis and each with its own price range (a favourite at 1,20
 * and an outsider at 19,50 cannot share one).
 */
import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { t } from "../oddsText";
import { fmtSignedPct, formatOdds } from "@/lib/i18n/format";
import { dayKey, formatDate, formatDay, formatTime } from "@/lib/time";
import { linePath } from "@/components/charts/geometry";
import { AXIS, Plot } from "@/components/charts/Plot";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import { READER_REVIEW } from "@/components/analytics/readerReview";
import { t as r } from "@/components/analytics/stats/readText";
import { moveSummary } from "../data/history";
import { oddsDomain, oddsTicks, type MovePoint } from "../movement";
import { movementReading } from "../movementReading";

const LINE = "var(--color-info)";
const SURFACE = "var(--color-card)";

const stamp = (v: number) => `${formatDate(v)} ${formatTime(v)}`;

/** Under this width the two dates with their weekday run into each other, and go without it (a phone's large letters, UX-484). */
const ROOM_FOR_WEEKDAYS = 150;

/** The first and the last instant, each inside its end of the axis: centred on it, the chart cut the last one in half (UX-436). */
function ends(extent: [number, number], width: number) {
  const sameDay = dayKey(extent[0]) === dayKey(extent[1]);
  const said = sameDay ? formatTime : width < ROOM_FOR_WEEKDAYS ? formatDay : formatDate;
  return [
    { at: 0, label: said(extent[0]), anchor: "start" as const },
    { at: 1, label: said(extent[1]), anchor: "end" as const },
  ];
}

export interface ChartLine {
  key: string;
  title: string;
  points: MovePoint[];
}

const TREND = { up: TrendingUp, down: TrendingDown, flat: Minus } as const;

/** What a selection pays now and from where it came: said with an arrow and in words, never by colour alone. */
function Words({ line }: { line: ChartLine }) {
  const s = moveSummary(line.points);
  if (!s) return null;
  const Icon = TREND[s.trend];
  return (
    <div className="min-w-0" data-trend={s.trend}>
      <p className="break-words text-sm font-semibold leading-snug">{line.title}</p>
      <p className="numeric flex items-center gap-1.5 text-lg font-bold">
        {formatOdds(s.last)}
        <Icon aria-hidden className="h-4 w-4 text-muted-foreground" />
      </p>
      <p className="numeric text-caption text-muted-foreground">
        {s.change === null
          ? t("oddspage.moves.single")
          : s.trend === "flat"
            ? t("oddspage.moves.flat", { odds: formatOdds(s.first) })
            : t(`oddspage.moves.${s.trend}`, {
                odds: formatOdds(s.first),
                change: fmtSignedPct(s.change),
              })}
      </p>
    </div>
  );
}

export default function MovementChart({
  lines,
  extent,
}: {
  lines: readonly ChartLine[];
  extent: [number, number];
}) {
  const at = (instant: number) => (instant - extent[0]) / (extent[1] - extent[0] || 1);
  const reading = movementReading(lines);
  if (!reading) return null;
  return (
    <EvidenceChart
      evidence="E1"
      review={READER_REVIEW}
      title={r("readchart.movement.title")}
      axes={r("readchart.movement.axis")}
      reading={reading}
      readingBeside
    >
      <ul className="divide-y divide-border/60" data-testid="odds-moves">
        {lines.map((l) => {
          const domain = oddsDomain(l.points.map((p) => p.odds));
          return (
            <li
              key={l.key}
              className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] items-center gap-3 py-3 first:pt-0 last:pb-0 max-[319px]:grid-cols-1"
            >
              <Words line={l} />
              <div aria-hidden className="h-24">
                {/* a screen reader has the table below; the keyboard does not stop on it either */}
                <Plot
                  margin={{ top: 8, right: 6, bottom: 22, left: 0 }}
                  y={{ domain, ticks: oddsTicks(domain), format: formatOdds, width: 42 }}
                  xTicks={(width) => ends(extent, width)}
                  spots={l.points.map((p) => at(p.t))}
                  tip={(i) => <PointTip point={l.points[i]!} />}
                >
                  {(scale, spot) => (
                    <>
                      <line
                        x1={scale.left}
                        x2={scale.right}
                        y1={scale.bottom}
                        y2={scale.bottom}
                        stroke={AXIS}
                      />
                      <path
                        d={linePath(l.points.map((p) => [scale.x(at(p.t)), scale.y(p.odds)]))}
                        fill="none"
                        stroke={LINE}
                        strokeWidth={2}
                        strokeLinejoin="round"
                      />
                      {l.points.map((p, i) =>
                        l.points.length <= 8 || i === spot ? (
                          <circle
                            key={p.t}
                            cx={scale.x(at(p.t))}
                            cy={scale.y(p.odds)}
                            r={i === spot ? 4 : 3}
                            fill={LINE}
                            stroke={SURFACE}
                            strokeWidth={i === spot ? 2 : 1}
                          />
                        ) : null,
                      )}
                    </>
                  )}
                </Plot>
              </div>
              {/* What the line draws, as a table for a screen reader. */}
              <div className="sr-only">
                <table>
                  <caption>{l.title}</caption>
                  <thead>
                    <tr>
                      <th scope="col">{t("oddspage.moves.time")}</th>
                      <th scope="col">{t("oddspage.price.best")}</th>
                      <th scope="col">{t("oddspage.price.bookmaker")}</th>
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
            </li>
          );
        })}
      </ul>
    </EvidenceChart>
  );
}

function PointTip({ point }: { point: MovePoint }) {
  return (
    <>
      <div className="numeric text-sm font-semibold text-foreground">{formatOdds(point.odds)}</div>
      <div className="text-small text-muted-foreground">{point.bookmaker}</div>
      <div className="numeric text-small text-muted-foreground">{stamp(point.t)}</div>
    </>
  );
}
