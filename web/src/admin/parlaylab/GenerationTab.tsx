/**
 * GENERACIÓN DIARIA: the waves of a day (05, 11, 17 and 23 UTC) with their budget, their funnel and why each one stopped.
 */
import { useState } from "react";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { live } from "@/lib/api/v1/queries";
import { localFixed, localInt } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import { DayInput, Fact, Note, SubTitle, Toolbar } from "@/live/AiBits";
import type { LabWave } from "@/lib/api/v1/types_parlaylab";
import { LabPanel, LabQuery } from "./LabShell";
import { t } from "./labText";
import { stoppedByName } from "./labFormat";

/** The funnel of one wave: matches, the pool, what was used, the combinations and the eligible ones, to the scale of the widest. */
export function Funnel({ w }: { w: LabWave }) {
  const rows: { key: string; label: string; value: number }[] = [
    { key: "fixtures", label: t("parlaylab.generation.fixtures"), value: w.fixtures },
    { key: "pool", label: t("parlaylab.generation.pool"), value: w.pool_size },
    { key: "used", label: t("parlaylab.generation.used"), value: w.pool_used },
    { key: "combos", label: t("parlaylab.generation.combos"), value: w.n_combos },
    { key: "eligible", label: t("parlaylab.generation.eligible"), value: w.n_eligible },
  ];
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul
      className="space-y-1.5"
      aria-label={t("parlaylab.generation.funnel")}
      data-testid="lab-funnel"
    >
      {rows.map((r) => (
        <li
          key={r.key}
          className="grid grid-cols-[7.5rem_1fr_3rem] items-center gap-2 text-caption"
        >
          <span className="truncate text-muted-foreground">{r.label}</span>
          <span className="h-2.5 rounded-sm bg-elevated" aria-hidden>
            <span
              className="block h-full rounded-sm bg-primary/70"
              style={{ width: `${Math.max(2, (r.value / max) * 100)}%` }}
            />
          </span>
          <span className="numeric text-right text-foreground">{localInt(r.value)}</span>
        </li>
      ))}
    </ul>
  );
}

function strata(w: LabWave): { name: string; value: string }[] {
  return Object.entries(w.by_stratum ?? {}).map(([name, v]) => ({
    name,
    value:
      typeof v === "number"
        ? localInt(v)
        : `${localInt(v.combos ?? 0)}${v.eligible !== undefined ? ` · ${localInt(v.eligible)}` : ""}`,
  }));
}

function WaveCard({ w, n }: { w: LabWave; n: number }) {
  const rows = strata(w);
  return (
    <article
      className="min-w-0 space-y-3 rounded-md border border-border bg-card p-3"
      data-testid="lab-wave"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{t("parlaylab.generation.slot", { n })}</h3>
        <StatusBadge tone={w.stopped_by === "error" ? "negative" : "neutral"}>
          {t("parlaylab.generation.stoppedBy")}: {stoppedByName(w.stopped_by)}
        </StatusBadge>
      </div>
      <p className="text-caption text-subtle-foreground">
        {w.day} ·{" "}
        {t("parlaylab.generation.at", { when: `${formatDateTime(w.generated_at, "UTC")} UTC` })}
      </p>
      <Funnel w={w} />
      <div>
        <Fact label={t("parlaylab.generation.attempts")} value={localInt(w.attempts)} />
        <Fact label={t("parlaylab.generation.seconds")} value={localFixed(w.seconds, 1)} />
      </div>
      <Note>
        {t("parlaylab.generation.budget", {
          combos: w.budgets.max_combos,
          pool: w.budgets.max_pool,
          seconds: w.budgets.max_seconds,
        })}
      </Note>
      <div>
        <SubTitle>{t("parlaylab.generation.strata")}</SubTitle>
        {rows.length === 0 ? (
          <Note>{t("parlaylab.generation.noStrata")}</Note>
        ) : (
          rows.map((r) => <Fact key={r.name} label={r.name} value={r.value} />)
        )}
      </div>
    </article>
  );
}

export function GenerationTab() {
  const [day, setDay] = useState("");
  const q = useLiveQuery(live.parlayLabGeneration({ day: day || undefined, limit: 20 }));
  return (
    <LabPanel
      title={t("parlaylab.generation.title")}
      subtitle={t("parlaylab.generation.hint")}
      testId="lab-generation"
    >
      <div className="space-y-4">
        <Toolbar>
          <DayInput label={t("parlaylab.generation.day")} value={day} onChange={setDay} />
        </Toolbar>
        <LabQuery
          query={q}
          skeleton="h-64"
          emptyWhen={(d) => !d || d.available === false || d.waves.length === 0}
        >
          {(d) => (
            <div className="space-y-3">
              <SubTitle>{d.day ? d.day : t("parlaylab.generation.latest")}</SubTitle>
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
                {d.waves.map((w, i) => (
                  <WaveCard key={w.id} w={w} n={i + 1} />
                ))}
              </div>
            </div>
          )}
        </LabQuery>
      </div>
    </LabPanel>
  );
}
