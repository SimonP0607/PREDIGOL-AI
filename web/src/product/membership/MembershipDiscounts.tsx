/**
 * The discounts in the profile's Membership (UX-515; UX-005): the one the next payment gets, the loyalty rule with where the
 * reader stands in it, the coupons held, and the field to type a code, on request. Without any of them it is one button: «you have
 * no discount» is nothing to read. The price with the discount is on the gold card and in the step of paying. The loyalty rule is
 * shown only while the owner has it on, and the reader's own counts are the server's.
 */
import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, Ticket } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import type { MyDiscounts } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { Card, errorMessage } from "@/product/shared/States";
import { offerSource } from "./membership";
import { Part } from "./pieces";
import { fieldVariants } from "@/components/ui/field";
import { cn } from "@/lib/utils";

function couponError(e: unknown): string {
  if (e instanceof LiveApiError && e.code === "rate_limited")
    return t("profile.membership.discount.tooMany");
  return errorMessage(e);
}

export function MembershipDiscounts({ discounts }: { discounts: MyDiscounts }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const redeem = useMutation({
    mutationFn: () => v1.redeemCoupon(code.trim()),
    onSuccess: (r) => {
      setError(null);
      setCode("");
      setOpen(false);
      setDone(t("profile.membership.discount.redeemed", { code: r.code, percent: r.percent }));
      void qc.invalidateQueries({ queryKey: ["v1", "me", "membership"] });
      // what is to be paid carries the discount too
      void qc.invalidateQueries({ queryKey: ["v1", "me", "payment-request"] });
    },
    onError: (e) => {
      setDone(null);
      setError(couponError(e));
    },
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!code.trim() || redeem.isPending) return;
    redeem.mutate();
  }
  const { offer, coupons, loyalty } = discounts;
  return (
    <Part title={t("profile.membership.discount.title")} testId="membership-discounts">
      <Card as="div" className="space-y-3 p-4">
        {offer ? (
          <p
            className="text-sm font-medium text-positive"
            data-testid="membership-offer"
            data-kind={offer.kind}
          >
            {t("profile.membership.discount.offer", {
              percent: offer.percent,
              source: offerSource(offer),
            })}
          </p>
        ) : null}
        {loyalty ? (
          <p className="text-sm text-muted-foreground" data-testid="membership-loyalty">
            {t("profile.membership.discount.loyalty", {
              percent: loyalty.percent,
              months: loyalty.after_months,
            })}{" "}
            {loyalty.active
              ? t("profile.membership.discount.loyaltyActive")
              : t("profile.membership.discount.loyaltyProgress", { count: loyalty.paid_months })}
          </p>
        ) : null}
        {coupons.length ? (
          <div className="space-y-1.5" data-testid="membership-coupons">
            <h3 className="text-xs font-medium text-muted-foreground">
              {t("profile.membership.discount.held")}
            </h3>
            <ul className="flex flex-wrap gap-1.5 text-xs">
              {coupons.map((c) => (
                <li
                  key={c.code}
                  className="numeric inline-flex items-center gap-1 rounded-full border border-border-strong px-2.5 py-1"
                >
                  <Ticket aria-hidden className="h-3.5 w-3.5" />
                  {t("profile.membership.discount.coupon", { code: c.code, percent: c.percent })}
                </li>
              ))}
            </ul>
            <p className="text-xs text-muted-foreground">{t("profile.membership.discount.rule")}</p>
          </div>
        ) : null}
        {done ? (
          <p role="status" className="text-sm text-positive" data-testid="coupon-done">
            {done}
          </p>
        ) : null}
        {open ? (
          <form onSubmit={submit} className="space-y-1.5" data-testid="membership-coupon-form">
            <label className="block text-xs font-medium" htmlFor="coupon-code">
              {t("profile.membership.discount.placeholder")}
            </label>
            {/* on a phone the button goes under the field, which is then as wide as a code; the capitals are for the code */}
            <div className="flex flex-wrap gap-2">
              <input
                id="coupon-code"
                value={code}
                maxLength={40}
                autoComplete="off"
                autoCapitalize="characters"
                autoFocus
                spellCheck={false}
                onChange={(e) => setCode(e.target.value)}
                className={cn(fieldVariants(), "numeric min-w-48 flex-1 uppercase")}
                data-testid="coupon-code"
              />
              <button
                type="submit"
                disabled={!code.trim() || redeem.isPending}
                className={buttonVariants({ variant: "primary" })}
                data-testid="coupon-submit"
              >
                {redeem.isPending ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
                {t("profile.membership.discount.use")}
              </button>
            </div>
            {error ? (
              <p role="alert" className="text-xs text-negative" data-testid="coupon-error">
                {error}
              </p>
            ) : null}
          </form>
        ) : (
          <button
            type="button"
            onClick={() => {
              setOpen(true);
              setDone(null);
            }}
            data-testid="coupon-open"
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            <Ticket aria-hidden className="h-4 w-4" />
            {t("profile.membership.discount.haveOne")}
          </button>
        )}
      </Card>
    </Part>
  );
}
