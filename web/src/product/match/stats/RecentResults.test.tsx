/// <reference types="bun" />
/**
 * «Resultados · últimos 5» of the Estadísticas before kick-off (sheet P05): each side's newest matches one by line, from the
 * form section the Match Center loads; nothing drawn without matches, and no result is made up.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { MatchCtx } from "../context";
import { RecentResults } from "./RecentResults";

setLocale("es");

function m(day: number, opponent: string, venue: "H" | "A", gf: number, ga: number) {
  return {
    fixture_id: 100 + day,
    kickoff_at: `2026-11-${String(day).padStart(2, "0")}T18:00:00Z`,
    opponent,
    venue,
    goals_for: gf,
    goals_against: ga,
    result: gf > ga ? "W" : gf === ga ? "D" : "L",
  };
}

function ctxWith(form: unknown, formStatus = "ok", standings: unknown[] = []): MatchCtx {
  return {
    fixtureId: "9",
    match: {
      id: 9,
      home: { id: 1, name: "Cordillera", logo_url: null },
      away: { id: 2, name: "Altiplano", logo_url: null },
    },
    center: {
      data: {
        form: { status: formStatus, data: form, reason: null },
        standings: { status: standings.length ? "ok" : "empty", data: standings, reason: null },
      },
      loading: false,
      error: null,
      status: null,
      retry: () => {},
    },
  } as unknown as MatchCtx;
}

const FORM = [
  {
    side: "home",
    team: "Cordillera",
    matches: [
      m(1, "Los Nevados", "H", 3, 1),
      m(4, "Bahía Azul", "A", 1, 1),
      m(7, "Ciudad Jardín", "H", 2, 0),
      m(10, "Unión Caribe", "A", 0, 2),
      m(13, "Sabana", "H", 1, 0),
    ],
  },
  { side: "away", team: "Altiplano", matches: [m(2, "Puerto Dorado", "H", 2, 1)] },
];

describe("the last five results by line (P05)", () => {
  test("each side under its name: the newest three first with their rival, venue and score; the rest on request", () => {
    const html = renderToStaticMarkup(<RecentResults ctx={ctxWith(FORM)} />);
    expect(html).toContain("Resultados · últimos 5");
    expect(html).toContain('data-testid="recent-home"');
    expect(html).toContain('data-testid="recent-away"');
    // the lines (not the chips' titles): the 13th (Sabana) comes before the 10th and the 7th; the 4th and the 1st are behind «Ver los 5»
    const lines = html.slice(
      html.indexOf('<ul class="mt-2'),
      html.indexOf('data-testid="recent-away"'),
    );
    expect(lines.indexOf("Sabana")).toBeLessThan(lines.indexOf("Unión Caribe"));
    expect(lines.indexOf("Unión Caribe")).toBeLessThan(lines.indexOf("Ciudad Jardín"));
    expect(lines).not.toContain("Bahía Azul");
    expect(html).toContain("1–0");
    expect(html).toContain("Ver los 5");
    // a side with one match has no «Ver los»
    expect(html.match(/Ver los/g)?.length).toBe(1);
    expect(html).toContain("vs Sabana");
    expect(html).toContain("en Unión Caribe");
    // as it was played, the side of the ground first: lost 0–2 away is «2–0», and its own goals are the bold ones (UX-642)
    const away = lines.slice(lines.indexOf("Unión Caribe"), lines.indexOf("Ciudad Jardín"));
    expect(away).toMatch(/<span class="font-medium">2<\/span>–<b class="font-bold">0<\/b>/);
    // a real space after the day: a screen reader read «10 oct» and «vs Sabana» as one word (UX-422)
    expect(html).toContain("</span> vs Sabana");
  });

  test("without matches nothing is drawn, never a made-up result", () => {
    expect(renderToStaticMarkup(<RecentResults ctx={ctxWith([], "empty")} />)).toBe("");
    expect(renderToStaticMarkup(<RecentResults ctx={ctxWith([], "ok")} />)).toBe("");
  });

  test("only the table's form letters: the chips without lines", () => {
    const standings = [
      { side: "home", team: "Cordillera", form: "WWDLW" },
      { side: "away", team: "Altiplano", form: "DLWWL" },
    ];
    const html = renderToStaticMarkup(<RecentResults ctx={ctxWith([], "empty", standings)} />);
    expect(html).toContain('data-testid="recent-home"');
    expect(html).not.toContain('<li class="flex items-baseline');
  });
});
