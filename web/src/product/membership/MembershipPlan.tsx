/**
 * What the membership includes (UX-515; UX-004), in the profile's Membership: open for whoever is deciding - a trial, an account with
 * no month yet -, on request for whoever already pays. The price is on the gold card above, and how it is paid, in its own steps.
 */
import { Check, ChevronDown } from "lucide-react";
import type { MembershipPlan as Plan } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { Card } from "@/product/shared/States";
import { priceLine } from "./membership";
import { Part } from "./pieces";

const INCLUDES = [
  "matches",
  "picks",
  "odds",
  "news",
  "myPicks",
  "explain",
  "games",
  "notices",
] as const;

function Includes({ plan }: { plan: Plan }) {
  const price = priceLine(plan.prices);
  return (
    <div className="space-y-3">
      <ul className="space-y-2 text-sm" data-testid="membership-includes">
        {INCLUDES.map((key) => (
          <li key={key} className="flex gap-2.5">
            <Check aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-positive" />
            <span>{t(`profile.membership.plan.includes.${key}`)}</span>
          </li>
        ))}
      </ul>
      {price ? (
        <p className="numeric text-sm font-semibold" data-testid="membership-price">
          {price}
        </p>
      ) : null}
      <p className="text-xs text-muted-foreground" data-testid="membership-how">
        {t("profile.membership.plan.how")}
      </p>
      <p className="text-xs text-muted-foreground" data-testid="membership-not-bets">
        {t("profile.membership.plan.notBets")}
      </p>
    </div>
  );
}

export function MembershipPlan({
  plan,
  member = false,
}: {
  plan: Plan;
  /** Someone who already pays knows it: it opens if they want to read it. */
  member?: boolean;
}) {
  if (member)
    return (
      <Card as="div" className="overflow-hidden p-0" data-testid="membership-plan">
        <details className="group">
          <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-2.5 text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            {t("profile.membership.plan.title")}
            <ChevronDown
              aria-hidden
              className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open:rotate-180"
            />
          </summary>
          <div className="border-t border-border p-4">
            <Includes plan={plan} />
          </div>
        </details>
      </Card>
    );
  return (
    <Part title={t("profile.membership.plan.title")} testId="membership-plan">
      <Card as="div" className="p-4">
        <Includes plan={plan} />
      </Card>
    </Part>
  );
}
