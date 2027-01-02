/**
 * The profile's Membership (UX-515; plan UX, A8; sheet U07): the gold card with the state now in one sentence, its date, how much of
 * it has gone by and what a month costs, discount included; how to pay, step by step; the coupon; the payments before; what it
 * includes, on request for whoever already pays; and whom to ask. Read from /me/membership, which no gate closes: a limited reader
 * sees here why, and how to come back.
 */
import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, CalendarClock } from "lucide-react";
import { v1 } from "@/lib/api/v1/client";
import type { MembershipSummary, MyMembership, MyPeriod } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { formatDateLong, formatDateYear } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Card, ErrorState, SkeletonCards } from "@/product/shared/States";
import { AskTheBot } from "@/product/telegram/AskTheBot";
import { coverNow, graceDays } from "./cover";
import {
  membershipLine,
  membershipQuiet,
  onTrial,
  priceText,
  renewsFrom,
  showsDaysLeft,
} from "./membership";
import { MembershipDiscounts } from "./MembershipDiscounts";
import { MembershipPlan } from "./MembershipPlan";
import { PAYMENT_REQUEST_KEY, PaymentRequestPanel, useAsksWhom } from "./PaymentRequestPanel";
import { Part, Row } from "./pieces";
import { RenewOptions } from "./RenewOptions";

function amountOf(p: MyPeriod): string | null {
  return p.amount && p.currency ? priceText({ amount: p.amount, currency: p.currency }) : null;
}

/** What the membership is: a month that is paid or a courtesy. A trial says so in its state; an account without a period has none. */
function kindText(m: MembershipSummary): string | null {
  if (m.kind === "paid") return t("profile.membership.monthly");
  return m.kind === "courtesy" ? t("profile.membership.period.courtesy") : null;
}

/** The gold card: where the membership is today. */
export function StateCard({ view, now }: { view: MyMembership; now?: number }) {
  const { membership: m, periods, enforced, plan, discounts } = view;
  if (!m) return null;
  const quiet = membershipQuiet(m);
  const cover = coverNow(m, periods, now);
  const grace = graceDays(m);
  const kind = kindText(m);
  const from = renewsFrom(m);
  const prices = discounts.offer?.prices.length ? discounts.offer.prices : plan.prices;
  return (
    <Card premium className="space-y-3 p-4" data-testid="membership-now">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span
          className={cn(
            "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold",
            quiet
              ? "border-positive/40 bg-positive-soft text-positive"
              : "border-warning/40 bg-warning-soft text-warning",
          )}
          data-testid="membership-state"
        >
          <CalendarClock aria-hidden className="h-3.5 w-3.5" />
          {t(`profile.membership.state.${m.state}`)}
        </span>
        {kind ? <span className="text-xs text-muted-foreground">{kind}</span> : null}
      </div>
      <div className="space-y-1">
        <h2
          className="text-balance text-lg font-semibold leading-snug"
          data-testid="membership-line"
        >
          {membershipLine(m)}
        </h2>
        {showsDaysLeft(m) ? (
          <p className="text-sm text-foreground-soft">
            <span data-testid="membership-days-left">
              {t("profile.membership.daysLeft", { count: m.days_left ?? 0 })}
            </span>
            {m.state === "expiring" && enforced && grace
              ? ` ${t(`profile.membership.${onTrial(m) ? "graceNoteTrial" : "graceNote"}`, { days: grace })}`
              : ""}
          </p>
        ) : null}
        {from && !m.will_not_renew ? (
          <p className="text-sm text-muted-foreground" data-testid="membership-renews-from">
            {t("profile.membership.renewsFrom", { date: formatDateLong(from) })}
          </p>
        ) : null}
        {m.will_not_renew ? (
          <p className="text-sm text-muted-foreground">{t("profile.membership.willNotRenew")}</p>
        ) : null}
        {!enforced && m.state === "expired" ? (
          <p className="text-sm text-muted-foreground">{t("profile.membership.notEnforced")}</p>
        ) : null}
      </div>
      {cover ? (
        // the two dates say it in words: the bar is the same thing drawn
        <div className="space-y-1.5" data-testid="membership-cover">
          <div aria-hidden className="h-1.5 overflow-hidden rounded-full bg-black/30">
            <div className="h-full rounded-full bg-gold" style={{ width: `${cover.gone}%` }} />
          </div>
          <p className="numeric flex justify-between gap-3 text-xs text-muted-foreground">
            <span>{formatDateYear(cover.from)}</span>
            <span>{formatDateYear(cover.to)}</span>
          </p>
        </div>
      ) : null}
      {prices.length ? (
        <dl className="border-t border-gold/20 pt-1">
          <Row label={t("profile.membership.value")}>
            <span className="numeric font-bold" data-testid="membership-value">
              {prices.map(priceText).join(` ${t("profile.membership.plan.or")} `)}
            </span>
            {discounts.offer ? (
              <span className="block text-xs text-positive">
                {t("profile.membership.discount.carried", { percent: discounts.offer.percent })}
              </span>
            ) : null}
          </Row>
        </dl>
      ) : null}
    </Card>
  );
}

/** What was paid, newest first, with the trial and the courtesies among them: every stretch the account has had. */
export function PastPayments({ periods }: { periods: readonly MyPeriod[] }) {
  if (!periods.length) return null;
  const paid = periods.some((p) => p.kind === "paid");
  return (
    <Part title={paid ? t("profile.membership.payments") : t("profile.membership.history")}>
      <Card as="div" className="px-4 py-1">
        <ul className="divide-y divide-border" data-testid="membership-periods">
          {periods.map((p) => {
            const amount = amountOf(p);
            const how = [
              p.kind === "paid" ? null : t(`profile.membership.period.${p.kind}`),
              p.method ? t(`profile.membership.methods.${p.method}`) : null,
              amount,
              p.discount_percent
                ? t("profile.membership.discount.carried", { percent: p.discount_percent })
                : null,
            ].filter(Boolean);
            return (
              <li
                key={`${p.kind}-${p.starts_at}`}
                className="flex items-start justify-between gap-3 py-3"
              >
                <span className="min-w-0 flex-1 space-y-0.5">
                  <span className="numeric block text-sm font-semibold">
                    {t("profile.membership.range", {
                      from: formatDateYear(p.starts_at),
                      to: formatDateYear(p.ends_at),
                    })}
                  </span>
                  {how.length ? (
                    <span className="numeric block text-xs text-muted-foreground">
                      {how.join(" · ")}
                    </span>
                  ) : null}
                </span>
                {p.kind === "paid" ? (
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-positive-soft px-2 py-0.5 text-xs font-semibold text-positive">
                    <BadgeCheck aria-hidden className="h-3.5 w-3.5" />
                    {t("profile.membership.verified")}
                  </span>
                ) : null}
              </li>
            );
          })}
        </ul>
      </Card>
    </Part>
  );
}

export function MembershipView({ view }: { view: MyMembership }) {
  const m = view.membership;
  const doubts = useAsksWhom(m?.state);
  if (!m) return null;
  return (
    <div className="space-y-6" data-testid="membership-card" data-state={m.state}>
      <StateCard view={view} />
      <PaymentRequestPanel membership={m} contact={view.renew} />
      <MembershipDiscounts discounts={view.discounts} />
      <PastPayments periods={view.periods} />
      <MembershipPlan plan={view.plan} member={m.kind === "paid"} />
      {doubts ? (
        <Part title={t("profile.membership.doubts")}>
          <RenewOptions contact={view.renew} />
        </Part>
      ) : null}
    </div>
  );
}

export function MembershipCard() {
  const q = useQuery({ queryKey: ["v1", "me", "membership"], queryFn: v1.myMembership });
  // how to pay is asked for with it and not after it: it came last, above the coupon and the history, and pushed them a screen down (UX-656)
  const pay = useQuery({ queryKey: PAYMENT_REQUEST_KEY, queryFn: v1.myPaymentRequests });
  // one that fails is not waited for: the page says the rest without it
  if (q.isPending || (pay.isPending && pay.failureCount === 0)) return <SkeletonCards count={2} />;
  if (q.isError) {
    return (
      <Card data-testid="membership-error">
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      </Card>
    );
  }
  return (
    <div className="space-y-6">
      <MembershipView view={q.data} />
      <AskTheBot topic="membresia" />
    </div>
  );
}
