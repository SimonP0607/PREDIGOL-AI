/// <reference types="bun" />
/**
 * «¿No te llegan los avisos?» (UX-594), without a browser: the permission of this browser, how the last one went, whether there is anything
 * to tell, and the quiet hours only while they are on; the test and its question; and, when it did not arrive, what to look at in each
 * system and a person. It says what PrediGol knows: nothing sent yet is not a failure.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { PushCheck, PushSystem } from "@/lib/api/v1/types_push";
import { setLocale } from "@/lib/i18n";
import type { DeviceStatus } from "@/lib/push";
import { setTimeZone } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import { checkRows, NoticesCheckView, type TestPhase } from "./NoticesCheck";

const NOW = Date.parse("2026-12-30T15:00:00-05:00");
const CHECK: PushCheck = {
  devices: 1,
  last_title: "Gol de Junior",
  last_at: "2026-12-29T14:02:00Z",
  last_arrived: true,
  teams: 3,
  teams_muted: 0,
  quiet_now: false,
  quiet_start: "22:00",
  quiet_end: "07:00",
};

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => setTimeZone("UTC"));

const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const rows = (patch: Partial<PushCheck> = {}, here: DeviceStatus | null = "on") =>
  checkRows({ ...CHECK, ...patch }, here, "windows", NOW);
const said = (patch: Partial<PushCheck> = {}, here: DeviceStatus | null = "on") =>
  rows(patch, here).map((r) => [r.key, r.ok, r.title, r.help]);

describe("what PrediGol can see", () => {
  test("everything right: the permission, the last one and the teams; the quiet hours only while they are on", () => {
    expect(said()).toEqual([
      ["permission", true, "PrediGol tiene permiso", "En este computador."],
      ["last", true, "El último salió bien", "Ayer a las 09:02: «Gol de Junior»."],
      ["teams", true, "Sigues a 3 equipos", "Y ninguno está silenciado."],
    ]);
    expect(said({ quiet_now: true }).at(-1)).toEqual([
      "quiet",
      false,
      "Estás en «No molestar»",
      "De 22:00 a 07:00 no llega nada.",
    ]);
  });

  test("what is wrong says so: blocked here, one that could not arrive, teams without notices, nobody followed", () => {
    expect(said({}, "denied")[0]).toEqual([
      "permission",
      false,
      "Este computador tiene bloqueados los avisos de PrediGol.",
      null,
    ]);
    expect(said({ last_arrived: false })[1]?.slice(1, 3)).toEqual([
      false,
      "El último no pudo llegar",
    ]);
    expect(said({ teams: 1, teams_muted: 1 })[2]).toEqual([
      "teams",
      false,
      "Sigues a 1 equipo",
      "Y 1 está silenciado.",
    ]);
    expect(said({ teams: 0 })[2]).toEqual([
      "teams",
      false,
      "No sigues a ningún equipo",
      "Sin equipos no hay goles que contarte.",
    ]);
  });

  test("nothing sent yet is not a failure", () => {
    expect(said({ last_title: null, last_at: null, last_arrived: null })[1]).toEqual([
      "last",
      true,
      "Todavía no te hemos mandado ninguno",
      "Llegan cuando pasa algo de lo tuyo.",
    ]);
  });
});

const draw = (
  phase: TestPhase,
  {
    here = "on",
    system = "windows",
    receives = true,
    patch = {},
  }: {
    here?: DeviceStatus;
    system?: PushSystem;
    receives?: boolean;
    patch?: Partial<PushCheck>;
  } = {},
) =>
  renderPage(
    <NoticesCheckView
      rows={rows(patch, here)}
      here={here}
      system={system}
      phase={phase}
      failure={null}
      receives={receives}
      enabling={false}
      onEnable={() => {}}
      onTest={() => {}}
      onSeen={() => {}}
    />,
  );

describe("the test and what comes after it", () => {
  test("one to send, then whether they saw it, and the end when they did", async () => {
    expect(await draw("ask")).toContain('data-testid="notices-check-test"');
    const sent = await draw("sent");
    expect(words(sent)).toContain("¿Lo viste? Sí No");
    expect(sent).not.toContain('data-testid="notices-check-test"');
    expect(words(await draw("seen"))).toContain(
      "Entonces todo está bien: el próximo te llega igual.",
    );
  });

  test.each([
    ["android", "ahorro de batería"],
    ["ios", "Permitir notificaciones"],
    ["windows", "En el candado junto a la dirección"],
  ] as const)(
    "they did not see it on %s: three steps of that system and a person",
    async (system, step) => {
      const html = await draw("unseen", { system });
      expect(words(html)).toContain(step);
      expect(html.match(/<li class="flex items-start gap-2.5">/g)?.length).toBe(3);
      const write = /<a [^>]*data-testid="notices-check-write"[^>]*>/.exec(html)?.[0];
      expect(write).toContain('href="/help"');
    },
  );

  test("blocked: the steps at once, and not twice", async () => {
    for (const phase of ["ask", "unseen"] as const) {
      const html = await draw(phase, { here: "denied" });
      expect(html.match(/data-testid="notices-steps"/g)?.length).toBe(1);
    }
  });

  test("not turned on here: the button that does it; with nowhere to receive, no test is offered", async () => {
    const html = await draw("ask", { here: "off", receives: false });
    expect(html).toContain('data-testid="notices-check-enable"');
    expect(html).not.toContain('data-testid="notices-check-test"');
    expect(await draw("ask", { here: "needs_install", receives: false })).toContain(
      'data-testid="install-guide"',
    );
  });

  test("nobody followed: the way to choose their teams", async () => {
    expect(await draw("ask", { patch: { teams: 0 } })).toContain('href="/profile/football"');
    expect(await draw("ask")).not.toContain('href="/profile/football"');
  });
});
