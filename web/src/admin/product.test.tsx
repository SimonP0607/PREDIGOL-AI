/// <reference types="bun" />
/**
 * Plan UX, A6: the console's Product page says whether anything is measured and purged, and shows no global figure
 * below the minimum of readers. The figures themselves are checked in the browser (e2e/analytics.spec.ts).
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { CATALOGS } from "@/lib/i18n/catalogs";
import { EVENTS } from "@/lib/track";
import type { ProductOverview } from "@/lib/api/v1/types_events";
import { Breakdowns, GuidesCard, SwitchState } from "./ProductPage";

const base: ProductOverview = {
  mode: "off",
  purge: "dry",
  min_subjects: 20,
  status: "insufficient_data",
  active_30d: 3,
  active: {},
  usage: [],
  funnel: [],
  devices: {},
  days_active_per_week: null,
  errors_per_active: null,
  dau_mau: null,
  screens: [],
  markets: [],
  leagues: [],
  teams: [],
  unanswered: [],
  guides: [],
  lifecycle: null,
};

describe("the console's Product page", () => {
  test("says the switch and the purge, in the owner's language", () => {
    setLocale("es");
    const off = renderToStaticMarkup(<SwitchState o={base} />);
    expect(off).toContain("Medición apagada");
    expect(off).toContain("en ensayo");
    setLocale("en");
    expect(
      renderToStaticMarkup(<SwitchState o={{ ...base, mode: "on", purge: "on" }} />),
    ).toContain("Measuring on");
    setLocale("es");
  });

  test("what the help could not answer is listed by word, in both languages, with the floor said (AP-H02)", () => {
    const o: ProductOverview = {
      ...base,
      status: "ok",
      unanswered: [{ key: "reembolso", label: null, events_30d: 41, subjects_30d: 26 }],
    };
    setLocale("es");
    const es = renderToStaticMarkup(<Breakdowns o={o} />);
    expect(es).toContain("Lo que la Ayuda no supo responder");
    expect(es).toContain("reembolso");
    expect(es).toContain("nunca se guarda la pregunta entera");
    expect(es).toContain("al menos 20 lectores distintos");
    setLocale("en");
    const en = renderToStaticMarkup(<Breakdowns o={o} />);
    expect(en).toContain("What the Help could not answer");
    expect(en).toContain("at least 20 different readers");
    setLocale("es");
    // an older API without the list: the page still draws, with the empty line
    const { unanswered: _gone, ...older } = o;
    expect(renderToStaticMarkup(<Breakdowns o={older as ProductOverview} />)).toContain(
      "Lo que la Ayuda no supo responder",
    );
  });

  test("what readers look at is listed by group, with its names in both languages and the floor said", () => {
    const o: ProductOverview = {
      ...base,
      status: "ok",
      screens: [{ key: "my_picks", label: null, events_30d: 40, subjects_30d: 22 }],
      markets: [{ key: "BTTS", label: null, events_30d: 31, subjects_30d: 21 }],
      leagues: [{ key: "7", label: "Liga BetPlay", events_30d: 90, subjects_30d: 25 }],
      teams: [],
    };
    setLocale("es");
    const es = renderToStaticMarkup(<Breakdowns o={o} />);
    expect(es).toContain("Mis picks");
    expect(es).toContain("Ambos marcan");
    expect(es).toContain("Liga BetPlay");
    expect(es).toContain("desde 20 lectores");
    expect(es).toContain("Ninguna llega a ese mínimo.");
    setLocale("en");
    const en = renderToStaticMarkup(<Breakdowns o={o} />);
    expect(en).toContain("My picks");
    expect(en).toContain("Both teams score");
    expect(en).toContain("from 20 readers on");
    setLocale("es");
  });

  test("the guides are listed by version, with the one to review marked and the limits of the figures said", () => {
    const o: ProductOverview = {
      ...base,
      status: "ok",
      guides: [
        {
          guide: "picks",
          version: 1,
          started: 40,
          completed: 10,
          skipped: 25,
          skipped_first: 24,
          paused: 3,
          top_skip_step: 0,
          top_skip_readers: 24,
          review: true,
        },
        {
          guide: "odds",
          version: 1,
          started: 22,
          completed: 18,
          skipped: 0,
          skipped_first: 0,
          paused: 0,
          top_skip_step: null,
          top_skip_readers: 0,
          review: false,
        },
      ],
    };
    setLocale("es");
    const es = renderToStaticMarkup(<GuidesCard o={o} />);
    expect(es).toContain("Pronósticos");
    expect(es).toContain("Cuotas");
    expect(es).toContain("Más saltos: paso 1 (24 lectores)");
    expect(es).toContain("Nadie la saltó");
    expect(es).toContain("desde 20 lectores");
    expect(es).toContain(">Guía<");
    expect(es.match(/>Revisar</g)?.length).toBe(1);
    setLocale("en");
    const en = renderToStaticMarkup(<GuidesCard o={o} />);
    expect(en).toContain("Most skips: step 1 (24 readers)");
    expect(en.match(/>Review</g)?.length).toBe(1);
    expect(renderToStaticMarkup(<GuidesCard o={{ ...o, guides: [] }} />)).toContain(
      "None reaches that minimum.",
    );
    setLocale("es");
  });

  test("every screen group of the catalog and every market has its words in both languages", () => {
    const screens = (EVENTS.screen_viewed.props.screen as unknown as { enum: readonly string[] })
      .enum;
    for (const lang of ["es", "en"] as const) {
      const admin = CATALOGS[lang]["admin"] as Record<string, Record<string, unknown>>;
      const product = admin["product"] as Record<string, Record<string, string>>;
      for (const s of screens) expect(product["screen"]?.[s], `${lang} ${s}`).toBeTruthy();
      for (const m of ["1X2", "OU", "BTTS", "AH", "DC"])
        expect(product["market"]?.[m], `${lang} ${m}`).toBeTruthy();
    }
  });

  test("every event of the catalog is told in words, in both languages (UX-518)", () => {
    for (const lang of ["es", "en"] as const) {
      const admin = CATALOGS[lang]["admin"] as Record<string, Record<string, unknown>>;
      const words = (admin["product"] as Record<string, Record<string, string>>)["events"] ?? {};
      expect(Object.keys(words).sort()).toEqual(Object.keys(EVENTS).sort());
    }
  });

  test("every mode, purge, step and device has its words in both languages", () => {
    for (const lang of ["es", "en"] as const) {
      const admin = CATALOGS[lang]["admin"] as Record<string, Record<string, unknown>>;
      const product = admin["product"] as Record<string, Record<string, string>>;
      for (const m of ["off", "on", "consent"]) expect(product["mode"]?.[m]).toBeTruthy();
      for (const p of ["off", "dry", "on"]) expect(product["purge"]?.[p]).toBeTruthy();
      for (const s of ["activated", "onboarding_started", "onboarding_completed", "first_value"])
        expect(product["step"]?.[s]).toBeTruthy();
      for (const d of ["phone", "tablet", "desktop", "unknown"])
        expect(product["device"]?.[d]).toBeTruthy();
    }
  });
});
