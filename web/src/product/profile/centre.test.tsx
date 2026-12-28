/// <reference types="bun" />
/**
 * Perfil (UX-515; plan UX, B1, section 21): its sections in order, the line each says on the index in both languages, the account's
 * state in words, the addresses that lead to each - the old ones too - and the nickname's rule. What each screen holds is checked
 * in the browser (e2e).
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { setLocale } from "@/lib/i18n";
import type { AccountSummary } from "@/lib/api/v1/types_account";
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import {
  ALIAS_MAX,
  BLOCKS,
  HELP,
  PLACES,
  accountState,
  aliasProblem,
  blockOfHash,
  blockSummary,
} from "./centre";

function membership(over: Partial<MembershipSummary> = {}): MembershipSummary {
  return {
    state: "trial",
    ends_at: "2026-11-09T17:00:00Z",
    grace_until: "2026-11-12T17:00:00Z",
    kind: "trial",
    days_left: 14,
    limited: false,
    will_not_renew: false,
    ...over,
  };
}

function summary(over: Partial<AccountSummary> = {}): AccountSummary {
  return {
    account: {
      display_name: "Lectora",
      email: "lectora@example.org",
      created_at: "2026-10-26T15:00:00Z",
      admin: false,
    },
    region: { language: "es", timezone: "America/Bogota" },
    football: { leagues: 8, teams: 1, suggested: true },
    notifications: { email_on: 6, email_total: 6, email_status: "ok", sending: false },
    privacy: { consents_due: [], consents_at: null, open_requests: 0, next_deadline: null },
    security: {
      mfa_enabled: false,
      sessions: 1,
      last_sign_in_at: null,
      password_changed_at: null,
    },
    membership: membership(),
    help: { waiting: 0, answered: 0, whatsapp: false, support: true },
    ...over,
  };
}

const INTERNAL = /ROLE_|\bUSER\b|SUPER_ADMIN|SHADOW|QUALIFIED|shadow|qualified/;

/** The rows of the list: the account and the membership have cards of their own above it. */
const ROWS = [
  "football",
  "houses",
  "notifications",
  "region",
  "wellbeing",
  "privacy",
  HELP,
] as const;

describe("the lines of the index", () => {
  test("the sections in the order a reader looks for them; Ayuda is a page, not one of them (UX-515)", () => {
    expect(BLOCKS).toEqual([
      "account",
      "membership",
      "football",
      "houses",
      "notifications",
      "region",
      "wellbeing",
      "privacy",
    ]);
  });

  test("each row says its line in Spanish, never an internal word", () => {
    setLocale("es");
    const s = summary();
    const lines = Object.fromEntries(ROWS.map((k) => [k, blockSummary(k, s)]));
    expect(lines["football"]).toBe("Las sugeridas para Colombia");
    expect(lines["notifications"]).toBe("En este dispositivo y por correo");
    expect(lines["region"]).toMatch(/^Español · /);
    expect(lines["wellbeing"]).toBe("Ves cuotas, picks y parlays");
    expect(lines["privacy"]).toBe("Lo que aceptaste y lo que guardamos de ti");
    expect(lines["help"]).toBe("Preguntas frecuentes y cómo escribirnos");
    for (const line of Object.values(lines)) expect(line).not.toMatch(INTERNAL);
  });

  test("the lines follow what the reader did", () => {
    setLocale("es");
    const s = summary({
      football: { leagues: 1, teams: 3, suggested: false },
      privacy: {
        consents_due: [],
        consents_at: "2026-10-26T15:00:00Z",
        open_requests: 2,
        next_deadline: "2026-11-10",
      },
      help: { waiting: 1, answered: 0, whatsapp: true, support: true },
    });
    expect(blockSummary("football", s)).toBe("3 equipos · 1 liga");
    expect(blockSummary("privacy", s)).toMatch(/^2 solicitudes en curso: respondemos la primera /);
    expect(blockSummary("help", s)).toBe("1 mensaje espera respuesta");
    expect(
      blockSummary("help", { ...s, help: { ...s.help, waiting: 1, answered: 2 } }),
      "an answer to read comes first",
    ).toBe("2 mensajes con respuesta");
    expect(
      blockSummary("privacy", { ...s, privacy: { ...s.privacy, consents_due: ["terms"] } }),
      "an owed consent comes first",
    ).toBe("Falta tu respuesta en 1 texto");
    expect(
      blockSummary("notifications", {
        ...s,
        notifications: { ...s.notifications, email_status: "bounced" },
      }),
    ).toBe("No te llegan nuestros correos");
    expect(
      blockSummary("football", { ...s, football: { leagues: 0, teams: 0, suggested: false } }),
    ).toBe("Elige los tuyos");
    expect(blockSummary("wellbeing", s, { footballOnly: true, pausedUntil: null })).toBe(
      "Encendido: no ves cuotas, picks ni parlays",
    );
    expect(
      blockSummary("wellbeing", s, { footballOnly: true, pausedUntil: "2026-11-10T15:00:00Z" }),
      "a pause that runs, until when",
    ).toMatch(/^En pausa hasta el /);
  });

  test("in English too", () => {
    setLocale("en");
    const s = summary();
    expect(blockSummary("football", s)).toBe("The ones suggested for Colombia");
    expect(blockSummary("wellbeing", s)).toBe("You see odds, picks and parlays");
    expect(blockSummary("region", s)).toMatch(/^English|^Español/);
    setLocale("es");
  });
});

describe("the account's state in words", () => {
  test("«Activa», «En prueba hasta el …», «Administrador» - never a role's code", () => {
    setLocale("es");
    expect(accountState(true, null)).toBe("Administrador");
    expect(accountState(false, null)).toBe("Activa");
    expect(accountState(false, membership({ state: "none", ends_at: null }))).toBe("Activa");
    // registered and still without its first month: it said «Activa» (UX-515)
    expect(accountState(false, membership({ state: "none", ends_at: null, limited: true }))).toBe(
      "Sin activar",
    );
    expect(accountState(false, membership())).toMatch(/^En prueba hasta el /);
    expect(accountState(false, membership({ state: "active", kind: "paid" }))).toMatch(
      /^Activa hasta el /,
    );
    expect(accountState(false, membership({ state: "expiring", kind: "trial" }))).toMatch(
      /^Tu prueba termina el /,
    );
    expect(accountState(false, membership({ state: "expiring", kind: "paid" }))).toMatch(
      /^Termina el /,
    );
    expect(accountState(false, membership({ state: "grace", kind: "paid" }))).toMatch(
      /^Terminó: entras hasta el /,
    );
    expect(accountState(false, membership({ state: "expired" }))).toBe("Membresía terminada");
    expect(accountState(false, membership({ state: "suspended" }))).toBe("Suspendida");
  });
});

describe("the addresses that lead to a block", () => {
  test("a block's name, and the old addresses of what it holds", () => {
    expect(blockOfHash("#privacy")).toBe("privacy");
    expect(blockOfHash("#football")).toBe("football");
    expect(blockOfHash("#membership")).toBe("membership");
    expect(blockOfHash("notifications")).toBe("notifications");
    expect(blockOfHash("#language")).toBe("region");
    expect(blockOfHash("#timezone")).toBe("region");
    expect(blockOfHash("#wellbeing")).toBe("wellbeing");
    // «Seguridad» is part of the account: its address, and those of what it held, still arrive (the e-mails write them)
    for (const old of ["#security", "#sessions", "#mfa", "#password"])
      expect(blockOfHash(old), old).toBe("account");
    expect(blockOfHash("")).toBeNull();
    expect(blockOfHash("#nothing")).toBeNull();
  });

  test("each place inside a block is on its screen, so the address reaches it (UX-461)", () => {
    const screens = { account: "AccountPanel.tsx", region: "RegionPanel.tsx" } as const;
    for (const [id, block] of Object.entries(PLACES)) {
      const screen = readFileSync(
        join(import.meta.dir, screens[block as keyof typeof screens]),
        "utf8",
      );
      expect(screen, id).toMatch(new RegExp(`<(Group|div)\\s+id="${id}"`));
    }
  });
});

describe("the nickname", () => {
  test("never empty, never longer than 80 characters", () => {
    expect(aliasProblem("Lectora")).toBeNull();
    expect(aliasProblem("   ")).toBe("empty");
    expect(aliasProblem("")).toBe("empty");
    expect(aliasProblem("x".repeat(ALIAS_MAX))).toBeNull();
    expect(aliasProblem("x".repeat(ALIAS_MAX + 1))).toBe("long");
    expect(aliasProblem(`  ${"x".repeat(ALIAS_MAX)}  `), "spaces around do not count").toBeNull();
  });
});
