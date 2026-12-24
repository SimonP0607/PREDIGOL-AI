/**
 * The reliability diagram: the mean joint probability the laboratory gave (x) against how often the combinations hit (y), by bin, with
 * the 95 % interval of each and the band of the plan's criterion (an optimism of two points at most). Neutral colours: this is a
 * hypothetical measure, not a result that wins or loses anything. Bins without settled combinations are not drawn.
 */
import { t } from "./labText";
import { fmtPct } from "@/lib/i18n/format";
import { useBoxWidth } from "@/lib/useBoxWidth";
import type { LabBin } from "@/lib/api/v1/types_parlaylab";

const H = 300;
const PAD = { l: 60, r: 20, t: 12, b: 42 };

/** The axis' top: a round figure above every value drawn (never beyond 1). */
export function axisMax(bins: LabBin[]): number {
  let top = 0;
  for (const b of bins) {
    if (b.n === 0) continue;
    top = Math.max(top, b.p_joint_mean ?? 0, b.hit_rate_ci95?.[1] ?? b.hit_rate ?? 0);
  }
  if (top <= 0) return 0.1;
  const steps = [0.1, 0.2, 0.25, 0.5, 1];
  return steps.find((s) => s >= top) ?? 1;
}

export function Reliability({ bins, maxOptimismPp }: { bins: LabBin[]; maxOptimismPp: number }) {
  const [box, W] = useBoxWidth<HTMLElement>(320);
  const max = axisMax(bins);
  const x = (v: number) => PAD.l + (v / max) * (W - PAD.l - PAD.r);
  const y = (v: number) => H - PAD.b - (v / max) * (H - PAD.t - PAD.b);
  const drawn = bins.filter((b) => b.n > 0 && b.p_joint_mean !== null && b.hit_rate !== null);
  const band = maxOptimismPp / 100;
  const ticks = [0, max / 2, max];
  return (
    <figure ref={box} className="mx-auto max-w-sm space-y-2" data-testid="lab-reliability">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width="100%"
        height={H}
        role="img"
        aria-label={t("parlaylab.calibration.chartAlt")}
        className="block"
      >
        <polygon
          points={`${x(0)},${y(0)} ${x(max)},${y(max)} ${x(max)},${y(Math.max(0, max - band))} ${x(band)},${y(0)}`}
          className="fill-primary/10"
        />
        <line
          x1={x(0)}
          y1={y(0)}
          x2={x(max)}
          y2={y(max)}
          className="stroke-muted-foreground"
          strokeDasharray="4 3"
        />
        {ticks.map((v) => (
          <g key={v}>
            <line
              x1={PAD.l}
              x2={W - PAD.r}
              y1={y(v)}
              y2={y(v)}
              className="stroke-border"
              strokeWidth={0.5}
            />
            <text
              x={PAD.l - 6}
              y={y(v) + 4}
              textAnchor="end"
              className="fill-muted-foreground text-[12px]"
            >
              {fmtPct(v, 0)}
            </text>
            <text
              x={x(v)}
              y={H - PAD.b + 16}
              textAnchor="middle"
              className="fill-muted-foreground text-[12px]"
            >
              {fmtPct(v, 0)}
            </text>
          </g>
        ))}
        {drawn.map((b) => {
          const px = x(b.p_joint_mean as number);
          const lo = b.hit_rate_ci95?.[0];
          const hi = b.hit_rate_ci95?.[1];
          return (
            <g key={b.from} data-testid="lab-reliability-point">
              {lo !== undefined && hi !== undefined ? (
                <line
                  x1={px}
                  x2={px}
                  y1={y(lo)}
                  y2={y(hi)}
                  className="stroke-foreground/60"
                  strokeWidth={1.5}
                />
              ) : null}
              <circle cx={px} cy={y(b.hit_rate as number)} r={4} className="fill-foreground" />
            </g>
          );
        })}
        <text
          x={(W + PAD.l - PAD.r) / 2}
          y={H - 6}
          textAnchor="middle"
          className="fill-muted-foreground text-[12px]"
        >
          {t("parlaylab.calibration.axisX")}
        </text>
        <text
          transform={`translate(12 ${(H - PAD.b + PAD.t) / 2}) rotate(-90)`}
          textAnchor="middle"
          className="fill-muted-foreground text-[12px]"
        >
          {t("parlaylab.calibration.axisY")}
        </text>
      </svg>
      <figcaption className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-caption text-muted-foreground">
        <span>- - {t("parlaylab.calibration.diag")}</span>
        <span>▒ {t("parlaylab.calibration.band", { pp: maxOptimismPp })}</span>
      </figcaption>
    </figure>
  );
}
