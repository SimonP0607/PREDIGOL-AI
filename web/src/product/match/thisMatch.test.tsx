/// <reference types="bun" />
/** Lámina J05 (UX-341): what a player did in this match, in his card from the line-ups. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import "@/product/shared/matchSheetsText";
import type { PlayerLine } from "@/lib/api/v1/types_center";
import { ThisMatch } from "./PlayerSummary";

setLocale("es");

const line = (over: Partial<PlayerLine> = {}): PlayerLine => ({
  provider_player_id: 9,
  player_id: 90,
  side: "home",
  name: "J. Ramírez",
  minutes: 82,
  rating: "7.4",
  goals: 1,
  assists: 0,
  shots: 4,
  shots_on: 2,
  passes: 21,
  key_passes: 1,
  tackles: 0,
  yellow_cards: 0,
  red_cards: 0,
  saves: 0,
  substitute: false,
  position_played: "F",
  ...over,
});

const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

describe("his match, as J05 draws it", () => {
  test("an outfield player: started and his minutes, shots, on target and key passes, the provider's rating; no saves", () => {
    const out = text(renderToStaticMarkup(<ThisMatch line={line()} />));
    expect(out).toContain("Titular · 82′");
    expect(out).toContain("Tiros 4");
    expect(out).toContain("A puerta 2");
    expect(out).toContain("Pases clave 1");
    expect(out).toContain("Valoración del proveedor: 7,4");
    expect(out).not.toContain("Paradas");
    // no card shown as «0 tarjetas»
    expect(out).not.toContain("Tarjetas");
  });

  test("the goalkeeper gets his saves; a substitute says he came on; a booking shows", () => {
    const out = text(
      renderToStaticMarkup(
        <ThisMatch
          line={line({
            position_played: "G",
            saves: 5,
            substitute: true,
            minutes: 24,
            yellow_cards: 1,
          })}
        />,
      ),
    );
    expect(out).toContain("Paradas 5");
    expect(out).toContain("Entró desde el banquillo · 24′");
    expect(out).toContain("Tarjetas 1");
    expect(out).not.toContain("Pases clave");
  });

  test("a figure the provider does not give reads «—», never 0", () => {
    const out = text(
      renderToStaticMarkup(<ThisMatch line={line({ shots: null, rating: null })} />),
    );
    expect(out).toContain("Tiros —");
    expect(out).not.toContain("Valoración del proveedor");
  });
});
