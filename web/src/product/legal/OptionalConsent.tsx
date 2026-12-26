/**
 * The box the gate offers apart from the ones it asks for (plan de cierre UX, 1.2): the usage statistics under a
 * pseudonym. Unticked, marked as optional, with the exact sentence the server stores and a link to the policy it is on.
 * It never counts for opening the gate: leaving it as it is records nothing.
 */
import type { ConsentPurpose } from "@/lib/api/v1/types_customer";
import { t } from "@/lib/i18n";
import { ConsentBox } from "./ConsentBox";

export function OptionalConsent({
  purpose,
  ticked,
  onToggle,
}: {
  purpose: ConsentPurpose;
  ticked: boolean;
  onToggle: (on: boolean) => void;
}) {
  return (
    <div className="border-t border-border pt-3" data-testid="consent-optional">
      <p className="text-xs font-semibold text-muted-foreground">{t("legal.gate.optional")}</p>
      <ConsentBox
        purpose={purpose}
        ticked={ticked}
        onToggle={onToggle}
        testId={`consent-${purpose.kind}`}
        note={t("legal.gate.optionalHelp")}
      />
    </div>
  );
}
