/**
 * The small figures of plan EA: the xG line with its moving mean (catalogue n.º 11), the game-state bar (n.º 4), the last-five
 * strip of a player (V2·2) and his minutes of the last ten, the volume x accuracy scatter of a position (n.º 8) and the halves.
 */
import { linePath, namesUnder, niceTicks, type Point } from "@/components/charts/geometry";
import { Plot, TipRow } from "@/components/charts/Plot";
import { t } from "@/lib/i18n";
import { localDecimalText, localFixed } from "@/lib/i18n/format";
import { isMissing } from "@/lib/api/v1/types_intelligence";
import type {
  GameStates,
  HalfSplit,
  MatchPoint,
  ScatterPoint,
  StripItem,
} from "@/lib/api/v1/types_stats";
import { cn } from "@/lib/utils";
import { roundTicks } from "./axes";
import { figName, num } from "./format";

/** A number of an axis, as it comes («2.85»), with the reader's decimal mark: «2,85». */
const axisNumber = (v: number): string => localDecimalText(String(v));

export function XgLine({ series, testId }: { series: MatchPoint[]; testId?: string }) {
  const data = series.map((p, i) => ({
    i: i + 1,
    opponent: p.opponent.name,
    f: isMissing(p.xg_for_avg5) ? null : p.xg_for_avg5,
    a: isMissing(p.xg_against_avg5) ? null : p.xg_against_avg5,
  }));
  const ticks = roundTicks(data.flatMap((d) => [d.f, d.a]));
  const at = (i: number) => (data.length > 1 ? i / (data.length - 1) : 0.5);
  const lines = [
    { key: "a", name: t("stats.xgAgainst"), color: "var(--color-negative)", width: 2 },
    { key: "f", name: t("stats.xgFor"), color: "var(--color-primary)", width: 2.5 },
  ] as const;
  const said = (v: number | null) => (v === null ? "—" : localFixed(v, 2));
  return (
    <div data-testid={testId}>
      <div className="h-44 w-full">
        <Plot
          label={t("stats.xgTitle")}
          margin={{ top: 6, right: 8, bottom: 24, left: 0 }}
          y={{ domain: [0, ticks.at(-1) ?? 1], ticks, format: axisNumber, width: 30 }}
          xTicks={(width) =>
            namesUnder(
              data.map((d) => String(d.i)),
              at,
              width,
              10,
            )
          }
          spots={data.map((_, i) => at(i))}
          tip={(i) => (
            <>
              <p className="text-muted-foreground">{data[i]!.opponent}</p>
              {[...lines].reverse().map((l) => (
                <TipRow key={l.key} color={l.color} name={l.name} value={said(data[i]![l.key])} />
              ))}
            </>
          )}
        >
          {(scale, spot) =>
            lines.map((l) => {
              const points = data.flatMap((d, i): Point[] =>
                d[l.key] === null ? [] : [[scale.x(at(i)), scale.y(d[l.key]!)]],
              );
              const here = spot === null ? null : data[spot]![l.key];
              return (
                <g key={l.key}>
                  <path
                    d={linePath(points, true)}
                    fill="none"
                    stroke={l.color}
                    strokeWidth={l.width}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                  {here !== null ? (
                    <circle
                      cx={scale.x(at(spot!))}
                      cy={scale.y(here)}
                      r={4}
                      fill={l.color}
                      stroke="var(--color-card)"
                      strokeWidth={2}
                    />
                  ) : null}
                </g>
              );
            })
          }
        </Plot>
      </div>
      <div className="sr-only">
        <table>
          <caption>{t("stats.xgTitle")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("stats.xgMatch")}</th>
              <th scope="col">{t("stats.xgFor")}</th>
              <th scope="col">{t("stats.xgAgainst")}</th>
            </tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.i}>
                <th scope="row">{d.opponent}</th>
                <td>{d.f === null ? "—" : localFixed(d.f, 2)}</td>
                <td>{d.a === null ? "—" : localFixed(d.a, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function StateBar({ states }: { states: GameStates }) {
  const total = Math.max(
    1,
    states.minutes_leading + states.minutes_level + states.minutes_trailing,
  );
  const share = (v: number) => (100 * v) / total;
  const p = (v: number) => `${Math.round(share(v))}\u00a0%`;
  return (
    <div className="space-y-2">
      <div className="flex h-4 overflow-hidden rounded-full" aria-hidden>
        <span className="bg-positive" style={{ width: `${share(states.minutes_leading)}%` }} />
        <span className="bg-border-strong" style={{ width: `${share(states.minutes_level)}%` }} />
        <span className="bg-negative" style={{ width: `${share(states.minutes_trailing)}%` }} />
      </div>
      <p className="flex flex-wrap gap-3 text-small text-muted-foreground">
        <span>
          <span aria-hidden className="text-positive">
            ●
          </span>{" "}
          {t("stats.leading", { pct: p(states.minutes_leading) })}
        </span>
        <span>
          <span aria-hidden className="text-subtle-foreground">
            ●
          </span>{" "}
          {t("stats.level", { pct: p(states.minutes_level) })}
        </span>
        <span>
          <span aria-hidden className="text-negative">
            ●
          </span>{" "}
          {t("stats.trailing", { pct: p(states.minutes_trailing) })}
        </span>
      </p>
      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-xl bg-elevated p-3">
          <div className="numeric-lg text-positive">{states.points_rescued}</div>
          <div className="text-small text-muted-foreground">{t("stats.rescued")}</div>
        </div>
        <div className="rounded-xl bg-elevated p-3">
          <div className="numeric-lg text-negative">{states.points_ceded}</div>
          <div className="text-small text-muted-foreground">{t("stats.ceded")}</div>
        </div>
      </div>
    </div>
  );
}

export function Halves({ halves }: { halves: HalfSplit }) {
  const rows = [
    {
      label: t("stats.halvesFor"),
      a: halves.goals_for_1h,
      b: halves.goals_for_2h,
      tone: "bg-primary",
    },
    {
      label: t("stats.halvesAgainst"),
      a: halves.goals_against_1h,
      b: halves.goals_against_2h,
      tone: "bg-negative",
    },
  ];
  const max = Math.max(0.5, ...rows.flatMap((r) => [r.a, r.b]));
  return (
    <div className="space-y-2">
      {rows.map((r) => (
        <div key={r.label} className="grid grid-cols-[5rem_1fr] items-center gap-2 text-small">
          <span className="text-muted-foreground">{r.label}</span>
          <div className="space-y-1">
            {[
              [t("stats.half1"), r.a],
              [t("stats.half2"), r.b],
            ].map(([h, v]) => (
              <div key={String(h)} className="flex items-center gap-2">
                <span className="w-6 text-subtle-foreground">{h}</span>
                <span className="h-2.5 flex-1 rounded-full bg-elevated">
                  <span
                    className={cn("block h-full rounded-full", r.tone)}
                    style={{ width: `${(100 * Number(v)) / max}%` }}
                  />
                </span>
                <span className="numeric w-10 text-right">{num(Number(v), 2)}</span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

/** The last five appearances of one metric, with their mean - the strip the bookmakers show beside a prop. */
export function LastFive({ strip, metric }: { strip: StripItem[]; metric: string }) {
  const values = strip.map((s) => s.values.find((v) => v.key === metric)?.value);
  const known = values.filter((v): v is number => typeof v === "number");
  const mean = known.length ? known.reduce((a, b) => a + b, 0) / known.length : null;
  const max = Math.max(1, ...known);
  return (
    <div className="space-y-2">
      <div
        role="img"
        className="flex items-end gap-2"
        aria-label={`${figName(metric)}. ${strip.map((s, i) => `${s.opponent.name}: ${values[i] ?? "—"}`).join(", ")}`}
      >
        {strip.map((s, i) => {
          const v = values[i];
          return (
            // a fifth of the row at most: a single match was a bar as wide as the card (UX-562)
            <div key={s.fixture_id} className="flex max-w-[20%] flex-1 flex-col items-center gap-1">
              <span className="numeric text-sm font-semibold">
                {typeof v === "number" ? v : "—"}
              </span>
              <span className="flex h-12 w-full items-end rounded-md bg-elevated">
                <span
                  className="block w-full rounded-md bg-primary-dim"
                  style={{ height: `${typeof v === "number" ? (100 * v) / max : 0}%` }}
                />
              </span>
              <span className="w-full truncate text-center text-small text-subtle-foreground">
                {s.opponent.name}
              </span>
            </div>
          );
        })}
      </div>
      <p className="text-small text-muted-foreground">
        {t("stats.last5Mean")}:{" "}
        <span className="numeric">{mean === null ? "—" : localFixed(mean, 1)}</span>
      </p>
    </div>
  );
}

export function MinutesBars({
  items,
}: {
  items: { fixture_id: number; minutes: number; starter: boolean }[];
}) {
  return (
    <div>
      <div className="flex h-16 items-end gap-1" aria-hidden>
        {items.map((m) => (
          <span
            key={m.fixture_id}
            className={cn(
              "max-w-[10%] flex-1 rounded-t-md",
              m.starter ? "bg-primary" : "bg-primary-dim/60",
            )}
            style={{ height: `${Math.max(6, (100 * Math.min(m.minutes, 95)) / 95)}%` }}
            title={`${m.minutes}'`}
          />
        ))}
      </div>
      <div className="sr-only">
        <table>
          <caption>{t("stats.minutesTitle")}</caption>
          <tbody>
            {items.map((m, i) => (
              <tr key={m.fixture_id}>
                <th scope="row">{i + 1}</th>
                <td>{m.minutes}&apos;</td>
                <td>{m.starter ? t("stats.starter") : t("stats.substitute")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function VolumeAccuracy({
  background,
  players,
  testId,
}: {
  background: ScatterPoint[];
  players: { name: string; point: ScatterPoint | null; color: string }[];
  testId?: string;
}) {
  const cloud = [
    ...background.map((point) => ({ point, name: null, color: "var(--color-border-strong)" })),
    ...players.flatMap((p) => (p.point ? [{ ...p, point: p.point }] : [])),
  ].sort((a, b) => a.point.shots_per90 - b.point.shots_per90);
  const across = niceTicks(cloud.map((c) => c.point.shots_per90));
  const most = across.at(-1) ?? 1;
  const at = (v: number) => v / most;
  return (
    <div data-testid={testId}>
      <div className="h-56 w-full">
        <Plot
          label={t("stats.scatterTitle")}
          margin={{ top: 8, right: 10, bottom: 24, left: 0 }}
          y={{ domain: [0, 100], ticks: [0, 25, 50, 75, 100], format: axisNumber, width: 34 }}
          xTicks={() => across.map((v) => ({ at: at(v), label: axisNumber(v) }))}
          verticals
          cursor="none"
          spots={cloud.map((c) => at(c.point.shots_per90))}
          heights={cloud.map((c) => c.point.on_target_pct)}
          tip={(i) => {
            const { point, name } = cloud[i]!;
            return (
              <>
                {name ? <p className="font-semibold">{name}</p> : null}
                <TipRow name={t("stats.scatterX")} value={axisNumber(point.shots_per90)} />
                <TipRow name={t("stats.scatterY")} value={axisNumber(point.on_target_pct)} />
              </>
            );
          }}
        >
          {(scale, spot) =>
            // the players compared go over the rest, and with a ring: they are what the chart is for
            cloud
              .map((c, i) => ({ ...c, i }))
              .sort((a, b) => Number(a.name !== null) - Number(b.name !== null))
              .map(({ point, name, color, i }) => (
                <circle
                  key={i}
                  cx={scale.x(at(point.shots_per90))}
                  cy={scale.y(point.on_target_pct)}
                  r={(name ? 5 : 3) + (spot === i ? 1.5 : 0)}
                  fill={color}
                  stroke={name || spot === i ? "var(--color-card)" : "none"}
                  strokeWidth={2}
                />
              ))
          }
        </Plot>
      </div>
      <div className="sr-only">
        <table>
          <caption>{t("stats.scatterTitle")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("stats.scatterPlayer")}</th>
              <th scope="col">{t("stats.scatterX")}</th>
              <th scope="col">{t("stats.scatterY")}</th>
            </tr>
          </thead>
          <tbody>
            {players.map((p) => (
              <tr key={p.name}>
                <th scope="row">{p.name}</th>
                <td>{p.point ? localFixed(p.point.shots_per90, 1) : "—"}</td>
                <td>{p.point ? localFixed(p.point.on_target_pct, 0) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
