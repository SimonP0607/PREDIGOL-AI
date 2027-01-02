/// <reference types="bun" />
/**
 * The reader's «ya pagué» (UX-091): what the form sends, when the page shows the owner's data and when it shows nothing,
 * the wait while the owner verifies, and what a refusal or an annulment says. Nothing is shown that the server did not send.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { MyMembership } from "@/lib/api/v1/types_membership";
import type { MyPaymentRequests, PaymentRequestView } from "@/lib/api/v1/types_payment_requests";
import { setLocale, t } from "@/lib/i18n";
import { ReportContext } from "@/product/support/report";
import { MembershipView } from "./MembershipCard";
import { PAYMENT_REQUEST_KEY, PaymentRequestBody } from "./PaymentRequestPanel";
import {
  amountOf,
  bogotaDay,
  emptyForm,
  lastOutcome,
  mayPay,
  methodsOf,
  problems,
  toBody,
  type PayForm,
} from "./paymentRequest";

afterAll(() => setLocale("es"));

const NOW = new Date("2026-11-10T15:00:00Z");

function request(extra: Partial<PaymentRequestView> = {}): PaymentRequestView {
  return {
    id: 7,
    status: "submitted",
    expected_amount: "150000.00",
    currency: "COP",
    discount_percent: null,
    declared_amount: "150000.00",
    declared_paid_on: "2026-11-10",
    method: "nequi",
    reference_last4: "4567",
    payer_name: null,
    note: null,
    terms_version: "2026-11-10",
    accepted_at: "2026-11-10T15:00:00Z",
    created_at: "2026-11-10T15:00:00Z",
    decided_at: null,
    decision_code: null,
    decision_note: null,
    due_on: "2026-11-11",
    due_at: "2026-11-12T05:00:00Z",
    annulled: false,
    ...extra,
  };
}

function view(extra: Partial<MyPaymentRequests> = {}): MyPaymentRequests {
  return {
    available: true,
    locks: [],
    pay: { holder: "Titular de Prueba", breb_key: "@predigol-prueba", has_qr: true },
    price: { currency: "COP", amount: "150000", expected: "150000", discount_percent: null },
    terms: { version: "2026-11-10", sha256: "a".repeat(64), draft: false },
    whatsapp: "573016355952",
    open: null,
    requests: [],
    ...extra,
  };
}

async function routed(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

describe("what the form sends", () => {
  test("the amount as typed becomes a decimal string", () => {
    expect(amountOf("150000")).toBe("150000");
    expect(amountOf("150.000")).toBe("150000");
    expect(amountOf("$ 150.000,50")).toBe("150000.50");
    expect(amountOf("150,000")).toBe("150000");
    expect(amountOf("150000,5")).toBe("150000.5");
    for (const bad of ["", "0", "abc", "-5", "1.2.3"]) expect(amountOf(bad)).toBeNull();
  });

  test("the day is Bogotá's, not the browser's", () => {
    expect(bogotaDay(new Date("2026-11-10T03:30:00Z"))).toBe("2026-11-09");
    expect(bogotaDay(NOW)).toBe("2026-11-10");
    expect(bogotaDay(NOW, 30)).toBe("2026-10-11");
  });

  test("it asks for the amount, a recent day and the terms before sending anything", () => {
    const base: PayForm = { ...emptyForm(view(), NOW), acceptTerms: true };
    // as the step above writes it, which is also what the form reads back
    expect(base.amount).toBe("150.000");
    expect(problems(base, NOW)).toEqual([]);
    expect(problems({ ...base, amount: "" }, NOW)).toEqual(["amount"]);
    expect(problems({ ...base, paidOn: "2026-11-11" }, NOW)).toEqual(["paidOn"]);
    expect(problems({ ...base, paidOn: "2026-09-01" }, NOW)).toEqual(["paidOn"]);
    expect(problems({ ...base, acceptTerms: false }, NOW)).toEqual(["terms"]);
    expect(toBody({ ...base, acceptTerms: false }, "v", NOW)).toBeNull();
  });

  test("the body carries the terms' version and trims what is optional away", () => {
    const form: PayForm = {
      ...emptyForm(view(), NOW),
      acceptTerms: true,
      reference: "  M 1234  ",
      payerName: "   ",
    };
    expect(toBody(form, "2026-11-10", NOW)).toEqual({
      amount: "150000",
      paid_on: "2026-11-10",
      method: "transfer",
      reference: "M 1234",
      payer_name: null,
      note: null,
      accept_terms: true,
      terms_version: "2026-11-10",
    });
  });

  test("with only the QR the method starts at Nequi; without it, Nequi is not among the means (UX-515)", () => {
    const only = view({ pay: { holder: "T", breb_key: null, has_qr: true } });
    expect(emptyForm(only, NOW).method).toBe("nequi");
    expect(methodsOf(only)).toEqual(["nequi", "transfer", "other"]);
    const key = view({ pay: { holder: "T", breb_key: "@llave", has_qr: false } });
    expect(emptyForm(key, NOW).method).toBe("transfer");
    expect(methodsOf(key)).toEqual(["transfer", "other"]);
  });
});

describe("when the page speaks", () => {
  test("a reader without cover, with it ending or in their free days may pay", () => {
    for (const s of ["none", "trial", "expiring", "grace", "expired"]) expect(mayPay(s)).toBe(true);
    for (const s of ["active", "renewed", "suspended"]) expect(mayPay(s)).toBe(false);
  });

  test("in the free days: when the paid month would start; once they end, only how to pay (UX-631)", async () => {
    setLocale("es");
    const of = (state: "trial" | "expiring" | "grace" | "expired", data = view()) =>
      routed(<PaymentRequestBody state={state} trialEnds="2026-11-25T15:00:00Z" data={data} />);
    for (const state of ["trial", "expiring"] as const) {
      const html = await of(state);
      expect(html).toContain(">Activa tu membresía</h2>");
      expect(html).toContain(
        "Si pagas ahora, tu mes empieza el miércoles, 25 de noviembre, cuando acaba tu prueba.",
      );
    }
    for (const state of ["grace", "expired"] as const) {
      const html = await of(state);
      expect(html).toContain(">Activa tu membresía</h2>");
      expect(html).not.toContain("pay-after-trial");
    }
    // while nothing can be paid here, who has free days left is not told so at every visit
    const closed = view({ available: false, locks: ["payment_not_configured"], pay: null });
    expect(await of("trial", closed)).not.toContain("pay-closed");
    expect(await of("expiring", closed)).toContain("pay-closed");
  });

  test("closed: no holder, no key, no QR and no form - only a way to write", async () => {
    setLocale("es");
    const html = await routed(
      <PaymentRequestBody
        state="none"
        data={view({ available: false, locks: ["terms_draft"], pay: null })}
      />,
    );
    expect(html).toContain('data-testid="pay-closed"');
    expect(html).not.toContain("pay-form");
    expect(html).not.toContain("Titular de Prueba");
    expect(html).not.toContain("pay-qr");
    expect(html).toContain("wa.me/573016355952");
  });

  test("closed and with no number to write to: a message from PrediGol itself, never a chat that is not there (UX-515)", async () => {
    setLocale("es");
    const html = await routed(
      <ReportContext.Provider value={{ available: true, open: () => undefined }}>
        <PaymentRequestBody
          state="none"
          data={view({ available: false, locks: ["terms_draft"], pay: null, whatsapp: null })}
        />
      </ReportContext.Provider>,
    );
    expect(html).toContain('data-testid="renew-message"');
    expect(html).not.toContain("WhatsApp");
  });

  test("open: two steps - how to pay and telling us -, and what happens then (sheet U07)", async () => {
    setLocale("es");
    const html = await routed(<PaymentRequestBody state="expiring" data={view()} />);
    expect(html).toContain('data-testid="pay-open"');
    expect(html).toContain(">Renueva tu membresía</h2>");
    expect(html).toContain("Paga con Nequi o con la llave Bre-B");
    expect(html).toContain("Titular de Prueba");
    expect(html).toContain("@predigol-prueba");
    expect(html).toContain('data-testid="pay-qr"');
    expect(html).toContain("/api/v1/me/payment-request/qr");
    expect(html).toContain("150.000 COP");
    expect(html).toContain("Avísanos que pagaste");
    expect(html).toContain("Una persona revisa que el dinero llegó");
    // the form waits behind its button
    expect(html).toContain('data-testid="pay-tell-open"');
    expect(html).not.toContain('data-testid="pay-form"');
  });

  test("the form, once asked for, with the amount already filled", async () => {
    setLocale("es");
    const html = await routed(<PaymentRequestBody state="none" data={view()} formOpen />);
    expect(html).toContain(">Activa tu acceso</h2>");
    expect(html).toContain('data-testid="pay-form"');
    expect(html).toContain('value="150.000"');
    expect(html).not.toContain('data-testid="pay-tell-open"');
  });

  test("with only the key, or only the QR, there is nothing to choose and nothing missing is drawn", async () => {
    setLocale("es");
    const key = await routed(
      <PaymentRequestBody
        state="none"
        data={view({ pay: { holder: "Titular", breb_key: "@llave", has_qr: false } })}
      />,
    );
    expect(key).toContain("Paga con la llave Bre-B");
    expect(key).not.toContain("pay-way");
    expect(key).not.toContain("pay-qr");
    const qr = await routed(
      <PaymentRequestBody
        state="none"
        data={view({ pay: { holder: "Titular", breb_key: null, has_qr: true } })}
      />,
    );
    expect(qr).toContain("Paga con el QR de Nequi");
    expect(qr).toContain('data-testid="pay-qr"');
    expect(qr).not.toContain('data-testid="pay-key"');
  });

  test("its titles go right under the page's own, in every state (UX-470)", async () => {
    setLocale("es");
    const levels = (html: string) => [...html.matchAll(/<h(\d)/g)].map((m) => m[1]);
    const of = (data: MyPaymentRequests) => routed(<PaymentRequestBody state="none" data={data} />);
    expect(levels(await of(view()))).toEqual(["2", "3", "3"]);
    expect(levels(await of(view({ available: false, locks: ["terms_draft"], pay: null })))).toEqual(
      ["2"],
    );
    expect(levels(await of(view({ open: request(), requests: [request()] })))).toEqual(["2"]);
  });

  test("a member with cover running sees nothing to pay", async () => {
    setLocale("es");
    const html = await routed(<PaymentRequestBody state="active" data={view()} />);
    expect(html).toBe("");
  });

  test("waiting: that it is being checked, the day, what was declared and a way to cancel", async () => {
    setLocale("es");
    const html = await routed(
      <PaymentRequestBody state="none" data={view({ open: request(), requests: [request()] })} />,
    );
    expect(html).toContain('data-testid="pay-waiting"');
    expect(html).toContain("Estamos revisando tu pago");
    expect(html).toContain("No pagues otra vez");
    expect(html).toContain("…4567");
    // the day it was paid, as every other date and not as the server writes it (UX-470)
    expect(html).toContain("10 nov 2026");
    expect(html).not.toContain("2026-11-10");
    expect(html).toContain('data-testid="pay-cancel"');
    expect(html).not.toContain("pay-form");
    expect(html).not.toContain("pay-qr");
  });

  test("waiting is shown even if the cover is running (a renewal in verification)", async () => {
    setLocale("es");
    const html = await routed(
      <PaymentRequestBody state="active" data={view({ open: request(), requests: [request()] })} />,
    );
    expect(html).toContain('data-testid="pay-waiting"');
  });

  test("a refusal says why and lets the reader try again", async () => {
    setLocale("es");
    const refused = request({ status: "rejected", decision_code: "not_received" });
    const html = await routed(
      <PaymentRequestBody state="none" data={view({ requests: [refused] })} />,
    );
    expect(html).toContain('data-testid="pay-outcome"');
    expect(html).toContain('data-kind="rejected"');
    expect(html).toContain("todavía no vemos el dinero");
    expect(html).toContain('data-testid="pay-tell-open"');
  });

  test("an annulled approval is told as such", () => {
    const annulled = request({ status: "approved", annulled: true });
    expect(lastOutcome([annulled])).toBe("annulled");
    expect(lastOutcome([request({ status: "approved" })])).toBeNull();
    expect(lastOutcome([])).toBeNull();
  });
});

describe("both languages", () => {
  test("every line exists in Spanish and English", () => {
    const keys = [
      "closedTitle",
      "closedBody",
      "renewTitle",
      "requestTitle",
      "means",
      "step1Both",
      "step1Qr",
      "step1Key",
      "tabQr",
      "tabKey",
      "scan",
      "rowKey",
      "rowHolder",
      "rowValue",
      "step2",
      "step2Help",
      "step2Open",
      "checked",
      "moreFields",
      "copy",
      "copied",
      "qrAlt",
      "saveQr",
      "formTitle",
      "fieldAmount",
      "fieldDate",
      "fieldMethod",
      "fieldReference",
      "referenceHelp",
      "fieldPayer",
      "fieldNote",
      "acceptTerms",
      "submit",
      "waitingTitle",
      "waitingBody",
      "waitingNoRepay",
      "cancel",
      "cancelConfirm",
      "cancelKeep",
      "annulled",
      "whatsapp",
      "whatsappText",
      "methods.nequi",
      "methods.transfer",
      "methods.other",
      "problem.amount",
      "problem.paidOn",
      "problem.terms",
      "reason.not_received",
      "reason.amount_mismatch",
      "reason.duplicate",
      "reason.unreadable",
      "reason.other",
    ];
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const key of keys)
        expect(
          t(`profile.membership.pay.${key}`, { date: "x", percent: 1, days: 1 }),
        ).not.toContain("profile.membership.pay");
    }
    setLocale("en");
    expect(t("profile.membership.pay.waitingTitle")).toBe("We are checking your payment");
  });
});

describe("whom to write to about a payment, once on the page (UX-515)", () => {
  const mine = (state: "active" | "expired"): MyMembership => ({
    membership: {
      state,
      kind: "paid",
      ends_at: "2026-11-13T05:00:00Z",
      grace_until: "2026-11-16T05:00:00Z",
      days_left: 3,
      limited: false,
      will_not_renew: false,
    },
    enforced: true,
    periods: [],
    renew: { whatsapp: "573000000000", email: null },
    plan: { trial_days: 7, prices: [{ currency: "COP", amount: "150000" }] },
    discounts: { offer: null, coupons: [], loyalty: null },
  });
  const page = (state: "active" | "expired", payments: MyPaymentRequests | null) => {
    const qc = new QueryClient();
    if (payments) qc.setQueryData(PAYMENT_REQUEST_KEY, payments);
    return routed(
      <QueryClientProvider client={qc}>
        <MembershipView view={mine(state)} />
      </QueryClientProvider>,
    );
  };
  const times = (html: string) => html.split('data-testid="renew-options"').length - 1;

  test("the card of the closed payments says it, and the foot of the page does not say it again", async () => {
    setLocale("es");
    const closed = view({ available: false, pay: null, price: null });
    const html = await page("expired", closed);
    expect(html).toContain('data-testid="pay-closed"');
    expect(times(html)).toBe(1);
    expect(html).not.toContain("¿Dudas con tu pago?");
  });

  test("where it can be paid, or there is nothing to pay yet, the foot of the page says it", async () => {
    setLocale("es");
    for (const html of [
      await page("expired", view()),
      await page("active", view({ available: false, pay: null, price: null })),
    ]) {
      expect(times(html)).toBe(1);
      expect(html).toContain("¿Dudas con tu pago?");
    }
  });

  test("not until the answer is read: nothing at the foot of the page comes and goes", async () => {
    setLocale("es");
    expect(times(await page("expired", null))).toBe(0);
  });
});
