/// <reference types="bun" />
/**
 * AP-P06: «Mejores cuotas» in the Resumen reads as compact rows - the selection and who offers it on the left, the
 * price on the right - and a selection without a price says so instead of showing a blank tile.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { phaseCtx } from "./phaseFixtures";
import { LiveOdds, PriceRow, PriceStatusNotes } from "./prices";
import type { LivePrice } from "./model";
import type { BestPrice } from "./model";

const best = { odds: "2.05", bookmaker: "Casa Dos", books: 3 } as unknown as BestPrice;

describe("PriceRow", () => {
  test("shows the selection, the bookmaker and the price in one row", () => {
    const html = renderToStaticMarkup(
      <ul>
        <PriceRow label="Atlético Cordillera" price={best} />
      </ul>,
    );
    expect(html).toContain("<li");
    expect(html).toContain("Atlético Cordillera");
    expect(html).toContain("Casa Dos");
    expect(html).toContain("2,05");
  });

  test("a selection without a price keeps its row and shows a dash", () => {
    const html = renderToStaticMarkup(
      <ul>
        <PriceRow label="Empate" price={null} />
      </ul>,
    );
    expect(html).toContain("Empate");
    expect(html).toContain("—");
  });

  test("nothing of it is cut: on a phone of 320 px «BetVictor · hace 4 d» was «BetVictor · hace …» (UX-492)", () => {
    const html = renderToStaticMarkup(
      <ul>
        <PriceRow label="Wolverhampton o empate" price={best} note={<span>hace 4 d</span>} />
      </ul>,
    );
    expect(html).not.toContain("truncate");
    // the figures go under the selection when they leave it no room, instead of squeezing it
    expect(html).toMatch(/<li class="[^"]*\bflex-wrap\b/);
  });
});

describe("PriceRow · PrediGol's probability beside the price (second audit)", () => {
  test("shows the percentage, marked as preliminary when the model is not calibrated", () => {
    const html = renderToStaticMarkup(
      <ul>
        <PriceRow label="Local" price={best} prob={{ pct: 54, preliminary: true }} />
        <PriceRow label="Empate" price={best} prob={{ pct: 26, preliminary: false }} />
        <PriceRow label="Visita" price={best} />
      </ul>,
    );
    expect(html.match(/data-testid="row-prob"/g)).toHaveLength(2);
    expect(html).toContain("54\u00a0%*");
    expect(html).toContain("26\u00a0%");
    expect(html).not.toContain("26 %*");
  });
});

describe("in-play prices (UX-275)", () => {
  const livePrice = (suspended: boolean) =>
    ({ odds: "1.85", suspended, minute: 62, at: "2026-10-12T19:20:00Z" }) as unknown as LivePrice;

  test("an open price is a price", () => {
    const html = renderToStaticMarkup(<LiveOdds price={livePrice(false)} />);
    expect(html).toContain("1,85");
    expect(html).not.toContain('data-state="suspended"');
  });

  test("a suspended one is named, locked and does not look selectable", () => {
    const html = renderToStaticMarkup(<LiveOdds price={livePrice(true)} />);
    expect(html).toContain('data-state="suspended"');
    expect(html).toContain('aria-disabled="true"');
    expect(html).toContain("Suspendida");
    expect(html).toContain("cursor-not-allowed");
    expect(html).toContain("line-through");
    expect(html).not.toContain("<button");
  });

  test("a withdrawn price says so", () => {
    const html = renderToStaticMarkup(<LiveOdds price={null} />);
    expect(html).not.toContain('data-state="suspended"');
  });
});

describe("a market no bookmaker prices (UX-555)", () => {
  const watched = (market_key: string, line: string, selection: string) => ({
    market_key,
    line,
    status: "PRICE_UNAVAILABLE" as const,
    bookmakers: 0,
    last_capture: null,
    model_view: {
      status: "MODEL_INTERESTING_NO_PRICE" as const,
      selection,
      probability: "0.5300",
      fair_odds: "1.90",
      min_odds: "3.39",
      model: "dixon_coles",
      rule_version: "no-price-watch-v1",
      evaluation_mode: true,
      data_cutoff_ts: "2026-12-27T22:24:00Z",
    },
  });

  test("says why, and no number: PrediGol's is the match's forecast, and this one contradicted it", () => {
    const ctx = {
      ...phaseCtx("scheduled"),
      priceStatus: [watched("1X2", "0", "Away"), watched("OU", "2.5", "Under")],
    };
    const html = renderToStaticMarkup(<PriceStatusNotes ctx={ctx} />);
    expect(html.match(/Ninguna casa cotiza este mercado por ahora\./g)).toHaveLength(2);
    expect(html).toContain("Más/Menos 2,5 goles");
    expect(html).not.toMatch(/53|1,90|3,39|PrediGol/);
  });

  test("no market of the match has one: said once, of the match (UX-574)", () => {
    const all = [
      watched("1X2", "0", "Away"),
      watched("OU", "2.5", "Under"),
      watched("BTTS", "0", "Yes"),
    ];
    const say = (priceStatus: typeof all, nothing: boolean) =>
      renderToStaticMarkup(
        <PriceStatusNotes ctx={{ ...phaseCtx("scheduled"), priceStatus }} nothing={nothing} />,
      );
    const once = say(all, true);
    expect(once).toContain("Ninguna casa cotiza este partido por ahora.");
    expect(once).not.toContain("este mercado");
    expect(once).not.toContain("Ambos marcan");
    // another market has a price: it is not true of the whole match
    expect(say(all, false).match(/este mercado por ahora/g)).toHaveLength(3);
    const pending = all.map((p) => ({ ...p, status: "PRICE_PENDING" as const }));
    expect(
      say(pending as unknown as typeof all, true).match(/Aún no hay cuotas de este partido/g),
    ).toHaveLength(1);
  });

  test("with a price on show there is nothing to say", () => {
    expect(
      renderToStaticMarkup(
        <PriceStatusNotes ctx={{ ...phaseCtx("scheduled"), priceStatus: [] }} />,
      ),
    ).toBe("");
  });
});
