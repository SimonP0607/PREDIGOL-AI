/**
 * RESUMEN: whether the laboratory is on, what it has registered, the effective sample and the overall result by group. The groups come
 * in the server's order (never sorted by performance), the eligible and exploratory are never mixed, and every figure of return says
 * that it is hypothetical per nominal unit.
 */
import { useState } from "react";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { live } from "@/lib/api/v1/queries";
import { DASH, localFixed, localInt } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import { Choice, Fact, Note, Stat, StatGrid, SubTitle, Toolbar } from "@/live/AiBits";
import type { LabGroup, LabSummary } from "@/lib/api/v1/types_parlaylab";
import { LabPanel, LabQuery } from "./LabShell";
import { SampleCard } from "./SampleCard";
import { t } from "./labText";
import {
  DEFAULT_MIN_SETTLED,
  groupInsufficient,
  intervalText,
  keyParts,
  modeName,
  pctOrDash,
  ppText,
  unitsInterval,
  unitsText,
} from "./labFormat";

const when = (iso: string | null | undefined) => (iso ? `${formatDateTime(iso, "UTC")} UTC` : DASH);

export function GroupCard({ g, min }: { g: LabGroup; min: number }) {
  const insufficient = groupInsufficient(g, min);
  return (
    <article
      className="min-w-0 space-y-2 rounded-md border border-border bg-card p-3"
      data-testid="lab-group"
    >
      <div className="flex flex-wrap items-center gap-1.5">
        {keyParts(g.key).map((p, i) => (
          <StatusBadge
            key={`${p}-${i}`}
            tone={i === 0 && !g.key.all ? "brand" : "neutral"}
            dot={false}
          >
            {p}
          </StatusBadge>
        ))}
        {insufficient ? (
          <StatusBadge tone="warning">{t("parlaylab.sample.insufficient")}</StatusBadge>
        ) : null}
      </div>
      <p className="text-caption text-muted-foreground">
        {t("parlaylab.group.settledOf", { settled: g.settled, generated: g.generated })} ·{" "}
        {t("parlaylab.group.record", {
          won: g.won,
          lost: g.lost,
          void: g.void,
          pending: g.pending,
        })}
      </p>
      <div>
        <Fact label={t("parlaylab.summary.hitRate")} value={pctOrDash(g.hit_rate)} />
        <Fact label={t("parlaylab.summary.interval")} value={intervalText(g.hit_rate_ci95)} />
        <Fact
          label={t("parlaylab.summary.meanOdds")}
          value={g.mean_combined_odds === null ? DASH : localFixed(g.mean_combined_odds, 2)}
        />
        <Fact label={t("parlaylab.group.optimism")} value={ppText(g.optimism_pp)} />
        <Fact
          label={t("parlaylab.group.brier")}
          value={g.brier === null ? DASH : localFixed(g.brier, 3)}
        />
        <Fact
          label={t("parlaylab.hypo.label")}
          value={g.settled > 0 ? unitsText(g.roi_per_unit) : t("parlaylab.hypo.none")}
        />
        {g.roi_ci95 ? (
          <Fact label={t("parlaylab.summary.interval")} value={unitsInterval(g.roi_ci95)} />
        ) : null}
      </div>
    </article>
  );
}

function Totals({ d }: { d: LabSummary }) {
  const tot = d.totals;
  return (
    <LabPanel title={t("parlaylab.summary.totals")} testId="lab-totals">
      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2" data-testid="lab-mode">
          <StatusBadge tone={d.state?.mode === "off" ? "neutral" : "brand"}>
            {modeName(d.state?.mode)}
          </StatusBadge>
          {d.state ? (
            <span className="text-caption text-muted-foreground">
              {t("parlaylab.summary.switch", { name: d.state.switch })} ·{" "}
              {t("parlaylab.summary.version", {
                version: d.state.version,
                eval: d.state.eval_version ?? DASH,
              })}
            </span>
          ) : null}
        </div>
        {d.note ? <Note>{d.note}</Note> : null}
        {tot ? (
          <>
            <StatGrid>
              <Stat label={t("parlaylab.summary.combos")} value={localInt(tot.combos)} />
              <Stat label={t("parlaylab.summary.eligible")} value={localInt(tot.eligible)} />
              <Stat label={t("parlaylab.summary.exploratory")} value={localInt(tot.exploratory)} />
              <Stat label={t("parlaylab.summary.pending")} value={localInt(tot.pending)} />
              <Stat label={t("parlaylab.summary.settled")} value={localInt(tot.settled)} />
              <Stat
                label={t("parlaylab.summary.overdue")}
                value={localInt(tot.overdue_to_settle)}
                tone={tot.overdue_to_settle > 0 ? "warning" : "default"}
              />
              <Stat label={t("parlaylab.summary.waves")} value={localInt(tot.waves)} />
              <Stat
                label={t("parlaylab.summary.withoutJoint")}
                value={localInt(tot.without_joint_probability)}
              />
            </StatGrid>
            <p className="text-caption text-subtle-foreground">
              {t("parlaylab.summary.first")}: {when(tot.first_at)} · {t("parlaylab.summary.last")}:{" "}
              {when(tot.last_at)}
            </p>
          </>
        ) : null}
      </div>
    </LabPanel>
  );
}

function Groups({ min }: { min: number }) {
  const [eligible, setEligible] = useState("");
  const q = useLiveQuery(
    live.parlayLabResults({ eligible: eligible === "" ? undefined : eligible === "yes" }),
  );
  return (
    <LabPanel
      title={t("parlaylab.summary.groups")}
      subtitle={t("parlaylab.summary.groupsHint")}
      testId="lab-groups"
    >
      <div className="space-y-4">
        <Toolbar>
          <Choice
            label={t("parlaylab.summary.filters.eligible")}
            value={eligible}
            onChange={setEligible}
          >
            <option value="">{t("parlaylab.summary.filters.all")}</option>
            <option value="yes">{t("parlaylab.summary.filters.yes")}</option>
            <option value="no">{t("parlaylab.summary.filters.no")}</option>
          </Choice>
        </Toolbar>
        <LabQuery
          query={q}
          skeleton="h-48"
          emptyWhen={(d) => !d || d.available === false || !d.evaluation}
        >
          {(d) => {
            const ev = d.evaluation;
            if (!ev) return null;
            const m = ev.min_settled || min;
            return (
              <div className="space-y-4">
                <div className="space-y-2">
                  <SubTitle>{t("parlaylab.summary.overall")}</SubTitle>
                  <GroupCard g={ev.overall} min={m} />
                  <Note>{t("parlaylab.hypo.note")}</Note>
                </div>
                <Note>
                  {t("parlaylab.summary.comparisons", { count: ev.comparisons })} {ev.caution}
                </Note>
                <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {ev.groups.map((g) => (
                    <GroupCard key={JSON.stringify(g.key)} g={g} min={m} />
                  ))}
                </div>
              </div>
            );
          }}
        </LabQuery>
      </div>
    </LabPanel>
  );
}

export function SummaryTab() {
  const summary = useLiveQuery(live.parlayLabSummary);
  const patterns = useLiveQuery(live.parlayLabPatterns);
  return (
    <div className="space-y-4" data-testid="lab-summary">
      <LabQuery query={summary}>
        {(d) => {
          const min = d.sample_minimum ?? DEFAULT_MIN_SETTLED;
          const sample = patterns.data?.data.available ? patterns.data.data.sample : undefined;
          return (
            <>
              <SampleCard
                sample={sample}
                min={min}
                settled={d.totals?.settled ?? 0}
                effective={d.effective_sample}
              />
              <Totals d={d} />
              <Groups min={min} />
            </>
          );
        }}
      </LabQuery>
    </div>
  );
}
