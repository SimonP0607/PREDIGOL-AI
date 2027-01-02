/**
 * What several selections of one match pay as the one bet they are (IA-726, UX-650): under the odds of each, as a subtotal. Nothing when one of
 * them has no price; «calculando…» while the server, the only one who can count it, has not answered.
 */
import type { ParlayTogether } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";

export function JointOdds({
  of,
  waiting = false,
  className,
}: {
  of: ParlayTogether | null | undefined;
  waiting?: boolean;
  className?: string;
}) {
  const odds = of?.odds ?? null;
  if (odds === null && !waiting) return null;
  return (
    <p
      data-testid="joint-odds"
      className={cn("flex flex-wrap items-baseline justify-between gap-x-3 text-sm", className)}
    >
      <span className="text-muted-foreground">{t("records.slip.joint.label")}</span>
      {odds === null ? (
        <span className="ml-auto text-caption text-muted-foreground">
          {t("records.slip.sum.calculating")}
        </span>
      ) : (
        <b className="numeric ml-auto font-semibold text-gold-strong">
          {of?.sold_by
            ? t("records.slip.joint.sold", { odds: formatOdds(odds), house: of.sold_by })
            : t("records.slip.joint.about", { odds: formatOdds(odds) })}
        </b>
      )}
    </p>
  );
}
