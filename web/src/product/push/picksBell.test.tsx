/// <reference types="bun" />
/**
 * The sheet of «Avisarme los días con picks» (UX-521), without a browser: one tap when a device of the account receives notices; the
 * browser's question first when none does; where this device cannot, why - and that it waits in «Avisos», only if the account has it -;
 * and the way to take it back once it is on.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { ComponentProps } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale, t } from "@/lib/i18n";
import { isOn, PicksBellView } from "./PicksBell";

afterAll(() => setLocale("es"));

const FACTS: ComponentProps<typeof PicksBellView> = {
  on: false,
  here: "on",
  receives: true,
  inbox: true,
  busy: false,
  note: null,
  quiet: { from: "22:00", to: "07:00" },
  onSave: () => {},
  onRemove: () => {},
};

const draw = (change: Partial<typeof FACTS> = {}) =>
  renderToStaticMarkup(<PicksBellView {...FACTS} {...change} />);
const button = (out: string) =>
  /data-testid="(picks-bell-(?:save|remove))"[^>]*>(?:<svg[^]*?<\/svg>)?([^<]*)</
    .exec(out)
    ?.slice(1);

test("lit for whoever gets the notice: a device that receives or, where this one cannot, «Avisos»", () => {
  const facts = { wanted: true, here: "off", receives: false, inbox: true } as const;
  expect(isOn({ ...facts, receives: true })).toBe(true);
  expect(isOn({ ...facts, receives: true, wanted: false })).toBe(false); // they left it
  expect(isOn(facts)).toBe(false); // this one can and does not yet: the bell offers it
  expect(isOn({ ...facts, here: null })).toBe(false);
  expect(isOn({ ...facts, here: "needs_install" })).toBe(true);
  expect(isOn({ ...facts, here: "denied", inbox: false })).toBe(false);
});

describe("the sheet of the days with picks", () => {
  test("a device receives: one tap, and the hours in which nothing arrives", () => {
    const out = draw();
    expect(button(out)).toEqual(["picks-bell-save", "Avisarme"]);
    expect(out).toContain("Nunca de 22:00 a 07:00.");
    expect(draw({ quiet: null })).not.toContain("Nunca"); // no quiet hours: there is nothing to say of them
    expect(out).not.toContain(t("push.bell.elsewhere"));
    expect(draw({ here: "off" })).toContain(t("push.bell.elsewhere"));
  });

  test("none receives and this one can: the notices are turned on in the same tap", () => {
    const out = draw({ here: "off", receives: false });
    expect(out).toContain(t("push.bell.needsDevice"));
    expect(button(out)).toEqual(["picks-bell-save", "Activar avisos y guardar"]);
    const unknown = draw({ here: null, receives: false });
    expect(
      /data-testid="picks-bell-save"[^>]*disabled/.test(unknown) ||
        /disabled=""[^>]*data-testid="picks-bell-save"/.test(unknown),
    ).toBe(true);
  });

  test.each(["denied", "unsupported", "needs_install"] as const)(
    "this one cannot (%s): it says why, and it waits in «Avisos» if the account has it",
    (here) => {
      const out = draw({ here, receives: false });
      expect(out).toContain('data-testid="picks-bell-cannot"');
      expect(out).toContain(t("push.picks.inbox"));
      expect(button(out)).toEqual(["picks-bell-save", "Avisarme"]);
      const nowhere = draw({ here, receives: false, inbox: false });
      expect(nowhere).not.toContain(t("push.picks.inbox"));
      expect(button(nowhere)).toBeUndefined();
      expect(out.includes('data-testid="install-guide"')).toBe(here === "needs_install");
    },
  );

  test("on: only the way to take it back, also where nothing would arrive any more", () => {
    expect(button(draw({ on: true }))).toEqual(["picks-bell-remove", "Quitar aviso"]);
    const gone = draw({ on: true, here: "denied", receives: false, inbox: false });
    expect(button(gone)).toEqual(["picks-bell-remove", "Quitar aviso"]);
  });

  test("a failure is said, and in English too", () => {
    expect(draw({ note: "No se pudo." })).toContain('role="alert"');
    setLocale("en");
    expect(button(draw())).toEqual(["picks-bell-save", "Notify me"]);
    setLocale("es");
  });
});
