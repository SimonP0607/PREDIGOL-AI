/**
 * The one plan, in the profile's Membership block (UX-004): the monthly price in each currency the owner offers, the
 * trial, what the plan includes and how it is paid today. No payment gateway is behind it - the reader pays by the means
 * agreed and the owner records it - so the block says so instead of promising a checkout. With no price set it says no
 * price: a price is never guessed.
 */
import { Check } from "lucide-react";
import type { MembershipPlan as Plan } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { Card } from "@/product/shared/States";
import { priceLine } from "./membership";
import { Part } from "./pieces";

const INCLUDES = ["analysis", "forecast", "explain", "picks", "myPicks", "help"] as const;

export function MembershipPlan({
  plan,
  member = false,
}: {
  plan: Plan;
  /** Someone who already pays is not told how a trial begins. */
  member?: boolean;
}) {
  const price = priceLine(plan.prices);
  return (
    <Part title={t("profile.membership.plan.title")} testId="membership-plan">
      <Card as="div" className="space-y-3 p-4">
        {price ? (
          <p
            className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 text-sm"
            data-testid="membership-price"
          >
            <span className="numeric font-display font-bold">{price}</span>{" "}
            {plan.prices.length > 1 ? (
              <span className="text-xs text-muted-foreground">
                {t("profile.membership.plan.priceHelp")}
              </span>
            ) : null}
          </p>
        ) : null}
        {member ? null : (
          <p className="text-sm text-muted-foreground" data-testid="membership-trial">
            {t("profile.membership.plan.trial", { days: plan.trial_days })}
          </p>
        )}
        <div className="space-y-2">
          <h3 className="text-label text-subtle-foreground">
            {t("profile.membership.plan.includesTitle")}
          </h3>
          <ul className="space-y-1.5 text-sm" data-testid="membership-includes">
            {INCLUDES.map((key) => (
              <li key={key} className="flex gap-2">
                <Check aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-positive" />
                <span>{t(`profile.membership.plan.includes.${key}`)}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-muted-foreground" data-testid="membership-how">
          {t("profile.membership.plan.how")}
        </p>
        <p className="text-xs text-muted-foreground" data-testid="membership-not-bets">
          {t("profile.membership.plan.notBets")}
        </p>
      </Card>
    </Part>
  );
}
