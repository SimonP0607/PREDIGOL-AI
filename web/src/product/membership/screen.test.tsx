/// <reference types="bun" />
/** The membership's screen as sheet U07 draws it: the gold card in each state, how much has gone by, and what was paid. */
import { afterAll, afterEach, beforeAll, describe, expect, setSystemTime, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { MembershipSummary, MyMembership, MyPeriod } from "@/lib/api/v1/types_membership";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { coverNow, graceDays } from "./cover";
import { PastPayments, StateCard } from "./MembershipCard";

afterEach(() => setLocale("es"));
setTimeZone("America/Bogota");

const NOW = Date.parse("2026-11-10T15:00:00Z");
beforeAll(() => {
  setSystemTime(new Date(NOW));
});
afterAll(() => {
  setSystemTime();
});

const PAID: MyPeriod = {
  kind: "paid",
  starts_at: "2026-10-14T05:00:00Z",
  ends_at: "2026-11-13T05:00:00Z",
  amount: "150000",
  currency: "COP",
  method: "nequi",
  discount_percent: null,
};
const TRIAL: MyPeriod = {
  ...PAID,
  kind: "trial",
  starts_at: "2026-10-07T05:00:00Z",
  ends_at: "2026-10-14T05:00:00Z",
  amount: null,
  currency: null,
  method: null,
};

function summary(o: Partial<MembershipSummary> = {}): MembershipSummary {
  return {
    state: "expiring",
    kind: "paid",
    ends_at: PAID.ends_at,
    grace_until: "2026-11-16T05:00:00Z",
    days_left: 3,
    limited: false,
    will_not_renew: false,
    ...o,
  };
}

function view(m: MembershipSummary, o: Partial<MyMembership> = {}): MyMembership {
  return {
    membership: m,
    enforced: true,
    periods: [PAID, TRIAL],
    renew: { whatsapp: null, email: null },
    plan: { trial_days: 7, prices: [{ currency: "COP", amount: "150000" }] },
    discounts: { offer: null, coupons: [], loyalty: null },
    ...o,
  };
}
const card = (v: MyMembership) => renderToStaticMarkup(<StateCard view={v} now={NOW} />);

describe("how much of the membership has gone by", () => {
  test("from the start of the period that runs to the end of the cover", () => {
    expect(coverNow(summary(), [PAID, TRIAL], NOW)).toEqual({
      from: PAID.starts_at,
      to: PAID.ends_at,
      gone: 91,
    });
    // renewed: the cover goes on to the end of the period already paid
    const next = { ...PAID, starts_at: PAID.ends_at, ends_at: "2026-12-13T05:00:00Z" };
    expect(
      coverNow(summary({ state: "renewed", ends_at: next.ends_at }), [next, PAID], NOW),
    ).toMatchObject({ from: PAID.starts_at, to: next.ends_at, gone: 46 });
  });

  test("nothing to draw once it ended, while suspended, or before the first period", () => {
    for (const state of ["grace", "expired", "suspended", "none"] as const)
      expect(coverNow(summary({ state }), [PAID], NOW)).toBeNull();
    expect(coverNow(summary({ ends_at: null }), [PAID], NOW)).toBeNull();
    expect(coverNow(summary(), [], NOW)).toBeNull();
  });

  test("the days of grace are the server's", () => {
    expect(graceDays(summary())).toBe(3);
    expect(graceDays(summary({ grace_until: null }))).toBeNull();
  });
});

describe("the gold card", () => {
  test("about to end: the state, the date, the days left with the grace, the bar and the month's price", () => {
    setLocale("es");
    const html = card(view(summary()));
    expect(html).toContain("surface-gold");
    expect(html).toContain("Termina pronto");
    expect(html).toContain("Membresía mensual");
    expect(html).toContain("Termina el viernes, 13 de noviembre.");
    expect(html).toContain("Quedan 3 días.");
    expect(html).toContain("Después tienes 3 días más para renovar sin perder el acceso.");
    expect(html).toContain("width:91%");
    expect(html).toContain("14 oct 2026");
    expect(html).toContain("13 nov 2026");
    expect(html).toContain("150.000 COP");
  });

  test("the grace is not promised where an ended membership limits nothing, nor while it is far", () => {
    setLocale("es");
    expect(card(view(summary(), { enforced: false }))).not.toContain("días más");
    expect(card(view(summary({ state: "active", days_left: 21 })))).not.toContain("días más");
  });

  test("while it runs, from when it can be renewed here - not once it is time, nor to who said no (UX-515)", () => {
    setLocale("es");
    const active = summary({ state: "active", days_left: 21 });
    expect(card(view(active))).toContain("Puedes renovarla aquí desde el viernes, 6 de noviembre.");
    expect(card(view(summary()))).not.toContain("membership-renews-from");
    expect(card(view({ ...active, will_not_renew: true }))).not.toContain("membership-renews-from");
  });

  test("with a discount, what the month comes to and why", () => {
    setLocale("es");
    const html = card(
      view(summary(), {
        discounts: {
          offer: {
            kind: "coupon",
            percent: 20,
            code: "BIENVENIDA20",
            prices: [{ currency: "COP", amount: "120000" }],
          },
          coupons: [],
          loyalty: null,
        },
      }),
    );
    expect(html).toContain("120.000 COP");
    expect(html).toContain("con 20\u00a0% de descuento");
    expect(html).not.toContain("150.000 COP");
  });

  test("an account without a period says so, with no bar and no name for what it does not have", () => {
    setLocale("es");
    const html = card(
      view(summary({ state: "none", kind: null, ends_at: null, days_left: null }), { periods: [] }),
    );
    expect(html).toContain("Sin activar");
    expect(html).not.toContain("membership-cover");
    expect(html).not.toContain("Membresía mensual");
  });
});

describe("what was paid before", () => {
  test("each payment with its days, its means and its amount, verified; the trial by its name", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<PastPayments periods={[PAID, TRIAL]} />);
    expect(html).toContain("Tus pagos");
    expect(html).toContain("Nequi · 150.000 COP");
    expect(html.match(/Confirmado/g)).toHaveLength(1);
    expect(html).toContain("Prueba");
    expect(html.match(/<li /g)).toHaveLength(2);
  });

  test("with only a trial there is no payment to speak of", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<PastPayments periods={[TRIAL]} />);
    expect(html).toContain("Historial");
    expect(html).not.toContain("Tus pagos");
    expect(renderToStaticMarkup(<PastPayments periods={[]} />)).toBe("");
  });

  test("in English", () => {
    setLocale("en");
    const html = renderToStaticMarkup(<PastPayments periods={[PAID]} />);
    expect(html).toContain("Your payments");
    expect(html).toContain("Confirmed");
  });
});
