/// <reference types="bun" />
/**
 * Changing a reader's address from their file (UX-544): what the block says of each request, and a form that does not let the owner
 * send it without saying why, how he checked who it is and who he is himself.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { CustomerEmailChange } from "@/lib/api/v1/types_customers";
import { setLocale } from "@/lib/i18n";
import { ChangeEmailForm, changeSaid } from "./ChangeEmail";
import { actionLabel, detailText } from "./auditDetail";

const AT = "2026-12-27T20:05:00Z";
const asked = (over: Partial<CustomerEmailChange>): CustomerEmailChange => ({
  state: "pending",
  asked_at: AT,
  ended_at: null,
  address: "nuevo@example.org",
  expires_at: null,
  delivery: "queued",
  ...over,
});
const ended = (state: CustomerEmailChange["state"]) =>
  changeSaid(asked({ state, ended_at: AT, address: null, delivery: null }));

describe("what the reader's file says of a change of address", () => {
  test("while nobody has confirmed it: where its e-mail is, and until when it can be confirmed", async () => {
    await setLocale("es");
    expect(changeSaid(asked({}))).toEqual({ text: "El enlace está por salir.", tone: "plain" });
    const sent = changeSaid(asked({ delivery: "sent", expires_at: AT }));
    expect(sent?.tone).toBe("plain");
    expect(sent?.text).toMatch(/^El enlace ya salió\. Vence el .+\.$/);
    for (const delivery of ["failed", "suppressed", "bounced", "complained"] as const) {
      expect(changeSaid(asked({ delivery, expires_at: AT }))?.tone, delivery).toBe("warning");
    }
  });

  test("how it ended, and what the owner should look at", async () => {
    await setLocale("es");
    expect(ended("changed")?.text).toMatch(/^Su correo cambió el .+\.$/);
    expect(ended("kept")?.text).toContain("No fui yo");
    for (const state of ["changed", "cancelled", "expired"] as const) {
      expect(ended(state)?.tone, state).toBe("plain");
    }
    for (const state of ["kept", "taken"] as const) {
      expect(ended(state)?.tone, state).toBe("warning");
    }
    for (const locale of ["es", "en"] as const) {
      await setLocale(locale);
      for (const state of ["changed", "kept", "cancelled", "taken", "expired"] as const) {
        const text = ended(state)?.text ?? "";
        expect(text, `${locale} ${state}`).not.toMatch(/userfile|\{|undefined/);
      }
    }
    await setLocale("es");
  });
});

describe("the form", () => {
  const form = (needsCode: boolean, error: string | null = null) =>
    renderToStaticMarkup(
      <ChangeEmailForm
        email="lector@example.org"
        needsCode={needsCode}
        busy={false}
        error={error}
        onSubmit={() => undefined}
        onCancel={() => undefined}
      />,
    );

  test("asks why, how he checked who it is and his password, and his code only when he uses one", async () => {
    await setLocale("es");
    const plain = form(false);
    for (const id of ["new", "reason", "checked", "password"]) {
      expect(plain, id).toContain(`change-email-${id}`);
    }
    expect(plain).not.toContain("change-email-code");
    expect(form(true)).toContain("change-email-code");
    // nothing written yet: it cannot be sent
    expect(plain).toMatch(/<button[^>]*disabled=""[^>]*data-testid="change-email-send"/);
    expect(form(false, "Ese ya es el correo de la cuenta.")).toContain('role="alert"');
  });
});

describe("the trail", () => {
  test("says what happened in words, with the two addresses as it keeps them", async () => {
    await setLocale("es");
    expect(actionLabel("user.email_changed")).toBe("Correo de la cuenta cambiado");
    expect(actionLabel("user.email_kept")).toContain("No fui yo");
    const said = detailText({
      reason: "Perdió el acceso a su correo",
      checked: "Me dijo el día de su último pago",
      from: "l…r@example.org",
      to: "n…o@example.org",
      grant: 7,
    });
    expect(said).toBe(
      "antes: l…r@example.org · ahora: n…o@example.org · motivo: Perdió el acceso a su correo · cómo lo comprobó: Me dijo el día de su último pago",
    );
  });
});
