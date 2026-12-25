/// <reference types="bun" />
/**
 * AP-P06: «Mejores cuotas» in the Resumen reads as compact rows - the selection and who offers it on the left, the
 * price on the right - and a selection without a price says so instead of showing a blank tile.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { LiveOdds, PriceRow } from "./prices";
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
