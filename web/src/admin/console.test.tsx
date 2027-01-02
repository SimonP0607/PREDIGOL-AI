/// <reference types="bun" />
/** UX-518: the console says what is going on in words - what waits, how the system is, why an e-mail did not leave, what the bot wrote. */
import { afterEach, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  RouterContextProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import type { ComponentHealth, CompetitionSummary, Overview } from "@/lib/api/v1/types";
import type { AuditEvent } from "@/lib/api/v1/types_auth";
import type { Arrivals } from "@/lib/api/v1/types_customers";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import en from "@/locales/en/admin.json";
import es from "@/locales/es/admin.json";
import { auditText, sectionCodeText, spokenReason } from "@/components/system/sectionCode";
import { failuresOf } from "@/live/AdminLive";
import { byDay } from "./AuditPage";
import { failureText, PREVIEW_TEMPLATES } from "./messages";
import { countriesOf } from "./SettingsPage";
import {
  ArrivalsView,
  firstProblem,
  fullTask,
  newsOf,
  OpeningView,
  SystemLine,
  WaitingView,
  type Task,
} from "./SummaryPage";
import { Banknote } from "lucide-react";
import "./words";

const BACKEND = join(import.meta.dir, "..", "..", "..", "backend");
const router = createRouter({
  routeTree: createRootRoute(),
  history: createMemoryHistory({ initialEntries: ["/admin/overview"] }),
});
const html = (node: ReactNode): string =>
  renderToStaticMarkup(<RouterContextProvider router={router}>{node}</RouterContextProvider>);
const words = (node: ReactNode): string =>
  html(node)
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

afterEach(() => {
  setLocale("es");
  setTimeZone("UTC");
});

const well = (over: Partial<ComponentHealth> = {}): ComponentHealth => ({
  status: "ok",
  detail: "",
  data: {},
  code: "",
  vars: {},
  ...over,
});
const system = (over: Partial<Overview["system"]> = {}): Overview["system"] => ({
  status: "ok",
  checked_at: "2026-12-26T15:00:00Z",
  app: well(),
  database: well(),
  worker: well(),
  football_provider: well(),
  ...over,
});

describe("«Resumen»", () => {
  test("what is down comes before what is only late", () => {
    expect(firstProblem(system())).toBeNull();
    const late = well({ status: "degraded" });
    const down = well({ status: "down" });
    expect(firstProblem(system({ database: late }))?.part).toBe("database");
    expect(firstProblem(system({ database: late, football_provider: down }))?.part).toBe(
      "football_provider",
    );
  });

  test("the system in one line: that everything works, or what does not and why", () => {
    const overview = (s: Overview["system"]): Overview =>
      ({ system: s, freshness: { last_payload_at: new Date().toISOString() } }) as Overview;
    expect(words(<SystemLine overview={overview(system())} />)).toBe(
      "Todo funciona Los datos se actualizaron ahora mismo.",
    );
    const cut = system({
      worker: well({
        status: "degraded",
        code: "worker_last_failed",
        vars: { job: "odds_capture" },
      }),
    });
    expect(words(<SystemLine overview={overview(cut)} />)).toBe(
      "El motor de tareas: hay un problema Falló la última de «Cuotas antes del partido».",
    );
  });

  test("a line for each thing that waits; with none, it says so and draws no zero", () => {
    const task: Task = {
      key: "payments",
      to: "/admin/payments",
      icon: Banknote,
      text: "1 pago por revisar",
      note: "Al aprobarlo se activa la membresía.",
      urgent: true,
    };
    expect(words(<WaitingView tasks={[task]} />)).toBe(
      "Lo que espera por ti 1 pago por revisar Al aprobarlo se activa la membresía.",
    );
    const none = words(<WaitingView tasks={[]} />);
    expect(none).toBe("Lo que espera por ti No tienes nada pendiente.");
    expect(none).not.toMatch(/\d/);
  });

  const arriving = (over: Partial<Arrivals> = {}): Arrivals => ({
    open: true,
    missing: [],
    fits: 72,
    left: 31,
    turned_away: 0,
    day: { opened: 12, confirmed: 9, paid: 0 },
    week: { opened: 48, confirmed: 41, paid: 1 },
    ...over,
  });

  test("who arrives: the week, the last day under each figure and how many still fit (UX-633)", () => {
    expect(words(<ArrivalsView arrivals={arriving()} />)).toBe(
      "Los que llegan Últimos 7 días 48 cuentas nuevas 12 en 24 horas " +
        "41 confirmaron su correo 9 en 24 horas 1 pagó por primera vez 0 en 24 horas " +
        "31 cuentas nuevas caben todavía hoy de 72 en 24 horas",
    );
    const none = { opened: 0, confirmed: 0, paid: 0 };
    // while the registration is closed there is nothing to follow; who came before it closed is still told, without a door to fill
    expect(
      words(<ArrivalsView arrivals={arriving({ open: false, day: none, week: none })} />),
    ).toBe("");
    expect(words(<ArrivalsView arrivals={arriving({ open: false })} />)).not.toContain("caben");
  });

  test("while it is closed, what is left to open it: a line for each thing, and what is done in one", () => {
    const closed = (missing: string[]) =>
      words(<OpeningView arrivals={arriving({ open: false, missing })} />);
    expect(closed(["payment_not_configured", "price_not_set", "switch_off"])).toBe(
      "Para abrir el registro faltan 2 cosas Tus datos de cobro La llave Bre-B o el QR, el titular y el precio. " +
        "Encender el registro Es lo último. Desde ahí caben 72 cuentas nuevas en 24 horas. " +
        "Listo: los correos, los textos legales y la membresía.",
    );
    expect(closed(["switch_off"])).toContain("falta 1 cosa Encender el registro");
    expect(closed(["switch_off"])).toContain(
      "Listo: los correos, los textos legales, la membresía y los datos de cobro.",
    );
    // everything in place, or a reason this page does not know: no empty box
    expect(closed([])).toBe("");
    expect(closed(["something_new"])).toBe("");
  });

  test("the codes that hold it back are the server's own", () => {
    const signup = readFileSync(join(BACKEND, "src/fbi/auth/signup.py"), "utf8");
    const payments = readFileSync(join(BACKEND, "src/fbi/customer/payment_requests.py"), "utf8");
    const own = [signup, payments].flatMap((src) => {
      const from = src.indexOf("def locks()");
      return [
        ...src.slice(from, src.indexOf("\ndef ", from)).matchAll(/append\("([a-z_]+)"\)/g),
      ].map((m) => m[1]!);
    });
    expect(own.length).toBeGreaterThan(5);
    for (const code of own)
      expect([
        code,
        words(<OpeningView arrivals={arriving({ open: false, missing: [code] })} />),
      ]).not.toEqual([code, ""]);
  });

  test("the day's places taken wait for the owner, with how many were left out; before that, no line", () => {
    // other e-mails leave the same day: it may be full with fewer accounts than a whole day holds
    const full = { opened: 36, confirmed: 20, paid: 0 };
    expect(fullTask(arriving())).toEqual([]);
    expect(fullTask(undefined)).toEqual([]);
    expect(fullTask(arriving({ open: false, day: full, left: 0 }))).toEqual([]);
    const told = (turned_away: number) =>
      words(<WaitingView tasks={fullTask(arriving({ day: full, left: 0, turned_away }))} />);
    expect(told(0)).toBe(
      "Lo que espera por ti No caben más cuentas nuevas por hoy Llegaron 36 en 24 horas, el tope",
    );
    expect(told(5)).toContain("Llegaron 36 en 24 horas, el tope · 5 intentos se quedaron fuera");
    expect(told(1)).toContain("1 intento se quedó fuera");
  });

  test("the owner's own way in is not news to him; what he changed, and what the others do, is", () => {
    const e = (action: string, actor_email: string | null): AuditEvent => ({
      id: 1,
      at: "2026-12-26T15:00:00Z",
      action,
      actor_email,
      target_email: null,
      email: null,
      ip: null,
      detail: {},
    });
    const me = "dueno@ejemplo.co";
    const rows = [
      e("login.succeeded", me),
      e("mfa.verified", me),
      e("admin.write", me),
      e("membership.payment_recorded", me),
      e("login.succeeded", "mariana@ejemplo.co"),
      e("user.registered", null),
    ];
    expect(newsOf(rows, me).map((r) => r.action)).toEqual([
      "membership.payment_recorded",
      "login.succeeded",
      "user.registered",
    ]);
  });
});

describe("«Actividad»", () => {
  test("a day at a time, by the days of the reader's own zone", () => {
    const at = (iso: string): AuditEvent =>
      ({ id: 1, at: iso, detail: {} }) as unknown as AuditEvent;
    // 03:30 UTC of the 26th is still the 25th in Bogotá
    const events = [
      at("2026-12-26T14:00:00Z"),
      at("2026-12-26T03:30:00Z"),
      at("2026-12-25T20:00:00Z"),
    ];
    setTimeZone("America/Bogota");
    expect(byDay(events).map((d) => [d.day, d.events.length])).toEqual([
      ["2026-12-26", 1],
      ["2026-12-25", 2],
    ]);
    setTimeZone("UTC");
    expect(byDay(events).map((d) => d.events.length)).toEqual([2, 1]);
  });
});

describe("«Correos»", () => {
  /** Every reason the queue writes (fbi.messaging): the ones that suppress and the ones the e-mail service gives. */
  const REASONS = [
    ["the account was deleted", "La cuenta se borró."],
    ["no address", "La cuenta no tiene correo."],
    ["too late: its moment has passed", "Ya no venía al caso."],
    ["address bounced", "Esa dirección no recibe correos."],
    ["bounced: Permanent/General", "Esa dirección no recibe correos."],
    ["address complained", "El lector los marcó como spam."],
    ["switched off by the reader", "El lector apagó estos correos."],
    ["its link no longer works (used, replaced or the account changed)", "Su enlace ya no servía."],
    [
      "the reader left the weekly summary (marketing_email withdrawn)",
      "El lector se dio de baja del resumen.",
    ],
    ["the weekly summary is switched off (FBI_DIGEST)", "El resumen semanal está apagado."],
    [
      "the server's key is missing: no link can be made",
      "No se pudo hacer el enlace. Avísale a Seguridad.",
    ],
    ["resend 429 daily_quota_exceeded", "Se acabaron los correos del día."],
    [
      "resend unreachable (ConnectTimeout)",
      "El servicio de correo no respondió. Se intenta otra vez.",
    ],
    [
      "resend 503 internal_server_error",
      "El servicio de correo no respondió. Se intenta otra vez.",
    ],
    [
      "resend 401 invalid_api_key",
      "El servicio de correo no nos dejó entrar. Avísale a Seguridad.",
    ],
    ["template: unknown parameter", "No salió por un error."],
  ] as const;
  test("why one did not leave, in words and without the name of the service", () => {
    for (const [reason, said] of REASONS) expect(failureText(reason), reason).toBe(said);
    setLocale("en");
    for (const [reason] of REASONS) expect(failureText(reason)).not.toMatch(/resend|FBI_/i);
  });

  test("every reason the queue can write is one of those", () => {
    const outbox = readFileSync(join(BACKEND, "src/fbi/messaging/outbox.py"), "utf8");
    const block = outbox.slice(
      outbox.indexOf("def suppression("),
      outbox.indexOf("def idempotency_key"),
    );
    const written = [...block.matchAll(/return "([^"]+)"/g)].map((m) => m[1]!);
    expect(written.length).toBeGreaterThan(4);
    for (const reason of written)
      expect(failureText(reason), reason).not.toBe("No salió por un error.");
  });

  test("each template has its name, in both languages", () => {
    for (const names of [es, en].map((c) => c.messages.template as Record<string, string>)) {
      expect(PREVIEW_TEMPLATES.filter((name) => !names[name])).toEqual([]);
      const said = PREVIEW_TEMPLATES.map((name) => names[name]);
      expect(new Set(said).size).toBe(said.length);
    }
  });
});

describe("«Ajustes»", () => {
  test("every kind of message the bot writes has its name, in both languages", () => {
    const service = readFileSync(join(BACKEND, "src/fbi/notify/service.py"), "utf8");
    const list = service.slice(
      service.indexOf("KINDS = ("),
      service.indexOf("@dataclass(frozen=True"),
    );
    const kinds = [...list.matchAll(/"([a-z_]+)"/g)].map((m) => m[1]!);
    expect(kinds).toContain("run_recovered");
    expect(kinds.length).toBeGreaterThan(14);
    for (const names of [es, en].map((c) => c.settings.bot.kinds as Record<string, string>))
      expect(kinds.filter((k) => !names[k])).toEqual([]);
  });

  test("the competitions a country at a time, the international ones at the end, found by either name", () => {
    const c = (name: string, country: string | null, country_code: string | null, tracked = true) =>
      ({ name, country, country_code, is_tracked: tracked, flag_url: null }) as CompetitionSummary;
    const rows = [
      c("UEFA Champions League", "World", null),
      c("Segunda División", "Spain", "ES"),
      c("La Liga", "Spain", "ES"),
      c("Primera A", "Colombia", "CO"),
      c("Una que no seguimos", "Chile", "CL", false),
    ];
    const say = (typed: string) => countriesOf(rows, typed).map((g) => [g.country, ...g.names]);
    expect(say("")).toEqual([
      ["Colombia", "Primera A"],
      ["España", "La Liga", "Segunda División"],
      [null, "UEFA Champions League"],
    ]);
    expect(say("espana")).toEqual([["España", "La Liga", "Segunda División"]]);
    expect(say("primera")).toEqual([["Colombia", "Primera A"]]);
    expect(say("internacional")).toEqual([[null, "UEFA Champions League"]]);
    expect(say("noruega")).toEqual([]);
  });
});

describe("«Estado del sistema»", () => {
  const run = (job_type: string, at: string, error: string | null, status = "partial") => ({
    job_type,
    started_at: at,
    error,
    status,
  });

  test("the same failure of a task is one line, with its last time and how many there were", () => {
    const lines = failuresOf([
      run(
        "prematch_lineups",
        "2026-12-26T09:10:00Z",
        "request cap 3 reached; 41 fixtures not followed",
      ),
      run(
        "prematch_lineups",
        "2026-12-26T10:11:00Z",
        "request cap 3 reached; 39 fixtures not followed",
      ),
      run("odds_capture", "2026-12-26T09:50:00Z", "HTTP 503", "failed"),
      run("odds_capture", "2026-12-26T09:20:00Z", null, "interrupted"),
    ]);
    expect(lines.map(({ last, count }) => [last.job_type, last.status, count])).toEqual([
      ["prematch_lineups", "partial", 2],
      ["odds_capture", "failed", 1],
      ["odds_capture", "interrupted", 1],
    ]);
    expect(lines[0]?.last.error, "the newest one speaks").toContain("39 fixtures");
  });
});

describe("an empty answer, in the console's words", () => {
  test("the API's English reason is kept for whoever reads the console in English", () => {
    const reason = "No data truth audit V2 has run yet (python -m scripts.audit_standings ...).";
    setLocale("es");
    expect(spokenReason(reason)).toBeNull();
    expect(spokenReason("No de-vigged market consensus has been computed.")).toBeNull();
    expect(spokenReason("Todavía no hay partidos de esta liga.")).toBe(
      "Todavía no hay partidos de esta liga.",
    );
    expect(spokenReason(null)).toBeNull();
    // IA-594: the API says it in Spanish too
    expect(spokenReason(reason, "Todavía no se ha hecho la segunda revisión de los datos.")).toBe(
      "Todavía no se ha hecho la segunda revisión de los datos.",
    );
    setLocale("en");
    expect(spokenReason(reason, "Todavía no se ha hecho.")).toBe(reason);
    expect(sectionCodeText("a_code_of_tomorrow")).toBeNull();
    setLocale("es");
  });

  test("what an audit wrote, in the reader's language, or as it was written when it has no Spanish (IA-689)", () => {
    const claim = "3 tracked competitions: our country differs from the provider's";
    const spanish = "Competiciones que seguimos: 3. El país que tenemos no es el que da la fuente.";
    setLocale("es");
    expect(auditText(claim, spanish)).toBe(spanish);
    expect(auditText(claim, null)).toBe(claim);
    expect(auditText(claim, undefined)).toBe(claim);
    setLocale("en");
    expect(auditText(claim, spanish)).toBe(claim);
    setLocale("es");
  });
});
