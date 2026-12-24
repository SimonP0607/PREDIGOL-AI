/**
 * APRENDIZAJE DEL LABORATORIO: what the laboratory accumulated day by day (the history of its daily reports), the ladder of evidence
 * and the hypotheses it registered. Early observation is not evidence; nothing here promotes anything.
 */
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { WarningBanner } from "@/components/primitives/Panel";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { live } from "@/lib/api/v1/queries";
import { localInt } from "@/lib/i18n/format";
import { formatDateTime, formatDay } from "@/lib/time";
import { useBoxWidth } from "@/lib/useBoxWidth";
import { Fact, Note, SubTitle } from "@/live/AiBits";
import { LabPanel, LabQuery } from "./LabShell";
import { t } from "./labText";
import { rungName } from "./labFormat";
import type { LabLearning } from "@/lib/api/v1/types_parlaylab";

type Point = NonNullable<LabLearning["history"]>[number];

/** Combinations registered and settled in each daily report, as paired bars: the evolution of the laboratory's sample. */
export function Evolution({ points }: { points: Point[] }) {
  const ordered = [...points].sort((a, b) => a.day.localeCompare(b.day));
  const max = Math.max(1, ...ordered.map((p) => p.totals.combinations));
  const [box, W] = useBoxWidth<HTMLElement>(320);
  const H = 150;
  const slot = (W - 30) / Math.max(1, ordered.length);
  const bar = Math.min(18, slot / 2.4);
  return (
    <figure ref={box} className="max-w-xl space-y-2" data-testid="lab-evolution">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width="100%"
        height={H}
        role="img"
        aria-label={t("parlaylab.learning.chartAlt")}
        className="block"
      >
        <line x1={24} x2={W - 4} y1={H - 24} y2={H - 24} className="stroke-border" />
        {ordered.map((p, i) => {
          const cx = 28 + slot * i + slot / 2;
          const hc = (p.totals.combinations / max) * (H - 50);
          const hs = (p.totals.settled / max) * (H - 50);
          return (
            <g key={p.day}>
              <rect
                x={cx - bar}
                y={H - 24 - hc}
                width={bar}
                height={hc}
                className="fill-primary/60"
              />
              <rect
                x={cx}
                y={H - 24 - hs}
                width={bar}
                height={hs}
                className="fill-muted-foreground/70"
              />
              {ordered.length <= 8 || i % Math.ceil(ordered.length / 6) === 0 ? (
                <text
                  x={cx}
                  y={H - 8}
                  textAnchor="middle"
                  className="fill-muted-foreground text-[12px]"
                >
                  {formatDay(`${p.day}T12:00:00Z`)}
                </text>
              ) : null}
            </g>
          );
        })}
        <text x={24} y={12} className="fill-muted-foreground text-[12px]">
          {localInt(max)}
        </text>
      </svg>
      <figcaption className="flex gap-4 text-caption text-muted-foreground">
        <span className="flex items-center gap-1">
          <span aria-hidden className="inline-block h-2.5 w-2.5 rounded-sm bg-primary/60" />
          {t("parlaylab.learning.combos")}
        </span>
        <span className="flex items-center gap-1">
          <span
            aria-hidden
            className="inline-block h-2.5 w-2.5 rounded-sm bg-muted-foreground/70"
          />
          {t("parlaylab.learning.settled")}
        </span>
      </figcaption>
    </figure>
  );
}

function Experiments() {
  const q = useLiveQuery(live.parlayLabExperiments);
  return (
    <LabQuery
      query={q}
      skeleton="h-24"
      emptyWhen={(d) => !d || d.available === false || !d.items?.length}
    >
      {(d) => (
        <div className="space-y-2" data-testid="lab-experiments">
          <SubTitle>{t("parlaylab.learning.experiments")}</SubTitle>
          {d.caution ? <Note>{d.caution}</Note> : null}
          <div className="grid gap-3 md:grid-cols-2">
            {(d.items ?? []).map((e) => (
              <article
                key={e.key}
                className="min-w-0 space-y-1 rounded-md border border-border bg-card p-3"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <h4 className="text-sm font-semibold">{e.title}</h4>
                  <StatusBadge tone="neutral">{rungName(e.rung)}</StatusBadge>
                </div>
                <p className="text-xs text-muted-foreground">{e.statement}</p>
                <Note>
                  {`${formatDateTime(e.registered_at, "UTC")} UTC`} ·{" "}
                  {t("parlaylab.learning.definition", { sha: e.definition_sha.slice(0, 8) })}
                </Note>
              </article>
            ))}
          </div>
        </div>
      )}
    </LabQuery>
  );
}

export function LearningTab() {
  const q = useLiveQuery(live.parlayLabLearning);
  return (
    <LabPanel
      title={t("parlaylab.learning.title")}
      subtitle={t("parlaylab.learning.hint")}
      testId="lab-learning"
    >
      <LabQuery query={q} skeleton="h-64" emptyWhen={(d) => !d || d.available === false}>
        {(d) => (
          <div className="space-y-5">
            {d.caution ? <WarningBanner tone="info">{d.caution}</WarningBanner> : null}
            {d.ladder ? (
              <div className="space-y-1">
                <SubTitle>{t("parlaylab.learning.ladder")}</SubTitle>
                <div className="flex flex-wrap gap-1.5">
                  {d.ladder.map((r) => (
                    <StatusBadge key={r} tone="neutral" dot={false}>
                      {rungName(r)}: {d.by_rung?.[r] ?? 0}
                    </StatusBadge>
                  ))}
                </div>
              </div>
            ) : null}
            {d.thresholds ? (
              <Note>
                {t("parlaylab.learning.thresholds", {
                  clusters: d.thresholds.clusters_observation,
                  test: d.thresholds.clusters_test ?? "—",
                  days: d.thresholds.days,
                  alpha: d.thresholds.alpha,
                })}
              </Note>
            ) : null}
            <div className="space-y-2">
              <SubTitle>{t("parlaylab.learning.history")}</SubTitle>
              {d.history && d.history.length > 0 ? (
                <>
                  <SubTitle>{t("parlaylab.learning.chartTitle")}</SubTitle>
                  <Evolution points={d.history} />
                  <div>
                    {d.history.map((h) => (
                      <Fact
                        key={h.day}
                        label={h.day}
                        value={`${localInt(h.totals.combinations)} · ${localInt(h.totals.settled)}`}
                      />
                    ))}
                  </div>
                </>
              ) : (
                <Note>{t("parlaylab.learning.none")}</Note>
              )}
            </div>
            <div className="space-y-1">
              <SubTitle>{t("parlaylab.learning.pipeline")}</SubTitle>
              {d.pipeline && d.pipeline.length > 0 ? (
                d.pipeline.map((p, i) => (
                  <Fact
                    key={`${p.stage}-${i}`}
                    label={p.title ?? p.stage ?? DASHSTR}
                    value={p.state ?? DASHSTR}
                  />
                ))
              ) : (
                <Note>{t("parlaylab.learning.noPipeline")}</Note>
              )}
            </div>
            <Experiments />
          </div>
        )}
      </LabQuery>
    </LabPanel>
  );
}

const DASHSTR = "—";
