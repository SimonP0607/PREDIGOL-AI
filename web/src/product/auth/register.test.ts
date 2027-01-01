/// <reference types="bun" />
// UX-631: the registration says how many free days there are, and why its button waits. The page itself runs in e2e/signup.spec.ts.
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale, t } from "@/lib/i18n";
import { whatIsMissing } from "./RegisterPage";

afterEach(() => setLocale("es"));

describe("opening an account", () => {
  test("one or two fields left are said by their name; more, how many; and the boxes after them", () => {
    setLocale("es");
    expect(whatIsMissing(["Nombre", "Celular", "Apodo"], 4)).toBe(
      "Faltan 3 datos por llenar. Faltan 4 casillas por marcar.",
    );
    expect(whatIsMissing(["Celular"], 1)).toBe("Por llenar: Celular. Falta 1 casilla por marcar.");
    expect(whatIsMissing(["Celular", "Apodo"], 0)).toBe("Por llenar: Celular, Apodo.");
    expect(whatIsMissing([], 2)).toBe("Faltan 2 casillas por marcar.");
    setLocale("en");
    expect(whatIsMissing(["Mobile"], 2)).toBe("Left to fill in: Mobile. 2 boxes left to tick.");
  });

  test("the free days are the server's, before registering and after", () => {
    setLocale("es");
    expect(t("auth.signup.subtitle", { count: 15 })).toBe(
      "15 días gratis, sin tarjeta. Te enviamos un enlace para confirmar tu correo.",
    );
    expect(t("auth.signup.sentNext", { count: 15 })).toBe(
      "Al confirmarlo empiezan tus 15 días gratis, con todo abierto.",
    );
  });
});
