/// <reference types="bun" />
/**
 * The price on a pick of the day (plan AP-K05, decision D4; UX-510): the price now in big and that it is the best now, or the published
 * one and its bookmaker; what it paid when it was chosen in a line of its own, and that it no longer pays more than it is worth only
 * when the expected value at the price now is not positive; an old price never as the current one.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { DailyItem, PriceNow } from "@/lib/api/v1/types_records";
import { PickPriceColumn, PriceStory } from "./PickPriceColumn";
import { pickPrice } from "./pickPrice";
import { restatesFigures, whyLines } from "./cardWhy";

setLocale("es");
afterEach(() => setLocale("es"));

const now = (odds: string, freshness: PriceNow["freshness"] = "fresh"): PriceNow => ({
  odds,
  as_of: "2026-11-23T15:00:00Z",
  freshness,
  change: null,
});
const item = (odds: string, pNow: PriceNow | null, p = "0.60"): DailyItem =>
  ({ odds, p_model: p, price_now: pNow }) as DailyItem;

function text(html: string): string {
  return html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

describe("which price is in big", () => {
  test("the price now, with the one of publication aside and how far it moved", () => {
    const p = pickPrice(item("1.47", now("1.41")));
    expect(p).toMatchObject({ shown: "1.41", current: true, published: "1.47", delta: -0.06 });
    expect(pickPrice(item("1.47", now("1.52"))).delta).toBe(0.05);
    expect(pickPrice(item("1.47", now("1.47"))).delta).toBe(0);
  });

  test("an old price is never the current one: the published price stays in big", () => {
    const p = pickPrice(item("1.47", now("1.41", "stale")));
    expect(p).toMatchObject({ shown: "1.47", current: false, delta: null, noValue: false });
    expect(p.now?.freshness).toBe("stale");
  });

  test("no price now (settled, started, older answer): the published price, as before", () => {
    expect(pickPrice(item("1.47", null))).toMatchObject({ shown: "1.47", current: false });
    expect(pickPrice({ odds: "1.47", p_model: "0.6" })).toMatchObject({ shown: "1.47" });
  });

  test("«ya no hay valor» only when PrediGol's probability times the price now does not exceed 1", () => {
    // 0.60 × 1.66 = 0.996: no value at this price
    expect(pickPrice(item("1.80", now("1.66"))).noValue).toBe(true);
    // 0.60 × 1.70 = 1.02: still positive
    expect(pickPrice(item("1.80", now("1.70"))).noValue).toBe(false);
    expect(pickPrice(item("1.80", now("1.66", "stale"))).noValue, "an old price says nothing").toBe(
      false,
    );
  });
});

describe("the price column", () => {
  const column = (it: DailyItem & { bookmaker?: string | null }, settled = false) =>
    text(renderToStaticMarkup(<PickPriceColumn item={it} settled={settled} compact={false} />));
  const story = (it: DailyItem) => text(renderToStaticMarkup(<PriceStory item={it} />));

  test("the price now is the best of now; what it paid when it was chosen goes apart, in words", () => {
    const moved = item("1.47", now("1.41"), "0.80");
    expect(column(moved)).toBe("1,41 la mejor de ahora");
    expect(story(moved)).toBe("Cuando lo elegimos pagaba 1,47.");
    // it did not move: there is nothing to tell
    expect(story(item("1.47", now("1.47"), "0.80"))).toBe("");
  });

  test("it says when the price now no longer pays more than it is worth, and in English too", () => {
    expect(story(item("1.80", now("1.66")))).toBe(
      "Cuando lo elegimos pagaba 1,80. A 1,66 ya no paga más de lo que vale.",
    );
    setLocale("en");
    expect(column(item("1.80", now("1.66")))).toContain("the best now");
    expect(story(item("1.80", now("1.66")))).toBe(
      "When we chose it, it paid 1.80. At 1.66 it no longer pays more than it is worth.",
    );
  });

  test("design K01: the house is named beside the price of publication, never beside the price now", () => {
    expect(column({ ...item("2.05", null), bookmaker: "Casa Dos" })).toBe("2,05 en Casa Dos");
    expect(column({ ...item("2.05", now("2.10")), bookmaker: "Casa Dos" })).not.toContain(
      "Casa Dos",
    );
  });

  test("without a price now, or with an old one, it is the price of publication and nothing else is told", () => {
    expect(column(item("1.47", null), true)).toBe("1,47");
    const old = item("1.47", now("1.41", "stale"));
    expect(column(old)).toBe("1,47");
    expect(story(old)).toBe("");
  });
});

describe("the figures once and the reason that is not the figures", () => {
  const ai = (positives: string[], risks: string[] = []) =>
    ({
      ai: { decision: "APPROVE", mode: "enforce", enforced: true, positives, risks },
    }) as DailyItem;

  test("a positive that only repeats the two percentages is replaced by the rule's sentence", () => {
    expect(restatesFigures("Modelo 73.7 % frente a mercado 66.6 %")).toBe(true);
    expect(restatesFigures("Llega con cinco partidos sin perder")).toBe(false);
    expect(whyLines(ai(["Modelo 73.7 % frente a mercado 66.6 %"]))).toEqual({
      positive: null,
      risk: null,
    });
  });

  test("a rumour or a text in another script is not drawn; a decimal gets the language's comma", () => {
    expect(whyLines(ai(["Según rumores, el delantero no jugaría"]))).toEqual({
      positive: null,
      risk: null,
    });
    expect(whyLines(ai(["Marca 1.8 goles por partido"]))).toEqual({
      positive: "Marca 1,8 goles por partido",
      risk: null,
    });
    expect(whyLines(ai(["Llega bien"], ["شائعات عن إصابة"]))).toEqual({
      positive: "Llega bien",
      risk: null,
    });
  });
});
