/// <reference types="bun" />
/**
 * A day without picks, told honestly (plan UX, A9; section 24; UX-510 in plain words): «Hoy no hay picks», the reason in the reader's
 * words - its own sentence, else its stage's, else nothing (never a raw code) -, «estamos revisando» with no hour, a failure that never
 * reads as a reason, and none of the words the plan keeps out of an empty day («valor», certainty).
 */
import { afterEach, describe, expect, test } from "bun:test";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import esRecords from "@/locales/es/records.json";
import enRecords from "@/locales/en/records.json";
import esHome from "@/locales/es/home.json";
import enHome from "@/locales/en/home.json";
import type { NoPick } from "@/lib/api/v1/types_today";
import { noPickView, reasonText } from "./noPick";
import { NoPickState } from "./NoPickState";

/** The state inside a router: it links to the methodology. */
async function inRouter(el: ReactElement): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => el }),
    history: createMemoryHistory({ initialEntries: ["/picks"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

setLocale("es");
afterEach(() => setLocale("es"));

const day = (over: Partial<NoPick>): NoPick => ({
  day: "2026-10-24",
  state: "none",
  stage: null,
  reason: null,
  matches: 12,
  ...over,
});

function text(html: string): string {
  return html
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, " ")
    .trim();
}

function strings(node: unknown): string[] {
  if (typeof node === "string") return [node];
  if (node && typeof node === "object") return Object.values(node).flatMap(strings);
  return [];
}

describe("the reason in the reader's words", () => {
  test("the plan's own example, for a day no market beat", async () => {
    expect(reasonText({ stage: "value", reason: "non_positive_ev" })).toBe(
      "Ninguna cuota pagaba más de lo que vale, según nuestro pronóstico.",
    );
    setLocale("en");
    expect(reasonText({ stage: "value", reason: "non_positive_ev" })).toBe(
      "No odds paid more than they are worth, according to our forecast.",
    );
  });

  test("a reason this page has no sentence for falls back on its stage, then on nothing", async () => {
    expect(reasonText({ stage: "risk", reason: "a_reason_from_the_future" })).toBe(
      "Las que quedaban tenían cuotas muy altas, y en nuestro historial las cuotas altas pierden dinero.",
    );
    expect(reasonText({ stage: "a_stage_from_the_future", reason: "nor_this" })).toBeNull();
    expect(reasonText({ stage: "selection", reason: "day_full" })).toBeNull();
    expect(reasonText({ stage: null, reason: null })).toBeNull();
  });

  test("the states: published, being read, no matches, none with its reason", async () => {
    expect(noPickView(null)).toEqual({ kind: "generic" });
    // picks the board does not have yet: they were chosen since it was read (UX-510) - never «Hoy no hay picks»
    expect(noPickView(day({ state: "picks" }))).toEqual({ kind: "reviewing" });
    expect(noPickView(day({ state: "reviewing" }))).toEqual({ kind: "reviewing" });
    expect(noPickView(day({ reason: "no_matches", matches: 0 }))).toEqual({ kind: "no_matches" });
    expect(noPickView(day({ reason: "no_qualified_candidates" }))).toEqual({
      kind: "none",
      why: "Solo publicamos picks de pronósticos que ya les ganaron a las casas en partidos pasados. Hoy no había ninguno.",
    });
  });
});

describe("what the page says", () => {
  test("none: that there are none, the reason under it, and why an empty day is better than a padded one", async () => {
    const html = await inRouter(
      <NoPickState
        load={{ status: "ok", value: day({ stage: "value", reason: "non_positive_ev" }) }}
      />,
    );
    expect(text(html)).toStartWith(
      "Hoy no hay picks Ninguna cuota pagaba más de lo que vale, según nuestro pronóstico. Preferimos un día sin picks a publicar por publicar.",
    );
    expect(html).toContain('data-testid="no-pick-how"');
    expect(html).toContain("/transparency/methodology");
    expect(html).toContain('data-state="none"');
    expect(html).toContain('data-reason="non_positive_ev"');
  });

  test("the two ways on sit side by side with a gap, never run together as one line of text (sheet K08)", async () => {
    const more = <a data-testid="more-link">Cómo le va a PrediGol</a>;
    const html = await inRouter(
      <NoPickState
        load={{ status: "ok", value: day({ stage: "value", reason: "non_positive_ev" }) }}
        more={more}
      />,
    );
    expect(html).toMatch(/class="[^"]*gap-x-5 gap-y-1[^"]*" data-testid="no-pick-links"/);
    const row = html.slice(html.indexOf('data-testid="no-pick-links"'));
    expect(row.indexOf('data-testid="no-pick-how"')).toBeGreaterThan(-1);
    expect(row.indexOf('data-testid="more-link"')).toBeGreaterThan(
      row.indexOf('data-testid="no-pick-how"'),
    );
  });

  test("a decided empty day carries what the caller adds (the way to «Cómo le va a PrediGol», A12); a day being read does not", async () => {
    const more = <a data-testid="more-link">más</a>;
    for (const value of [
      day({ stage: "value", reason: "non_positive_ev" }),
      day({ reason: "no_matches", matches: 0 }),
    ])
      expect(await inRouter(<NoPickState load={{ status: "ok", value }} more={more} />)).toContain(
        'data-testid="more-link"',
      );
    expect(
      await inRouter(
        <NoPickState load={{ status: "ok", value: day({ state: "reviewing" }) }} more={more} />,
      ),
    ).not.toContain('data-testid="more-link"');
  });

  test("the set not chosen yet: «estamos revisando», the way to the matches, and no hour is promised", async () => {
    const html = text(
      await inRouter(<NoPickState load={{ status: "ok", value: day({ state: "reviewing" }) }} />),
    );
    expect(html).toContain("Estamos revisando los partidos de hoy");
    expect(html).toContain("Ver los partidos");
    expect(html).not.toMatch(/\d{1,2}[:.]\d{2}|\d+ ?h\b/);
  });

  test("a failure to load the reason is said, with a retry - never as a reason", async () => {
    const html = text(
      await inRouter(
        <NoPickState load={{ status: "error", error: new Error("x"), retry: () => {} }} />,
      ),
    );
    expect(html).toContain("No pudimos cargar el motivo.");
    expect(html).toContain("Reintentar");
    expect(html).not.toContain("Preferimos un día sin picks");
  });
});

describe("what an empty day never says (plan section 24)", () => {
  const VETOED_ES = /\b(valor|seguro|segura|fijo|fija|garantizad[oa]s?|apuesta)\b/i;
  const VETOED_EN = /\b(value|sure|guaranteed|lock|bet)\b/i;
  test("no «valor» and no certainty in Spanish", async () => {
    for (const s of strings({ noPick: esRecords.noPick, home: esHome })) {
      expect(s).not.toMatch(VETOED_ES);
    }
  });
  test("no «value» and no certainty in English", async () => {
    for (const s of strings({ noPick: enRecords.noPick, home: enHome })) {
      expect(s).not.toMatch(VETOED_EN);
    }
  });
});

describe("no laboratory words in what the reader reads (AP-K03)", () => {
  const LAB =
    /backtest|sin el margen|modelos?\b|ventana|consenso|extremo prudente|the model|window|consensus/i;
  test("Picks and the day without picks, in both languages", async () => {
    for (const s of strings({
      es: [esRecords.noPick, esRecords.daily],
      en: [enRecords.noPick, enRecords.daily],
    })) {
      expect(s).not.toMatch(LAB);
    }
  });
});
