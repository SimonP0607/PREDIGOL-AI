/// <reference types="bun" />
// UX-631: the registration says how many free days there are, and why its button waits. The page itself runs in e2e/signup.spec.ts.
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale, t } from "@/lib/i18n";
import { meantAddress } from "./emailTypo";
import { LiveApiError } from "@/lib/api/v1/client";
import { whatIsMissing, whyNot } from "./RegisterPage";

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

  test("an address one letter away from the mailbox it surely is, is asked about", () => {
    for (const [typed, meant] of [
      ["ana@gmial.com", "ana@gmail.com"],
      ["ana@gamil.com", "ana@gmail.com"],
      ["ana@gmail.co", "ana@gmail.com"],
      ["ana@gmail.con", "ana@gmail.com"],
      ["Ana.Rojas@Gmai.com ", "Ana.Rojas@gmail.com"],
      ["ana@hotmial.com", "ana@hotmail.com"],
      ["ana@hotmail.comm", "ana@hotmail.com"],
      ["ana@outlok.com", "ana@outlook.com"],
      ["ana@yaho.com", "ana@yahoo.com"],
      ["ana@iclud.com", "ana@icloud.com"],
    ] as const)
      expect([typed, meantAddress(typed)]).toEqual([typed, meant]);
  });

  test("and never one that is right, that is not finished or that we cannot tell", () => {
    for (const email of [
      "",
      "ana",
      "ana@gmail",
      "ana@gmail.com",
      "ana@mail.com",
      "ana@ymail.com",
      "ana@yahoo.com.co",
      "ana@hotmail.es",
      "ana@outlook.es",
      "ana@predigol.local",
      "ana@unal.edu.co",
      "ana@proton.me",
    ])
      expect([email, meantAddress(email)]).toEqual([email, null]);
  });

  test("a registration sent back says what to do: another nickname, another network, or the server's reason", () => {
    setLocale("es");
    const no = (code: string, details = {}) => new LiveApiError("x", 409, code, null, [], details);
    expect(whyNot(no("display_name_taken"), true)).toBe(
      "Ese apodo quedó en tu primer intento. Elige otro.",
    );
    expect(whyNot(no("display_name_taken"), false)).toBe(t("errors.code.display_name_taken"));
    // whoever reads it may have tried once: many people share an address in a mobile network
    expect(whyNot(no("too_many_attempts", { retry_after: 2401 }), false)).toBe(
      "Desde esta conexión ya hubo varios registros en la última hora. Cambia de red (de datos a wifi, por ejemplo) o vuelve a probar en 40 minutos.",
    );
  });
});
