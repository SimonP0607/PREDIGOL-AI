/// <reference types="bun" />
import { afterAll, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { setLocale } from "@/lib/i18n";
import en from "@/locales/en/admin.json";
import es from "@/locales/es/admin.json";
import { actionLabel, detailRows, detailText, deviceOf } from "./auditDetail";

describe("audit detail", () => {
  afterAll(() => setLocale("es"));

  test("keys and known values in Spanish; a change reads before -> after", () => {
    setLocale("es");
    expect(detailText({ fields: ["language", "timezone"] })).toBe("campos: idioma, zona horaria");
    expect(detailText({ to: "USER", from: "SUPER_ADMIN" })).toBe(
      "antes: administrador · ahora: lector",
    );
    expect(detailText({ reason: "unknown_email" })).toBe("motivo: ese correo no tiene cuenta");
  });

  test("a payment in words: what was asked, what the reader says and why it was not approved", () => {
    setLocale("es");
    expect(actionLabel("membership.payment_requested")).toBe("Un lector avisó de su pago");
    expect(
      detailText({
        request_id: 7,
        method: "nequi",
        declared: "149000.00",
        expected: "150000.00",
        reference_seen: 0,
        terms_version: "v3",
      }),
    ).toBe("dice que pagó: 149.000 · valor de la membresía: 150.000");
    expect(detailText({ reference_seen: 2 })).toBe("otros avisos con esa referencia: 2");
    // an account that is deleted: what went with it, and not what it never had
    expect(detailText({ picks: 0, parlays: 0, sessions: 1, tickets_closed: 2 })).toBe(
      "sesiones: 1 · mensajes cerrados: 2",
    );
    expect(detailText({ left: 0 })).toBe("quedan: 0");
    expect(detailText({ request_id: 7, code: "amount_mismatch" })).toBe(
      "motivo: el valor no coincide",
    );
  });

  test("an action by its name, never by its code", () => {
    setLocale("es");
    expect(actionLabel("admin.write")).toBe("Cambio desde la consola");
    expect(actionLabel("user.role_changed")).toBe("Cambio de permisos");
  });

  test("a sign-in names its device apart; what the machine wrote for itself waits inside the row", () => {
    setLocale("es");
    const ua =
      "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1";
    const signIn = { user_agent: ua, second_factor: true };
    expect(deviceOf(signIn)).toBe("Safari en iPhone");
    expect(deviceOf({})).toBeNull();
    expect(detailText(signIn)).toBe("verificación en dos pasos: sí");
    expect(detailText({ method: "POST", path: "/api/v1/admin/users", status: 201 })).toBe("");
    expect(detailRows({ method: "POST", path: "/api/v1/admin/users", status: 201 })).toEqual([
      ["método", "POST"],
      ["página", "/api/v1/admin/users"],
      ["resultado", "201"],
    ]);
  });

  test("English, and unknown keys or values shown as they came", () => {
    setLocale("en");
    expect(detailText({ to: "disabled", from: "active" })).toBe("from: active · to: disabled");
    expect(detailText({ something_new: "odd_value", n: 3 })).toBe(
      "something_new: odd_value · n: 3",
    );
  });
});

describe("the actions of the trail", () => {
  const BACKEND = join(import.meta.dir, "..", "..", "..", "backend", "src", "fbi");

  /**
   * What the API writes: record_event(conn, "user.created", …) and, for memberships, coupons and payments, _audit(conn, "coupon_created", …)
   * or the payments' own _log(conn, "payment_requested", …).
   */
  function written(): Set<string> {
    const out = new Set<string>();
    for (const file of readdirSync(BACKEND, { recursive: true, encoding: "utf8" })) {
      if (!file.endsWith(".py")) continue;
      const src = readFileSync(join(BACKEND, file), "utf8");
      for (const m of src.matchAll(/record_event\(\s*\w+,\s*"([a-z_]+\.[a-z_]+)"/g)) out.add(m[1]!);
      if (!src.includes('f"membership.{action}"') && !src.includes("membership._audit(")) continue;
      for (const m of src.matchAll(/_(?:audit|log)\(\s*\w+,\s*"([a-z_]+)"/g))
        out.add(`membership.${m[1]}`);
    }
    return out;
  }

  test("each one the API writes has its name, in both languages", () => {
    const actions = [...written()];
    expect(actions).toContain("user.role_changed");
    expect(actions).toContain("membership.coupon_created");
    expect(actions).toContain("membership.payment_request_approved");
    expect(actions).toContain("membership.period_annulled");
    for (const names of [es.audit.actions, en.audit.actions] as Array<Record<string, string>>) {
      expect(actions.filter((a) => !names[a.replace(/\./g, "_")])).toEqual([]);
    }
  });
});
