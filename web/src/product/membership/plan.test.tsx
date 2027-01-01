/// <reference types="bun" />
/**
 * What the membership includes (UX-004, UX-515): the owner's price in each currency, what it opens and that nothing is charged by
 * itself - and no price at all while none is set.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { MembershipPlan as Plan } from "@/lib/api/v1/types_membership";
import { setLocale, t } from "@/lib/i18n";
import { priceLine, priceText } from "./membership";
import { MembershipPlan } from "./MembershipPlan";

afterAll(() => setLocale("es"));

const PLAN: Plan = {
  trial_days: 15,
  prices: [
    { currency: "COP", amount: "150000" },
    { currency: "USD", amount: "50" },
  ],
};

describe("the price in words", () => {
  test("each currency is said in the reader's language", () => {
    setLocale("es");
    expect(priceText(PLAN.prices[0]!)).toBe("150.000 COP");
    expect(priceText({ currency: "USD", amount: "49.9" })).toBe("49,9 USD");
    setLocale("en");
    expect(priceText(PLAN.prices[0]!)).toBe("150,000 COP");
    expect(priceText({ currency: "USD", amount: "49.9" })).toBe("49.9 USD");
  });

  test("both prices on one line, one when only one is set, none when none is", () => {
    setLocale("es");
    expect(priceLine(PLAN.prices)).toBe("150.000 COP o 50 USD al mes");
    expect(priceLine([PLAN.prices[1]!])).toBe("50 USD al mes");
    expect(priceLine([])).toBeNull();
    setLocale("en");
    expect(priceLine(PLAN.prices)).toBe("150,000 COP or 50 USD a month");
  });
});

describe("what it includes", () => {
  test("open for whoever is deciding: eight lines, the price and that nothing is charged by itself", () => {
    setLocale("es");
    const out = renderToStaticMarkup(<MembershipPlan plan={PLAN} />);
    expect(out).toContain("150.000 COP o 50 USD al mes");
    expect(out).toContain('data-testid="membership-includes"');
    expect(out.match(/<li /g)).toHaveLength(8);
    expect(out).not.toContain("<details");
    // one title under the page's own (UX-470)
    expect([...out.matchAll(/<h(\d)/g)].map((m) => m[1])).toEqual(["2"]);
    expect(out).toContain(t("profile.membership.plan.how"));
    expect(out).toContain("Hay días sin picks");
    // who reads it has or had their free days: the plan is what is paid (UX-515)
    expect(out).not.toContain("de prueba");
  });

  test("on request for whoever already pays", () => {
    setLocale("es");
    const out = renderToStaticMarkup(<MembershipPlan plan={PLAN} member />);
    expect(out).toContain("<details");
    expect(out).toContain('data-testid="membership-includes"');
  });

  test("with no price set it shows none", () => {
    setLocale("es");
    const out = renderToStaticMarkup(<MembershipPlan plan={{ trial_days: 15, prices: [] }} />);
    expect(out).not.toContain('data-testid="membership-price"');
    expect(out).toContain('data-testid="membership-includes"');
  });

  test("every line exists in both languages", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const key of ["title", "price", "or", "how", "notBets"])
        expect(t(`profile.membership.plan.${key}`, { prices: "x" })).not.toContain(
          "profile.membership.plan",
        );
      for (const key of [
        "matches",
        "picks",
        "odds",
        "news",
        "myPicks",
        "explain",
        "games",
        "notices",
      ])
        expect(t(`profile.membership.plan.includes.${key}`)).not.toContain("profile.membership");
    }
  });
});
