/**
 * The customers' lifecycle for the owner (plan UX, B11 and section 40): how many are in each state on the newest day
 * computed, the share who renew, who activate within a week and who come back in the second week and the second month. A
 * share of a cohort under 30 readers is not shown because a percentage of five people is a story, not a measure; with none to show, one
 * line says from how many readers on they come. Nothing here is optimised: no message and no nudge is sent because of these figures.
 */
import type { LifecycleMetrics } from "@/lib/api/v1/types_events";
import { COHORT_MIN, CUSTOMER_STATES, calendarDay, rateText } from "./lifecycleFigures";
import { t } from "@/lib/i18n";
import { fmtInt } from "@/lib/i18n/format";
import { formatDateYear } from "@/lib/time";

function Figure({ label, value, testId }: { label: string; value: string; testId: string }) {
  return (
    <div className="rounded-md border border-border p-3" data-testid={testId}>
      <p className="text-caption text-muted-foreground">{label}</p>
      <p className="numeric font-display text-base font-semibold">{value}</p>
    </div>
  );
}

export function LifecycleView({ m }: { m: LifecycleMetrics }) {
  // the shares that exist; four times «not enough data» said nothing four times (UX-518)
  const rates = (
    [
      ["renewal", m.renewal_30d],
      ["activation", m.activation_7d],
      ["d7", m.retention_d7],
      ["d30", m.retention_d30],
    ] as const
  ).filter(([, rate]) => rate.value !== null);
  return (
    <div className="space-y-4" data-testid="lifecycle-overview">
      <p className="text-caption text-muted-foreground">
        {m.day
          ? t("admin.product.lifecycle.day", { date: formatDateYear(calendarDay(m.day)) })
          : t("admin.product.lifecycle.noDay")}
      </p>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {CUSTOMER_STATES.map((s) => (
          <Figure
            key={s}
            testId={`lifecycle-state-${s}`}
            label={t(`admin.customers.lifecycle.state.${s}`)}
            value={fmtInt(m.states[s] ?? 0)}
          />
        ))}
      </div>
      {rates.length > 0 ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {rates.map(([key, rate]) => (
            <Figure
              key={key}
              testId={`lifecycle-${key}`}
              label={t(`admin.product.lifecycle.${key}`)}
              value={rateText(rate)}
            />
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground" data-testid="lifecycle-soon">
          {t("admin.product.lifecycle.soon", { min: COHORT_MIN })}
        </p>
      )}
    </div>
  );
}
