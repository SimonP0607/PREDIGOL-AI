/// <reference types="bun" />
/**
 * The floating «Mi parlay» button gives way where the page shows the parlay as a panel (sheets C06 and K08, module 5 of the
 * UX plan): from 1280 px on Cuotas, from 1024 px on Picks; a phone and a tablet keep the button and the sheet.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { SlipLeg } from "./model";
import { SlipButton } from "./SlipButton";
import { SlipContext, type PanelFrom, type SlipValue } from "./slipContext";

setLocale("es");

const LEG: SlipLeg = {
  key: "1|1X2|Home|0",
  fixture_id: 1,
  market_key: "1X2",
  selection: "Home",
  line: "0",
  home: "A",
  away: "B",
  kickoff_at: "2026-12-04T20:00:00Z",
  odds: "2.05",
  bookmaker: "Casa Dos",
};

function slip(legs: SlipLeg[], panel: PanelFrom | null): SlipValue {
  return {
    legs,
    has: () => false,
    toggle: () => undefined,
    remove: () => undefined,
    clear: () => undefined,
    load: () => undefined,
    undo: null,
    restore: () => undefined,
    open: false,
    setOpen: () => undefined,
    panel,
    registerPanel: () => () => undefined,
  };
}

const button = (legs: SlipLeg[], panel: PanelFrom | null) =>
  renderToStaticMarkup(
    <SlipContext.Provider value={slip(legs, panel)}>
      <SlipButton />
    </SlipContext.Provider>,
  );

describe("the floating parlay button and the panel", () => {
  test("with no panel on the page the button is always there", () => {
    const html = button([LEG], null);
    expect(html).toContain('data-testid="slip-open"');
    expect(html).not.toContain("lg:hidden");
    expect(html).not.toContain("xl:hidden");
  });

  test("a panel from 1280 px hides it from 1280 px, never below", () => {
    const html = button([LEG], "xl");
    expect(html).toContain("xl:hidden");
    expect(html).not.toContain("lg:hidden");
  });

  test("a panel from 1024 px hides it from 1024 px", () => {
    expect(button([LEG], "lg")).toContain("lg:hidden");
  });

  test("an empty parlay has no button at all", () => {
    expect(button([], "xl")).toBe("");
  });
});
