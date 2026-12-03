/**
 * PARLAYS (Intelligence, own module of the console): the laboratory of combinations. Internal, in shadow, SUPER_ADMIN only (the API
 * answers 403 to anyone else). It is not linked from any screen of the readers. The views, in the order Intelligence proposed:
 *
 *   RESUMEN      the switch, what is registered, the effective sample and the result by group
 *   GENERACIÓN   the waves of a day with their budget and funnel
 *   SALUD        the switch, the waves of the week, the backlog and the space
 *   HISTORIAL    the registered combinations, one by one
 *   CALIBRACIÓN  the joint probability against what happened, and the hypothetical return
 *   PATRONES     the pre-registered hypotheses against the latest daily report
 *   APRENDIZAJE  the laboratory's own history and ladder of evidence
 *
 * Reading only. Nothing here changes a model, a decision or a pick; nothing is sorted by performance.
 */
import { PageHeader } from "@/components/layout/PageHeader";
import { WarningBanner } from "@/components/primitives/Panel";
import { SegmentedTabs } from "@/components/system/Filters";
import { useUrlTab } from "@/lib/useUrlTab";
import { CalibrationTab } from "./CalibrationTab";
import { GenerationTab } from "./GenerationTab";
import { HealthTab } from "./HealthTab";
import { HistoryTab } from "./HistoryTab";
import { LearningTab } from "./LearningTab";
import { PatternsTab } from "./PatternsTab";
import { SummaryTab } from "./SummaryTab";
import { t } from "./labText";

export const LAB_TABS = [
  "summary",
  "generation",
  "health",
  "history",
  "calibration",
  "patterns",
  "learning",
] as const;
export type LabTab = (typeof LAB_TABS)[number];

export function ParlayLabPage() {
  const [tab, setTab] = useUrlTab(LAB_TABS, "summary");
  return (
    <div className="space-y-4" data-testid="parlay-lab-page">
      <PageHeader title={t("parlaylab.title")} description={t("parlaylab.description")} />
      <WarningBanner tone="info">{t("parlaylab.internal")}</WarningBanner>
      <SegmentedTabs
        tabs={LAB_TABS}
        value={tab}
        onChange={setTab}
        label={t("parlaylab.tabs.label")}
        format={(x) => t(`parlaylab.tabs.${x}`)}
      />
      {tab === "summary" ? <SummaryTab /> : null}
      {tab === "generation" ? <GenerationTab /> : null}
      {tab === "health" ? <HealthTab /> : null}
      {tab === "history" ? <HistoryTab /> : null}
      {tab === "calibration" ? <CalibrationTab /> : null}
      {tab === "patterns" ? <PatternsTab /> : null}
      {tab === "learning" ? <LearningTab /> : null}
    </div>
  );
}
