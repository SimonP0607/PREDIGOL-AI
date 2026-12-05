/// <reference types="bun" />
/**
 * «Por qué estas dos» of the reader (IA-278): drawn from Intelligence's answer as it comes - its words, never the web's - and
 * absent when the route has nothing (404 while off, the owner's alone in shadow) or no valid parlay.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { hasKey, setLocale } from "@/lib/i18n";
import type { ParlayWhy } from "@/lib/api/v1/types_product";
import { ParlayWhyBlock } from "./ParlayWhyBlock";
import { t } from "./parlayWhyText";

beforeEach(() => setLocale("es"));
afterEach(() => setLocale("es"));

const why = (over: Partial<ParlayWhy> = {}): ParlayWhy => ({
  version: "parlay-why-v1",
  kind: "daily",
  status: "ok",
  legs: [
    {
      pick_id: 1,
      fixture_id: 9,
      market_key: "1X2",
      selection: "Home",
      line: "0",
      verdict: "explicable",
      es: "El rival perdió 5 de 7 fuera.",
      en: "The opponent lost 5 of 7 away.",
    },
    {
      pick_id: 2,
      fixture_id: 8,
      market_key: "OU",
      selection: "Over",
      line: "2.5",
      verdict: "explicable",
      es: "Los dos promedian 3 goles.",
      en: "Both average 3 goals.",
    },
  ],
  legs_with_why: 2,
  one_in: 4,
  combination_es: "Son 2 partidos distintos; pasa 1 de cada 4 veces.",
  combination_en: "Two distinct matches; it happens 1 time in 4.",
  ...over,
});

const render = (data: ParlayWhy | null) => {
  const qc = new QueryClient();
  if (data)
    qc.setQueryData(["v1", "parlay-why", "daily"], { status: "ok", data, reason: null, meta: {} });
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <ParlayWhyBlock kind="daily" />
    </QueryClientProvider>,
  );
};

describe("«Por qué estas dos» of the reader", () => {
  test("each leg's why and the combination, in Intelligence's words", () => {
    const html = render(why());
    expect(html).toContain('data-testid="parlay-why-daily"');
    expect(html).toContain("Por qué estas dos");
    expect(html).toContain("El rival perdió 5 de 7 fuera.");
    expect(html).toContain("pasa 1 de cada 4 veces");
  });

  test("nothing without an answer or without a valid parlay", () => {
    expect(render(null)).toBe("");
    expect(render(why({ status: "no_valid_parlay", legs: [] }))).toBe("");
  });

  test("the words are in both languages", () => {
    t("parlaywhy.combination");
    for (const k of ["parlaywhy.titleTwo", "parlaywhy.title_other", "parlaywhy.combination"]) {
      expect(hasKey(k, "es")).toBe(true);
      expect(hasKey(k, "en")).toBe(true);
    }
  });
});
