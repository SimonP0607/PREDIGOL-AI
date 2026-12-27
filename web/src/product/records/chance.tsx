/** How likely it is that a parlay's selections are all right, in words (UX-513): the same in Mi parlay and in the one PrediGol builds. */
import { t } from "@/lib/i18n";
import type { ParlayRisk } from "@/lib/api/v1/types_product";
import { cn } from "@/lib/utils";
import { inHundreds } from "./model";

/** «De cada 100 parlays así acertarían unos 10.» */
export function hundredsText(p: number): string {
  const x = inHundreds(p);
  return x === null
    ? t("records.slip.sum.rare")
    : t(`records.slip.sum.of${x.of}`, { count: x.count });
}

const TONE: Record<ParlayRisk, string> = {
  moderate: "bg-foreground/[0.06] text-foreground",
  high: "bg-warning-soft text-warning",
  very_high: "bg-negative-soft text-negative",
};

export function RiskPill({ risk, testId }: { risk: ParlayRisk; testId?: string | undefined }) {
  return (
    <span
      className={cn("inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold", TONE[risk])}
      data-testid={testId}
      data-risk={risk}
    >
      {t(`records.slip.risk.${risk}`)}
    </span>
  );
}
