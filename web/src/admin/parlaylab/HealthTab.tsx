/**
 * SALUD: the switch, the waves of the last week, the backlog to settle and the space the tables take. A backlog is the one figure
 * that is a fault of ours when it is not zero, so it is the one that is not neutral.
 */
import { WarningBanner } from "@/components/primitives/Panel";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { live } from "@/lib/api/v1/queries";
import { DASH, localFixed, localInt } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import { Fact, Stat, StatGrid, SubTitle } from "@/live/AiBits";
import { LabPanel, LabQuery } from "./LabShell";
import { t } from "./labText";
import { bytesText, modeName } from "./labFormat";

export function HealthTab() {
  const q = useLiveQuery(live.parlayLabHealth);
  return (
    <LabPanel title={t("parlaylab.health.title")} testId="lab-health">
      <LabQuery query={q} skeleton="h-56">
        {(d) => {
          const overdue = d.backlog?.unsettled_overdue ?? 0;
          const st = d.storage;
          return (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge tone={d.state?.mode === "off" ? "neutral" : "brand"}>
                  {modeName(d.state?.mode)}
                </StatusBadge>
                <span className="text-caption text-muted-foreground">
                  {t("parlaylab.health.switch")}: {d.state?.switch ?? DASH}
                </span>
              </div>
              <div className="space-y-2">
                <SubTitle>{t("parlaylab.health.backlog")}</SubTitle>
                {overdue > 0 ? (
                  <div data-testid="lab-overdue">
                    <WarningBanner tone="negative">
                      {t("parlaylab.health.overdue")}: {localInt(overdue)}.{" "}
                      {t("parlaylab.health.overdueBad")}
                    </WarningBanner>
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground" data-testid="lab-overdue-ok">
                    {t("parlaylab.health.overdueOk")}
                  </p>
                )}
              </div>
              {d.waves ? (
                <div className="space-y-2">
                  <SubTitle>{t("parlaylab.health.waves")}</SubTitle>
                  <StatGrid>
                    <Stat
                      label={t("parlaylab.health.waves7d")}
                      value={localInt(d.waves.waves_7d)}
                    />
                    <Stat
                      label={t("parlaylab.health.avg")}
                      value={localFixed(d.waves.avg_seconds, 1)}
                    />
                    <Stat
                      label={t("parlaylab.health.max")}
                      value={localFixed(d.waves.max_seconds, 1)}
                    />
                    <Stat
                      label={t("parlaylab.health.byTime")}
                      value={localInt(d.waves.stopped_by_time)}
                      tone={d.waves.stopped_by_time > 0 ? "warning" : "default"}
                    />
                  </StatGrid>
                  <p className="text-caption text-subtle-foreground">
                    {t("parlaylab.health.last")}:{" "}
                    {d.waves.last_wave_at
                      ? `${formatDateTime(d.waves.last_wave_at, "UTC")} UTC`
                      : DASH}
                  </p>
                </div>
              ) : null}
              {d.budgets ? (
                <div className="space-y-1">
                  <SubTitle>{t("parlaylab.health.budgets")}</SubTitle>
                  <Fact
                    label={t("parlaylab.health.maxCombos")}
                    value={localInt(d.budgets.max_combos)}
                  />
                  <Fact
                    label={t("parlaylab.health.maxPool")}
                    value={localInt(d.budgets.max_pool)}
                  />
                  <Fact
                    label={t("parlaylab.health.maxSeconds")}
                    value={localFixed(d.budgets.max_seconds, 0)}
                  />
                </div>
              ) : null}
              {st ? (
                <div className="space-y-1">
                  <SubTitle>{t("parlaylab.health.storage")}</SubTitle>
                  <Fact label={t("parlaylab.health.combos")} value={bytesText(st.combos_bytes)} />
                  <Fact label={t("parlaylab.health.legs")} value={bytesText(st.legs_bytes)} />
                  <Fact
                    label={t("parlaylab.health.settlements")}
                    value={bytesText(st.settlements_bytes)}
                  />
                  <Fact
                    label={t("parlaylab.health.wavesTable")}
                    value={bytesText(st.waves_bytes)}
                  />
                  <Fact label={t("parlaylab.health.total")} value={bytesText(st.total_bytes)} />
                </div>
              ) : null}
            </div>
          );
        }}
      </LabQuery>
    </LabPanel>
  );
}
