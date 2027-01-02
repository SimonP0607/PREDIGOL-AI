/// <reference types="bun" />
/**
 * The notices' pieces a reader sees (plan UX, B7; sections 34 and 35; UX-594), without a browser: when the offer may come (never
 * on opening - only after a moment -, never twice a visit, never over another card, never again for 30 days after «Ahora no»); the offer's
 * card says what would arrive, with «Ahora no» beside «Sí, avísame», on an iPhone in Safari shows how to install PrediGol instead and where
 * they were blocked how to allow them; the bell rings only for a match that starts within 7 days; the profile's block shows this browser's state,
 * how much and what they are told, the hours in which nothing arrives and the devices with «este dispositivo» and «Quitar»; and the owner's
 * card counts devices and notices, never who.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale, t } from "@/lib/i18n";
import type { PushOverview, PushState } from "@/lib/api/v1/types_push";
import type { DeviceStatus } from "@/lib/push";
import { setTimeZone } from "@/lib/time";
import { PushView } from "@/admin/PushCard";
import { renderPage } from "@/product/match/phaseFixtures";
import { PushSectionView } from "@/product/profile/PushSection";
import { InstallGuide } from "./InstallGuide";
import { PushOfferView, type OfferPhase } from "./PushOffer";
import { IMPORTANT, pushState } from "./pushFixtures";
import {
  LATER_DAYS,
  bellOffered,
  markLater,
  mayOfferPush,
  saidLater,
  type OfferFacts,
  type PushMoment,
} from "./moments";

afterAll(() => setLocale("es"));

const noop = () => {};

const STATE = pushState();

/** The opening tag of the element with this test id. */
function tag(out: string, testId: string): string {
  return new RegExp(`<[a-z]+[^>]*data-testid="${testId}"[^>]*>`).exec(out)?.[0] ?? "";
}

function text(out: string): string {
  return out
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, "&")
    .replace(/\s+/g, " ");
}

const FACTS: OfferFacts = {
  reader: true,
  available: true,
  device: "off",
  hasDevices: false,
  later: false,
  asked: false,
  tour: false,
};

describe("when the offer may come", () => {
  test("after a moment, to a reader whose browser could receive and does not yet", () => {
    expect(mayOfferPush(FACTS)).toBe(true);
  });

  test.each([
    ["the owner", { reader: false }],
    ["notices not available (no key, P12)", { available: false }],
    ["«Ahora no» in the last 30 days", { later: true }],
    ["something already asked in this visit", { asked: true }],
    ["the tour's card up", { tour: true }],
    ["this browser already receives", { device: "on" }],
    ["this browser cannot", { device: "unsupported" }],
    ["this browser still being found out", { device: null }],
  ] as const)("never with %s", (_why, change) => {
    expect(mayOfferPush({ ...FACTS, ...change } as OfferFacts)).toBe(false);
  });

  test("an iPhone in Safari, the install guide; a browser that blocked them, how to allow them (UX-594) - unless another device receives", () => {
    for (const device of ["needs_install", "denied"] as const) {
      expect(mayOfferPush({ ...FACTS, device })).toBe(true);
      expect(mayOfferPush({ ...FACTS, device, hasDevices: true })).toBe(false);
    }
  });

  test("«Ahora no» keeps it away for 30 days on this device, then it may come again", () => {
    const store = new Map<string, string>();
    const fake = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
    };
    const day = new Date("2026-10-27T15:00:00Z");
    expect(saidLater(day, fake)).toBe(false);
    markLater(day, fake);
    expect(saidLater(new Date(day.getTime() + (LATER_DAYS - 1) * 86_400_000), fake)).toBe(true);
    expect(saidLater(new Date(day.getTime() + LATER_DAYS * 86_400_000), fake)).toBe(false);
    expect(saidLater(day, null)).toBe(false);
  });

  test("the bell rings only for a match that starts in the future, within 7 days", () => {
    const now = Date.parse("2026-10-27T15:00:00Z");
    expect(bellOffered("2026-10-27T15:30:00Z", now)).toBe(true);
    expect(bellOffered("2026-11-03T15:00:00Z", now)).toBe(true);
    expect(bellOffered("2026-11-03T15:00:01Z", now)).toBe(false);
    expect(bellOffered("2026-10-27T14:59:00Z", now)).toBe(false);
    expect(bellOffered("not a date", now)).toBe(false);
  });
});

function offer(moment: PushMoment, phase: OfferPhase): string {
  return renderToStaticMarkup(
    <PushOfferView
      moment={moment}
      phase={phase}
      onEnable={noop}
      onFix={noop}
      onLater={noop}
      onClose={noop}
    />,
  );
}

describe("the offer's card", () => {
  test("it says what would arrive, «Ahora no» beside «Sí, avísame»; not modal", () => {
    const out = offer({ reason: "follow", team: "Junior" }, "ask");
    expect(tag(out, "push-offer")).toContain('aria-modal="false"');
    expect(text(out)).toContain("¿Te avisamos de los goles de Junior?");
    expect(text(out)).toContain(
      "Al momento, aunque PrediGol esté cerrada. También de las alineaciones y del resultado.",
    );
    expect(text(out)).toContain("Los cambias cuando quieras en tu perfil.");
    expect(out).toContain('data-testid="push-offer-later"');
    expect(out).toContain('data-testid="push-offer-enable"');
    expect(text(offer({ reason: "save" }, "ask"))).toContain("¿Te avisamos cómo termina tu pick?");
  });

  test("on an iPhone in Safari: how to install PrediGol, no button that cannot work", () => {
    const out = offer({ reason: "save" }, "install");
    expect(out).toContain('data-testid="install-guide"');
    expect(out).not.toContain('data-testid="push-offer-enable"');
    expect(text(out)).toContain(t("push.install.iosStep2"));
  });

  test("where they were blocked: said, with the way to fix it and «Ahora no»; then the steps and a way to close", () => {
    const blocked = offer({ reason: "follow", team: "Junior" }, "blocked");
    expect(text(blocked)).toContain("tiene bloqueados los avisos de PrediGol");
    expect(blocked).toContain('data-testid="push-offer-fix"');
    expect(blocked).toContain('data-testid="push-offer-later"');
    expect(blocked).not.toContain('data-testid="push-offer-enable"');
    const fix = offer({ reason: "follow", team: "Junior" }, "fix");
    expect(fix).toContain('data-testid="notices-steps"');
    expect(fix).toContain('data-testid="push-offer-ok"');
  });

  test("after the browser's answer: done, blocked (and where to allow it) or failed - and a way to close", () => {
    const said = {
      done: "Listo Te avisaremos en este dispositivo.",
      denied:
        "tiene bloqueados los avisos de PrediGol Si cambias de idea, permítelos en los ajustes",
      failed: "No pudimos activar los avisos Inténtalo desde tu perfil, en «Avisos y correos».",
    };
    for (const phase of ["done", "denied", "failed"] as const) {
      const out = offer({ reason: "save" }, phase);
      expect(text(out)).toContain(said[phase]);
      expect(text(out)).not.toContain("¿Te avisamos"); // answered: it is not asked again
      expect(out).toContain('data-testid="push-offer-ok"');
    }
  });

  test("done after following a team: when it plays, if the page knows it (UX-594)", () => {
    setTimeZone("America/Bogota");
    const next = new Date(Date.now() + 86_400_000).toISOString();
    const out = text(offer({ reason: "follow", team: "Junior", next }, "done"));
    expect(out).toMatch(/El próximo partido de Junior es mañana a las? \S+\. Te avisamos\./);
    expect(text(offer({ reason: "follow", team: "Junior", next: null }, "done"))).toContain(
      t("push.offer.doneBody"),
    );
    setTimeZone("UTC");
  });

  test("in English too", () => {
    setLocale("en");
    const out = offer({ reason: "follow", team: "Junior" }, "ask");
    expect(text(out)).toContain("Not now");
    expect(text(out)).not.toMatch(/push\.|avis/);
    setLocale("es");
  });
});

describe("the guided install", () => {
  test("an iPhone: the three steps and the iOS version; anywhere else: the basic steps", () => {
    const ios = renderToStaticMarkup(<InstallGuide platform="ios" />);
    expect(text(ios)).toContain(t("push.install.iosStep1"));
    expect(text(ios)).toContain(t("push.install.iosStep3Notices"));
    expect(text(ios)).toContain(t("push.install.iosVersion"));
    const android = renderToStaticMarkup(<InstallGuide platform="android" />);
    expect(text(android)).toContain(t("nav.install.android"));
    expect(android).not.toContain('data-testid="install-prompt"');
  });
});

function section(
  here: DeviceStatus | null,
  state: PushState = STATE,
  {
    hereId = null,
    me = { id: 1, role: "USER" },
    noTeams = false,
  }: { hereId?: number | null; me?: object; noTeams?: boolean } = {},
) {
  return renderPage(
    <PushSectionView
      state={state}
      here={here}
      hereId={hereId}
      system="windows"
      busy={null}
      failure={null}
      noTeams={noTeams}
      onEnable={noop}
      onDisable={noop}
      onLevel={noop}
      onRow={noop}
      onQuiet={() => Promise.resolve()}
      onRemove={noop}
      onTest={noop}
      onCheck={noop}
    />,
    (client) => client.setQueryData(["auth", "me"], me),
  );
}

/** The rows of «what», with whether each is on. */
const rowsOf = (out: string) =>
  Object.fromEntries(
    [...out.matchAll(/data-testid="push-row-([a-z_]+)"[^]*?aria-checked="(true|false)"/g)].map(
      ([, key, on]) => [key, on === "true"],
    ),
  );

describe("the profile's block", () => {
  test("this browser's state, with the action that fits it", async () => {
    const off = await section("off");
    expect(text(off)).toContain("Este computador no recibe avisos.");
    expect(off).toContain('data-testid="push-enable"');
    expect(off).not.toContain('data-testid="push-test"');
    const on = await section("on", STATE, { hereId: 41 });
    expect(text(on)).toContain("Este computador recibe avisos El último, ");
    expect(on).toContain('data-testid="push-disable"');
    expect(on).toContain('data-testid="push-test"');
    expect(text(await section("on", STATE, { hereId: 7 }))).toContain(
      "Todavía no ha llegado ninguno.",
    );
    const denied = await section("denied");
    expect(text(denied)).toContain("Este computador tiene bloqueados los avisos de PrediGol.");
    expect(denied).toContain('data-testid="push-fix"');
    expect(denied).not.toContain('data-testid="push-enable"');
    expect(await section("needs_install")).toContain('data-testid="install-guide"');
    expect(text(await section("unsupported"))).toContain(t("push.profile.status.unsupported"));
  });

  test("«Lo importante»: what it is in a sentence and only its rows, all on", async () => {
    const out = await section("on");
    expect(text(out)).toContain(
      "Goles, alineaciones y final de tus equipos; lo que guardas; los picks del día y tu cuenta.",
    );
    expect(rowsOf(out)).toEqual({
      before: true,
      during: true,
      after: true,
      saved_goals: true,
      result: true,
      picks: true,
      pools: true,
      challenge: false,
      digest: false,
      account: true,
    });
  });

  test("«Todo» and «Elijo yo» have the rows of what is beyond it too", async () => {
    const all = Object.fromEntries(
      Object.keys(IMPORTANT).map((c) => [c, true]),
    ) as typeof IMPORTANT;
    const out = rowsOf(await section("on", pushState({ level: "all", categories: all })));
    expect(Object.keys(out)).toHaveLength(12);
    expect(Object.values(out).every(Boolean)).toBe(true);
    const mine = rowsOf(
      await section(
        "on",
        pushState({ level: "mine", categories: { ...IMPORTANT, goals: false, half: true } }),
      ),
    );
    expect([mine["during"], mine["more"], mine["story"]]).toEqual([false, false, false]);
  });

  test("for who chose to see no picks nothing here speaks of one", async () => {
    const out = await section("on", STATE, {
      me: { id: 1, role: "USER", wellbeing: { available: true, active: true } },
    });
    expect(Object.keys(rowsOf(out))).toEqual([
      "before",
      "during",
      "after",
      "pools",
      "challenge",
      "digest",
      "account",
    ]);
    expect(text(out)).toContain("Goles, alineaciones y final de tus equipos, y tu cuenta.");
    expect(text(out)).not.toMatch(/pick|parlay/i);
  });

  test("nobody followed: the way to choose their teams, in the place of what would tell nothing", async () => {
    const out = await section("on", pushState({ teams: [] }), { noTeams: true });
    expect(text(out)).toContain("Todavía no sigues a ningún equipo. Elegir mis equipos");
    expect(out).toContain('href="/profile/football"');
    expect(await section("on")).not.toContain('data-testid="push-choose-teams"');
  });

  test("the quiet hours, from the server; and none", async () => {
    expect(text(await section("off"))).toContain("De 22:00 a 07:00");
    const none = text(
      await section("off", pushState({ quiet_start: "00:00", quiet_end: "00:00" })),
    );
    expect(none).toContain("A cualquier hora No hay horas en silencio");
  });

  test("the devices, this one marked, each with «Quitar»; and the way to find out why none arrives", async () => {
    const out = await section("on", STATE, { hereId: 41 });
    expect(out.match(/data-testid="push-device"/g)?.length).toBe(2);
    expect(text(out)).toContain("Chrome en Android");
    expect(text(out)).toContain("Safari en iPhone o iPad");
    expect(text(out)).toContain(t("push.profile.here"));
    expect(text(out)).toContain(t("push.profile.never"));
    expect(out.match(/data-testid="push-device-remove"/g)?.length).toBe(2);
    expect(out).toContain('data-testid="push-check"');
    const none = await section("off", pushState({ devices: [] }));
    expect(none).toContain('data-testid="push-no-devices"');
  });
});

describe("the owner's card", () => {
  const overview: PushOverview = {
    available: false,
    readers: 3,
    devices: [
      { family: "chrome", system: "android", devices: 3 },
      { family: "safari", system: "ios", devices: 1 },
    ],
    notices: [
      { category: "result", sent: 12, dropped: 2 },
      { category: "reminder", sent: 4, dropped: 0 },
      { category: "saved_goals", sent: 3, dropped: 1 },
    ],
    gone: 1,
  };

  test("available or not, readers and devices, a week of notices by kind - counts, never who", () => {
    const out = renderToStaticMarkup(<PushView o={overview} />);
    expect(text(out)).toContain(t("admin.product.push.off"));
    const devices = /data-testid="push-devices"[^]*?<\/div>/.exec(out)?.[0] ?? "";
    expect(text(devices)).toContain("4");
    expect(text(out)).toContain(t("admin.product.push.categories.result"));
    expect(text(out)).toContain("Goles de lo que guardan");
    expect(text(out)).toContain("12");
    expect(out).not.toMatch(/@|user_id|endpoint/);
  });
});
