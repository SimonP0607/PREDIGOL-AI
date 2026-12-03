/**
 * CALIBRACIÓN Y RIESGO: the joint probability the laboratory gave against what happened, by bin with its sample, the optimism in points
 * against the plan's criterion (two at most) and the hypothetical return with its interval. Nothing is concluded under the minimum.
 */
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { TD, TH, THead, TRow, TableShell } from "@/components/primitives/DataTable";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { live } from "@/lib/api/v1/queries";
import { DASH, fmtPct, localFixed, localInt } from "@/lib/i18n/format";
import { Fact, Note, Stat, StatGrid, SubTitle } from "@/live/AiBits";
import { LabPanel, LabQuery } from "./LabShell";
import { Reliability } from "./Reliability";
import { t } from "./labText";
import { intervalText, pctOrDash, ppText, unitsInterval, unitsText } from "./labFormat";

export function CalibrationTab() {
  const q = useLiveQuery(live.parlayLabCalibration({}));
  return (
    <LabPanel
      title={t("parlaylab.calibration.title")}
      subtitle={t("parlaylab.calibration.hint")}
      testId="lab-calibration"
    >
      <LabQuery query={q} skeleton="h-72" emptyWhen={(d) => !d || d.available === false || !d.bins}>
        {(d) => {
          const crit = d.criterion;
          const bins = d.bins ?? [];
          return (
            <div className="space-y-5">
              <StatGrid>
                <Stat label={t("parlaylab.calibration.n")} value={localInt(d.n ?? 0)} />
                <Stat
                  label={t("parlaylab.calibration.brier")}
                  value={d.brier == null ? DASH : localFixed(d.brier, 3)}
                />
                <Stat label={t("parlaylab.calibration.optimism")} value={ppText(d.optimism_pp)} />
              </StatGrid>
              {crit ? (
                <div className="flex flex-wrap items-center gap-2" data-testid="lab-criterion">
                  <StatusBadge tone="neutral">
                    {crit.meets === null
                      ? t("parlaylab.calibration.undecided")
                      : crit.meets
                        ? t("parlaylab.calibration.meets")
                        : t("parlaylab.calibration.fails")}
                  </StatusBadge>
                  <span className="text-caption text-muted-foreground">
                    {t("parlaylab.calibration.criterion", { max: crit.max_optimism_pp })}
                  </span>
                </div>
              ) : null}
              {d.without_joint_probability ? (
                <Note>
                  {t("parlaylab.calibration.withoutJoint", { count: d.without_joint_probability })}
                </Note>
              ) : null}
              <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,24rem)_1fr]">
                <div className="space-y-2">
                  <SubTitle>{t("parlaylab.calibration.chartTitle")}</SubTitle>
                  <Reliability bins={bins} maxOptimismPp={crit?.max_optimism_pp ?? 2} />
                </div>
                <div className="min-w-0 space-y-2">
                  <SubTitle>{t("parlaylab.calibration.bins")}</SubTitle>
                  <TableShell compact>
                    <THead>
                      <TH>{t("parlaylab.calibration.range")}</TH>
                      <TH align="right">n</TH>
                      <TH align="right">{t("parlaylab.calibration.mean")}</TH>
                      <TH align="right">{t("parlaylab.calibration.hit")}</TH>
                      <TH>{t("parlaylab.summary.interval")}</TH>
                    </THead>
                    <tbody>
                      {bins.map((b) => (
                        <TRow key={b.from}>
                          <TD>
                            {fmtPct(b.from, 0)} – {fmtPct(b.to, 0)}
                          </TD>
                          <TD align="right">{b.n}</TD>
                          <TD align="right">{pctOrDash(b.p_joint_mean)}</TD>
                          <TD align="right">
                            {b.n === 0 ? t("parlaylab.calibration.empty") : pctOrDash(b.hit_rate)}
                          </TD>
                          <TD>{intervalText(b.hit_rate_ci95)}</TD>
                        </TRow>
                      ))}
                    </tbody>
                  </TableShell>
                </div>
              </div>
              {d.risk ? (
                <div className="space-y-1" data-testid="lab-risk">
                  <SubTitle>{t("parlaylab.calibration.risk")}</SubTitle>
                  <Fact label={t("parlaylab.hypo.label")} value={unitsText(d.risk.roi_per_unit)} />
                  <Fact
                    label={t("parlaylab.summary.interval")}
                    value={unitsInterval(d.risk.roi_ci95)}
                  />
                  <Note>{t("parlaylab.hypo.note")}</Note>
                </div>
              ) : null}
            </div>
          );
        }}
      </LabQuery>
    </LabPanel>
  );
}
