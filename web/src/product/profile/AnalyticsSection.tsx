/**
 * The usage statistics, in the reader's Privacy block (plan de cierre UX, 1.2): a switch that starts off and carries the
 * sentence of the processing policy the decision records - which the reader can turn on or off at any moment. While it
 * is off nothing of the reader's use is recorded, even when the owner has the statistics on (FBI_PRODUCT_EVENTS=consent).
 */
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { v1 } from "@/lib/api/v1/client";
import { t, useI18n } from "@/lib/i18n";
import { formatDateYear } from "@/lib/time";
import { errorMessage } from "@/product/shared/States";
import { Group } from "./Block";
import { analyticsOf, type OptionalState } from "./consents";
import { SwitchRow } from "./SwitchRow";

export function AnalyticsView({
  analytics,
  busy,
  failure,
  onToggle,
}: {
  analytics: OptionalState;
  busy: boolean;
  failure: string | null;
  onToggle: () => void;
}) {
  const { purpose, latest } = analytics;
  const on = latest?.granted === true;
  return (
    <Group title={t("legal.privacy.analytics.title")} testId="analytics" className="py-1.5">
      <SwitchRow
        on={on}
        busy={busy}
        onToggle={onToggle}
        testId="analytics-switch"
        title={<span className="font-normal">{purpose.statement}</span>}
        help={
          <>
            {t("legal.privacy.analytics.help")}
            {latest ? (
              <span className="block" data-testid="analytics-since">
                {t(
                  latest.granted ? "legal.privacy.analytics.since" : "legal.privacy.analytics.left",
                  { date: formatDateYear(latest.at) },
                )}
              </span>
            ) : null}
          </>
        }
      />
      {failure ? (
        <p role="alert" className="pb-2 text-xs text-negative">
          {failure}
        </p>
      ) : null}
    </Group>
  );
}

export function AnalyticsSection() {
  const qc = useQueryClient();
  const { locale } = useI18n();
  const state = useQuery({
    queryKey: ["me", "consents", locale],
    queryFn: () => v1.myConsents(locale),
  });
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const analytics = analyticsOf(state.data);
  // Not listed - or the consents could not be read: the rows above show the error.
  if (!analytics) return null;
  const on = analytics.latest?.granted === true;

  async function toggle() {
    if (!analytics) return;
    setBusy(true);
    setFailure(null);
    try {
      const next = await v1.decideConsents({
        decisions: [
          { kind: analytics.purpose.kind, granted: !on, version: analytics.purpose.version },
        ],
        locale,
        source: "profile",
      });
      qc.setQueryData(["me", "consents", locale], next);
      await qc.invalidateQueries({ queryKey: ["me", "consents"] });
    } catch (err) {
      setFailure(errorMessage(err));
      await qc.invalidateQueries({ queryKey: ["me", "consents"] });
    } finally {
      setBusy(false);
    }
  }

  return (
    <AnalyticsView
      analytics={analytics}
      busy={busy}
      failure={failure}
      onToggle={() => void toggle()}
    />
  );
}
