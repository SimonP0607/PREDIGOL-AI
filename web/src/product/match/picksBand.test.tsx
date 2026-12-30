/// <reference types="bun" />
/** The picks of a match over its Resumen (lámina P13): how many there are decides the row, and never leaves a hole in it (UX-584). */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { PickCard } from "@/lib/api/v1/types_product";
import { pickName, UpcomingPicksView } from "./PicksTab";

setLocale("es");
afterEach(() => setLocale("es"));

const side = (id: number, name: string) => ({ id, name, logo_url: null });
const say = (as: "for" | "against", es: string) => ({ side: as, es, en: es, refs: [] });
const pick = (id: number, over: Partial<PickCard> = {}): PickCard =>
  ({
    pick_id: id,
    fixture_id: 7,
    home: side(1, "Junior"),
    away: side(2, "Millonarios"),
    market_key: "OU",
    selection: "Over",
    line: "2.5",
    p_model: "0.57",
    p_market: "0.53",
    why: {
      verdict: "explicable",
      full: {
        data_at: null,
        sentences: [say("for", "Los dos vienen marcando."), say("against", "Falta un delantero.")],
      },
    },
    ...over,
  }) as unknown as PickCard;

const band = (picks: PickCard[]) =>
  renderToStaticMarkup(
    <UpcomingPicksView
      band
      load={{ status: "success", picks, shadow: false, top: picks }}
      renderPick={(p) => <article>pick {p.pick_id}</article>}
    />,
  );
const row = (html: string) => /<div class="([^"]*)" data-testid="match-picks-band"/.exec(html)?.[1];

describe("the picks over the Resumen", () => {
  test("a match's only pick has its why beside it at a desk, and is not said to be the first of any", () => {
    const html = band([pick(1)]);
    expect(row(html)).toContain("@[64rem]:grid-cols-");
    expect(html).toContain("Picks de PrediGol para este partido");
    expect(html).not.toContain("Los de más valor primero");
    expect(html).toContain("Los dos vienen marcando.");
    // nothing beside it when there is no why to tell: it stays in one column
    expect(row(band([pick(1, { why: null } as Partial<PickCard>)]))).toBe("space-y-5");
  });

  test("of two, the why of the one in question goes under both", () => {
    const html = band([pick(1), pick(2)]);
    expect(row(html)).toBe("space-y-5");
    expect(html).toContain("Los de más valor primero");
  });
});

test("a pick's name says its market once", () => {
  const name = (market_key: string, selection: string, line = "0") =>
    pickName({ ...pick(1), market_key, selection, line });
  expect(name("OU", "Over", "2.5")).toBe("Más/Menos goles · Más de 2,5 goles");
  expect(name("BTTS", "Yes")).toBe("Ambos marcan: Sí");
  expect(name("1X2", "Home")).toBe("Resultado final (1X2) · Gana Junior");
});
