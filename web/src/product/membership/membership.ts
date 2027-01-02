/**
 * The membership in the reader's words (plan UX, A8; section 22): pure, so it is tested without a page. The state
 * comes from the server, computed from dates; this only says it - with the date in the reader's time zone - and
 * decides which pages a limited account still opens.
 */
import type { DiscountOffer, MembershipSummary, PlanPrice } from "@/lib/api/v1/types_membership";
import { t } from "@/lib/i18n";
import { localDecimalText, localInt } from "@/lib/i18n/format";
import { formatDateLong } from "@/lib/time";

/** What a limited account still opens: its profile (with its membership and its data), its saved picks, the help and
 * the legal texts. The server refuses the rest of the product (403 membership_expired / membership_suspended / membership_required). */
export function isLimitedPath(path: string): boolean {
  const p = path.replace(/\/+$/, "") || "/";
  return (
    p === "/profile" ||
    // each section of the profile is its own screen (plan maestro UX/UI 2026, decision 7)
    p.startsWith("/profile/") ||
    p === "/my-picks" ||
    p === "/help" ||
    p.startsWith("/help/") ||
    p.startsWith("/legal/")
  );
}

function day(iso: string | null): string {
  return iso ? formatDateLong(iso) : "";
}

/** What it has is its free days, or had: nothing of it was paid, so nothing of it is «renewed» (UX-631). */
export function onTrial(m: Pick<MembershipSummary, "kind">): boolean {
  return m.kind === "trial";
}

/** The day the free days end, for who is in them; null for anybody else. */
export function trialUntil(
  m: Pick<MembershipSummary, "kind" | "ends_at" | "limited"> | null | undefined,
): string | null {
  return m && onTrial(m) && !m.limited && m.ends_at ? day(m.ends_at) : null;
}

/** What the way to the payment is called: it starts where nothing was paid yet, and is renewed where something was. */
export function wayIn(m: Pick<MembershipSummary, "kind" | "state">): "start" | "renew" {
  return m.state === "none" || onTrial(m) ? "start" : "renew";
}

/** The card's sentence for the state now. */
export function membershipLine(m: MembershipSummary): string {
  switch (m.state) {
    case "trial":
      return t("profile.membership.line.trial", { date: day(m.ends_at) });
    case "active":
      return t("profile.membership.line.active", { date: day(m.ends_at) });
    case "renewed":
      return t("profile.membership.line.renewed", { date: day(m.ends_at) });
    case "expiring":
      return m.kind === "trial"
        ? t("profile.membership.line.expiringTrial", { date: day(m.ends_at) })
        : t("profile.membership.line.expiring", { date: day(m.ends_at) });
    case "grace":
      return t(`profile.membership.${onTrial(m) ? "banner.graceTrial" : "line.grace"}`, {
        date: day(m.grace_until),
      });
    case "expired":
      return t(`profile.membership.line.${onTrial(m) ? "expiredTrial" : "expired"}`);
    case "suspended":
      return t("profile.membership.line.suspended");
    case "none":
      return t("profile.membership.line.none");
  }
}

/**
 * The quiet notice at the top of every page, or null: from 7 days before the end (3 in a trial), the day before, the
 * grace (fixed), and - on the pages a limited account still opens - the limit itself. No countdown, no offer, no
 * alarm colours: a notice of the service the reader has.
 */
export function bannerText(m: MembershipSummary): string | null {
  switch (m.state) {
    case "expiring": {
      const eve = (m.days_left ?? 99) <= 1;
      if (m.kind === "trial") {
        return eve
          ? t("profile.membership.banner.eveTrial")
          : t("profile.membership.banner.expiringTrial", { date: day(m.ends_at) });
      }
      return eve
        ? t("profile.membership.banner.eve")
        : t("profile.membership.banner.expiring", { date: day(m.ends_at) });
    }
    case "grace":
      return t(`profile.membership.banner.${onTrial(m) ? "graceTrial" : "grace"}`, {
        date: day(m.grace_until),
      });
    case "expired":
      return m.limited
        ? t(`profile.membership.banner.${onTrial(m) ? "expiredTrial" : "expired"}`)
        : membershipLine(m);
    case "suspended":
      return t("profile.membership.banner.suspended");
    case "none":
      // An account without a period - it registered when that gave no trial (UX-631) - waits for its first one.
      return m.limited ? t("profile.membership.banner.none") : null;
    default:
      return null;
  }
}

/** A WhatsApp chat with the business number and a first line already written. */
export function whatsappLink(digits: string, text: string): string {
  return `https://wa.me/${digits.replace(/\D/g, "")}?text=${encodeURIComponent(text)}`;
}

/** Nothing to do about it now: it runs, it was renewed or it is a trial that has days left. */
export function membershipQuiet(m: Pick<MembershipSummary, "state" | "limited">): boolean {
  return (
    m.state === "active" ||
    m.state === "renewed" ||
    m.state === "trial" ||
    (m.state === "none" && !m.limited)
  );
}

/**
 * From when it can be renewed here, for whoever wants to pay before being told: the days of notice of the server (membership.py). A trial is
 * paid whenever its reader likes (UX-631).
 */
export function renewsFrom(m: Pick<MembershipSummary, "state" | "ends_at">): string | null {
  if (!m.ends_at || m.state !== "active") return null;
  return new Date(Date.parse(m.ends_at) - 7 * 86_400_000).toISOString();
}

/** Days left are said while the cover runs. */
export function showsDaysLeft(m: MembershipSummary): boolean {
  return (
    m.days_left !== null &&
    ["trial", "active", "expiring", "renewed"].includes(m.state) &&
    m.ends_at !== null
  );
}

/** An amount as the reader writes it: "150.000" in Spanish, "150,000" in English; cents only when there are. */
export function localAmount(amount: string): string {
  const value = Number(amount);
  return Number.isFinite(value) && Number.isInteger(value)
    ? localInt(value)
    : localDecimalText(amount);
}

/** One price as the reader reads it: "150.000 COP" in Spanish, "150,000 COP" in English. */
export function priceText(p: PlanPrice): string {
  return `${localAmount(p.amount)} ${p.currency}`;
}

/** "150.000 COP o 50 USD al mes", or null while the owner has set no price - a price is never guessed. */
export function priceLine(prices: readonly PlanPrice[]): string | null {
  if (!prices.length) return null;
  return t("profile.membership.plan.price", {
    prices: prices.map(priceText).join(` ${t("profile.membership.plan.or")} `),
  });
}

/** Where a discount comes from, in words: "el cupón BIENVENIDA" or "la fidelidad" (UX-005). */
export function offerSource(offer: Pick<DiscountOffer, "kind" | "code">): string {
  return offer.kind === "coupon"
    ? t("profile.membership.discount.sourceCoupon", { code: offer.code ?? "" })
    : t("profile.membership.discount.sourceLoyalty");
}

/**
 * What ``months`` months come to at the monthly prices, in one currency, as the decimal string the payment form takes:
 * "300000", or "85.00" with cents. Null when the owner offers no price in that currency - an amount is never guessed.
 */
export function suggestedAmount(
  prices: readonly PlanPrice[],
  currency: string,
  months: number,
): string | null {
  const price = prices.find((p) => p.currency === currency.trim().toUpperCase());
  if (!price) return null;
  const total = Math.round(Number(price.amount) * months * 100) / 100;
  if (!Number.isFinite(total) || total <= 0) return null;
  return Number.isInteger(total) ? String(total) : total.toFixed(2);
}
