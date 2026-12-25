/// <reference types="bun" />
import { afterAll, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { setLocale } from "@/lib/i18n";
import en from "@/locales/en/admin.json";
import es from "@/locales/es/admin.json";
import { actionLabel, detailText } from "./auditDetail";

describe("audit detail", () => {
  afterAll(() => setLocale("es"));

  test("keys and known values in Spanish; a change reads before -> after", () => {
    setLocale("es");
    expect(detailText({ fields: ["language", "timezone"] })).toBe("campos: idioma, zona horaria");
    expect(detailText({ to: "USER", from: "SUPER_ADMIN" })).toBe(
      "antes: SUPER_ADMIN · ahora: USER",
    );
    expect(detailText({ reason: "unknown_email" })).toBe("motivo: email desconocido");
  });

  test("an action by its name, never by its code", () => {
    setLocale("es");
    expect(actionLabel("admin.write")).toBe("Acción en la consola de administración");
    expect(actionLabel("user.role_changed")).toBe("Cambio de rol");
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

  /** What the API writes: record_event(conn, "user.created", …) and, for memberships and coupons, _audit(conn, "coupon_created", …). */
  function written(): Set<string> {
    const out = new Set<string>();
    for (const file of readdirSync(BACKEND, { recursive: true, encoding: "utf8" })) {
      if (!file.endsWith(".py")) continue;
      const src = readFileSync(join(BACKEND, file), "utf8");
      for (const m of src.matchAll(/record_event\(\s*\w+,\s*"([a-z_]+\.[a-z_]+)"/g)) out.add(m[1]!);
      if (!src.includes('f"membership.{action}"')) continue;
      for (const m of src.matchAll(/_audit\(\s*\w+,\s*"([a-z_]+)"/g)) out.add(`membership.${m[1]}`);
    }
    return out;
  }

  test("each one the API writes has its name, in both languages", () => {
    const actions = [...written()];
    expect(actions).toContain("user.role_changed");
    expect(actions).toContain("membership.coupon_created");
    for (const names of [es.audit.actions, en.audit.actions] as Array<Record<string, string>>) {
      expect(actions.filter((a) => !names[a.replace(/\./g, "_")])).toEqual([]);
    }
  });
});
