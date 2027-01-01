/// <reference types="bun" />
/**
 * Plan UX, A8: the membership in the reader's words - the card's sentence and the top notice for each state, with
 * the date in the reader's time zone - and the pages a limited account still opens.
 */
import { afterAll, beforeAll, describe, expect, setSystemTime, test } from "bun:test";
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import {
  bannerText,
  isLimitedPath,
  membershipLine,
  membershipQuiet,
  renewsFrom,
  showsDaysLeft,
  trialUntil,
  wayIn,
  whatsappLink,
} from "./membership";

function m(over: Partial<MembershipSummary>): MembershipSummary {
  return {
    state: "trial",
    ends_at: "2026-11-07T15:00:00Z",
    grace_until: "2026-11-10T15:00:00Z",
    kind: "trial",
    days_left: 13,
    limited: false,
    will_not_renew: false,
    ...over,
  };
}

describe("the membership in words", () => {
  beforeAll(() => {
    setSystemTime(new Date("2026-10-25T15:00:00Z"));
  });
  afterAll(() => {
    setSystemTime();
    setLocale("es");
  });

  test("the welcome says until when the free days go, and only to who is in them (UX-631)", () => {
    setLocale("es");
    setTimeZone("America/Bogota");
    expect(trialUntil(m({}))).toBe("sábado, 7 de noviembre");
    for (const other of [
      m({ kind: "paid", state: "active" }),
      m({ state: "expired", limited: true }),
      m({ state: "none", kind: null, ends_at: null }),
      null,
      undefined,
    ])
      expect(trialUntil(other)).toBeNull();
  });

  test("the card says each state with its date, in the reader's zone", () => {
    setLocale("es");
    setTimeZone("America/Bogota");
    expect(membershipLine(m({}))).toBe("En prueba hasta el sábado, 7 de noviembre.");
    expect(membershipLine(m({ state: "active", kind: "paid" }))).toContain(
      "Activa hasta el sábado, 7 de noviembre",
    );
    expect(membershipLine(m({ state: "expiring", kind: "trial" }))).toContain("Tu prueba termina");
    expect(membershipLine(m({ state: "expiring", kind: "paid" }))).toBe(
      "Termina el sábado, 7 de noviembre.",
    );
    expect(membershipLine(m({ state: "grace", kind: "paid" }))).toBe(
      "Terminó, pero entras hasta el martes, 10 de noviembre.",
    );
    expect(membershipLine(m({ state: "grace" }))).toBe(
      "Tu prueba gratis terminó: entras hasta el martes, 10 de noviembre.",
    );
    expect(membershipLine(m({ state: "renewed", kind: "paid" }))).toContain("Renovada hasta");
    expect(membershipLine(m({ state: "expired", kind: "paid" }))).toBe(
      "Tu membresía terminó. Lo que guardaste sigue aquí.",
    );
    expect(membershipLine(m({ state: "expired" }))).toBe(
      "Tu prueba gratis terminó. Lo que guardaste sigue aquí.",
    );
    expect(membershipLine(m({ state: "suspended" }))).toContain("suspendida");
    expect(membershipLine(m({ state: "none", ends_at: null }))).toBe("Falta activar tu acceso.");
    // a year paid at once ends far from today: its year is said (UX-503)
    expect(
      membershipLine(m({ state: "active", kind: "paid", ends_at: "2027-10-25T15:00:00Z" })),
    ).toContain("Activa hasta el lunes, 25 de octubre de 2027");
    setLocale("en");
    expect(membershipLine(m({}))).toBe("On trial until Saturday 7 November.");
  });

  test("the top notice: from the warning, the eve, the grace, and the limit - nothing while it runs", () => {
    setLocale("es");
    for (const state of ["trial", "active", "renewed", "none"] as const) {
      expect(bannerText(m({ state })), state).toBeNull();
    }
    expect(bannerText(m({ state: "expiring", kind: "trial", days_left: 3 }))).toContain(
      "Tu prueba termina",
    );
    expect(bannerText(m({ state: "expiring", kind: "paid", days_left: 1 }))).toBe(
      "Tu membresía termina mañana.",
    );
    const paid = { kind: "paid" } as const;
    expect(bannerText(m({ ...paid, state: "grace" }))).toBe(
      "Tu membresía terminó: entras hasta el martes, 10 de noviembre.",
    );
    expect(bannerText(m({ ...paid, state: "expired", limited: true }))).toContain("Renuévala");
    expect(bannerText(m({ ...paid, state: "expired", limited: false }))).not.toContain("Renuévala");
    expect(bannerText(m({ state: "suspended", limited: true }))).toContain("suspendida");
    // an account without a period, while the membership is enforced, waits for its first one and says so
    expect(bannerText(m({ state: "none", ends_at: null, limited: true }))).toContain(
      "Falta activar tu acceso",
    );
    setLocale("en");
    expect(bannerText(m({ state: "none", ends_at: null, limited: true }))).toContain(
      "Your access is not active yet",
    );
    setLocale("es");
  });

  test("free days that end are said as what they were: nobody «renews» what they never paid (UX-631)", () => {
    setLocale("es");
    const words = (["expiring", "grace", "expired"] as const).flatMap((state) => {
      const trial = m({ state, limited: state === "expired" });
      expect([state, wayIn(trial)]).toEqual([state, "start"]);
      expect([state, wayIn({ ...trial, kind: "paid" })]).toEqual([state, "renew"]);
      return [bannerText(trial), membershipLine(trial)];
    });
    expect(words).toContain("Tu prueba gratis terminó: entras hasta el martes, 10 de noviembre.");
    expect(words).toContain("Tu prueba gratis terminó. Paga tu primer mes y vuelves a ver todo.");
    for (const text of words) expect(text).not.toMatch(/renov|renuév|tu membresía/i);
    expect(wayIn(m({ state: "none", kind: null }))).toBe("start");
  });

  test("days left are said only while the cover runs", () => {
    expect(showsDaysLeft(m({}))).toBe(true);
    expect(showsDaysLeft(m({ state: "grace", days_left: 0 }))).toBe(false);
    expect(showsDaysLeft(m({ state: "none", ends_at: null, days_left: null }))).toBe(false);
  });

  test("from when it can be renewed: the server's days of notice before the end, while it runs", () => {
    expect(renewsFrom(m({ state: "active", kind: "paid" }))?.slice(0, 10)).toBe("2026-10-31");
    // the free days are paid whenever their reader likes (UX-631)
    for (const state of [
      "trial",
      "expiring",
      "grace",
      "expired",
      "renewed",
      "suspended",
      "none",
    ] as const)
      expect(renewsFrom(m({ state })), state).toBeNull();
    expect(renewsFrom(m({ state: "active", ends_at: null }))).toBeNull();
  });

  test("quiet: nothing to do now; the rest asks for something", () => {
    for (const state of ["trial", "active", "renewed"] as const)
      expect(membershipQuiet(m({ state })), state).toBe(true);
    for (const state of ["expiring", "grace", "expired", "suspended"] as const)
      expect(membershipQuiet(m({ state })), state).toBe(false);
    // without a period: quiet while the owner asks for none, not when it limits the account
    expect(membershipQuiet(m({ state: "none", limited: false }))).toBe(true);
    expect(membershipQuiet(m({ state: "none", limited: true }))).toBe(false);
  });

  test("a WhatsApp chat with the number and a first line", () => {
    expect(whatsappLink("+57 300 123 4567", "Hola, quiero renovar")).toBe(
      "https://wa.me/573001234567?text=Hola%2C%20quiero%20renovar",
    );
  });
});

describe("what a limited account still opens", () => {
  test("its profile, its saved picks, the help and the legal texts - nothing else of the product", () => {
    for (const path of ["/profile", "/my-picks/", "/help", "/help/glossary", "/legal/terms"]) {
      expect(isLimitedPath(path), path).toBe(true);
    }
    for (const path of [
      "/",
      "/home",
      "/picks",
      "/matches/10",
      "/parlays",
      "/odds",
      "/live",
      "/profiles",
    ]) {
      expect(isLimitedPath(path), path).toBe(false);
    }
  });
});
