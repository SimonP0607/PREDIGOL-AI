/// <reference types="bun" />
/**
 * AP-P07 (a): the Análisis opens with its key figures and «Cómo quedaría la tabla», read from the facts the reading already
 * carries - so each figure must be the one its sentence says (checked over 20 matches), the sentences stay below, folded, and a
 * reading without such facts is shown exactly as before.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { localFixed } from "@/lib/i18n/format";
import type { Envelope } from "@/lib/api/v1/types";
import type { MatchReading, ReadingFact } from "@/lib/api/v1/types_reading";
import { ReadingView } from "./ReadingBlock";
import { factText } from "./text";
import { KeyFiguresView } from "./KeyFigures";
import { keyFigures } from "./figuresModel";
import type { ReadingLoad } from "./useReading";

setLocale("es");
afterEach(() => setLocale("es"));

const load = (data: MatchReading): ReadingLoad => ({
  status: "success",
  envelope: {
    status: "ok",
    data,
    reason: null,
    meta: { generated_at: "2026-10-25T12:00:00Z", api_version: "v1" },
  } as Envelope<MatchReading | null>,
});

/** A deterministic family of 20 matches: every figure changes with the index. */
function match(i: number): { reading: MatchReading; home: string; away: string } {
  const home = `Local ${i}`;
  const away = `Visita ${i}`;
  const seqs = ["WWWDW", "LDLWD", "WLWLW", "DDDWL", "WWLLD"];
  const facts: ReadingFact[] = [
    {
      code: "stakes_zone",
      params: { team: home, rank: 1 + (i % 6), zone: "europe" },
      ref: "packet:table",
    },
    {
      code: "stakes_gap_up",
      params: { team: away, gap: 1 + (i % 9), zone: "europe" },
      ref: "packet:table",
    },
    {
      code: "form",
      params: {
        team: home,
        sequence: seqs[i % 5] ?? "WWWDW",
        n: 5,
        ppg: 1 + (i % 3) * 0.5,
        goals_for: 1.5,
        goals_against: 0.8,
      },
      ref: "packet:form",
    },
    {
      code: "xg",
      params: { team: away, xg_for: 1 + i / 20, xg_against: 0.9 + i / 40, n: 6 },
      ref: "packet:xg",
    },
    { code: "rest_days", params: { team: home, days: 3 + (i % 5) }, ref: "packet:rest" },
    {
      code: "table_after",
      params: {
        result: "home_win",
        home,
        away,
        home_points: 30 + i,
        away_points: 20,
        home_best: 1,
        home_worst: 2,
        away_best: 5,
        away_worst: 5,
      },
      ref: "packet:table",
    },
    {
      code: "table_after",
      params: {
        result: "draw",
        home,
        away,
        home_points: 28 + i,
        away_points: 21,
        home_best: 2,
        home_worst: 2,
        away_best: 4,
        away_worst: 5,
      },
      ref: "packet:table",
    },
    {
      code: "table_after",
      params: {
        result: "away_win",
        home,
        away,
        home_points: 27 + i,
        away_points: 23,
        home_best: 3,
        home_worst: 4,
        away_best: 3,
        away_worst: 4,
      },
      ref: "packet:table",
    },
  ];
  return {
    home,
    away,
    reading: {
      fixture_id: i,
      version: "reading-v1",
      complete: true,
      data_at: "2026-10-25T10:30:00Z",
      forecast_at: null,
      sections: [{ key: "context", facts }],
    },
  };
}

describe("the key figures read from the facts", () => {
  test("20 matches: every figure is the one its sentence says", () => {
    for (let i = 0; i < 20; i++) {
      const { reading, home, away } = match(i);
      const f = keyFigures(reading, { home, away });
      expect(f).not.toBeNull();
      const facts = reading.sections[0]?.facts ?? [];
      const sentence = (code: string, team?: string) => {
        const fact = facts.find((x) => x.code === code && (!team || x.params["team"] === team));
        return fact ? (factText(fact) ?? "") : "";
      };
      // position: the sentence names it
      expect(sentence("stakes_zone", home)).toContain(`${f?.home.rank}`);
      // points to the zone
      expect(sentence("stakes_gap_up", away)).toContain(`${f?.away.gap?.points}`);
      // xG for and against, as the sentence writes them
      expect(sentence("xg", away)).toContain(localFixed(f?.away.xg?.for ?? NaN, 2));
      expect(sentence("xg", away)).toContain(localFixed(f?.away.xg?.against ?? NaN, 2));
      // days of rest
      expect(sentence("rest_days", home)).toContain(`${f?.home.rest?.days}`);
      // the form's letters are the wins, draws and losses the sentence counts
      const letters = f?.home.form?.letters ?? [];
      const verbs = { W: "ganó", D: "empató", L: "perdió" } as const;
      for (const l of ["W", "D", "L"] as const) {
        const count = letters.filter((x) => x === l).length;
        if (count > 0) expect(sentence("form", home)).toContain(`${verbs[l]} ${count}`);
        else expect(sentence("form", home)).not.toContain(verbs[l]);
      }
      // the table: the three scenarios, with the sentence's points
      expect(f?.table.map((s) => s.result)).toEqual(["home_win", "draw", "away_win"]);
      for (const s of f?.table ?? []) {
        const text = factText(facts.find((x) => x.params["result"] === s.result) as ReadingFact);
        expect(text).toContain(`${s.homePoints}`);
        expect(text).toContain(`${s.awayPoints}`);
      }
    }
  });

  test("«Cómo quedaría la tabla» heads each side's column with its crest (UX-450)", () => {
    const { reading, home, away } = match(4);
    const crest = (id: number) => `https://media.api-sports.io/football/teams/${id}.png`;
    const html = renderToStaticMarkup(
      <KeyFiguresView
        reading={reading}
        teams={{ home, away, homeLogo: crest(7), awayLogo: crest(8) }}
      />,
    );
    const heads = html.slice(html.indexOf("<thead"), html.indexOf("</thead>")).split("<th ");
    expect(heads[2]).toContain('src="/media/football/teams/7.s.png"');
    expect(heads[2]).toContain(home);
    expect(heads[3]).toContain('src="/media/football/teams/8.s.png"');
    expect(heads[3]).toContain(away);
  });

  test("under 390 px each result is a line and its two sides under it, and still a table to a screen reader (UX-463)", () => {
    const { reading, home, away } = match(4);
    const html = renderToStaticMarkup(<KeyFiguresView reading={reading} teams={{ home, away }} />);
    const table = html.slice(html.indexOf("<table"), html.indexOf("</table>"));
    // three columns left the away side past the edge of a 360 px phone
    expect(table).not.toContain("min-w-[20rem]");
    const rows = [...table.matchAll(/<tr [^>]*class="([^"]*)"/g)].map((m) => m[1]!.split(" "));
    expect(rows).toHaveLength(4);
    for (const r of rows) expect(r).toContain("max-[389px]:grid-cols-2");
    const heads = [...table.matchAll(/<th role="rowheader"[^>]*class="([^"]*)"/g)].map((m) => m[1]);
    expect(heads).toHaveLength(3);
    for (const h of heads) expect(h).toContain("max-[389px]:col-span-2");
    // a box that is not a table's loses its meaning in some browsers: it is said by hand
    expect(table.match(/role="cell"/g)).toHaveLength(6);
    expect(table.match(/role="columnheader"/g)).toHaveLength(3);
  });

  test("a result says its points and its place, and the spot only when the whole range is it (UX-451, lámina P04)", () => {
    const { reading, home, away } = match(4);
    const cells = (at: (rank: number) => string | null) => {
      const html = renderToStaticMarkup(
        <KeyFiguresView
          reading={reading}
          teams={{ home, away, spots: { at, toward: () => null } }}
        />,
      );
      return [...html.matchAll(/<td [^>]*>(.*?)<\/td>/g)].map((m) =>
        m[1]!.split(/<[^>]*>/).join(""),
      );
    };
    const [won] = keyFigures(reading, { home, away })!.table;
    const { best, worst } = won!.homePlaces!;
    const said = `${won!.homePoints} pts · ${best === worst ? `${best}.º` : `${best}.º a ${worst}.º`}`;
    expect(cells(() => null)[0]).toBe(said);
    expect(cells(() => "Europa League")[0]).toBe(`${said} · Europa League`);
    // a range that crosses two spots names none
    if (best !== worst) expect(cells((r) => `Copa ${r}`)[0]).toBe(said);
  });

  test("a side's missing figure leaves its place empty, never invented", () => {
    const { reading, home, away } = match(3);
    const only = {
      ...reading,
      sections: [
        {
          key: "context" as const,
          facts: (reading.sections[0]?.facts ?? []).filter((f) => f.code === "xg"),
        },
      ],
    };
    const f = keyFigures(only, { home, away });
    expect(f?.home.xg).toBeNull();
    expect(f?.away.xg).not.toBeNull();
    expect(f?.table).toEqual([]);
  });

  test("the place the reading does not say is the one of the table; without any said, none (UX-600)", () => {
    const { reading, home, away } = match(4);
    const cells = (of: MatchReading, places?: { home: number | null; away: number | null }) => {
      const html = renderToStaticMarkup(
        <KeyFiguresView reading={of} teams={{ home, away, places }} />,
      );
      const row = html.split('data-testid="key-figure-rank"')[1]?.split("</dl>")[0];
      return row
        ? [...row.split("data-testid=")[0]!.matchAll(/<dd [^>]*>(.*?)<\/dd>/g)].map((m) =>
            m[1]!.split(/<[^>]*>/).join(""),
          )
        : null;
    };
    // the local side's zone says its place; of the visitor, only how far it is
    expect(cells(reading)).toEqual(["5.º", "—"]);
    expect(cells(reading, { home: 9, away: 3 })).toEqual(["5.º", "3.º"]);
    expect(cells(reading, { home: 9, away: null })).toEqual(["5.º", "—"]);
    const silent = {
      ...reading,
      sections: reading.sections.map((x) => ({
        ...x,
        facts: x.facts.filter((f) => f.code !== "stakes_zone"),
      })),
    };
    expect(cells(silent, { home: 9, away: 3 })).toBeNull();
  });

  test("without any of these facts there are no key figures", () => {
    const f = keyFigures(
      { ...match(1).reading, sections: [{ key: "summary", facts: [] }] },
      { home: "A", away: "B" },
    );
    expect(f).toBeNull();
  });

  test("without the page's names the first two teams the facts name are the sides", () => {
    const { reading, home, away } = match(2);
    const f = keyFigures(reading);
    expect(f?.home.team).toBe(home);
    expect(f?.away.team).toBe(away);
  });
});

describe("the Análisis with key figures", () => {
  test("figures and table first, the sentences below, open: nothing is folded (UX-275)", () => {
    const { reading, home, away } = match(4);
    const html = renderToStaticMarkup(<ReadingView load={load(reading)} teams={{ home, away }} />);
    const figures = html.indexOf('data-testid="key-figures"');
    const sentences = html.indexOf('data-testid="reading-section-');
    expect(figures).toBeGreaterThan(-1);
    expect(sentences).toBeGreaterThan(figures);
    expect(html).not.toContain("<details");
    expect(html).not.toContain("Ver el análisis en frases");
    expect(html).toContain("Cifras clave");
    expect(html).toContain("Cómo quedaría la tabla");
    expect(html).toContain(`Si gana ${home}`);
    expect(html).toContain("Si empatan");
    expect(html).toContain(`Si gana ${away}`);
    // the sentences themselves are still in the page
    expect(html).toContain('data-code="form"');
  });

  test("a reading without those facts is shown as it was: no figures", () => {
    const html = renderToStaticMarkup(
      <ReadingView
        load={load({
          fixture_id: 9,
          version: "reading-v1",
          complete: true,
          data_at: "2026-10-25T10:30:00Z",
          forecast_at: null,
          sections: [
            {
              key: "summary",
              facts: [
                {
                  code: "match_intro",
                  params: { competition: "Liga BetPlay" },
                  ref: "packet:fixture",
                },
              ],
            },
          ],
        })}
      />,
    );
    expect(html).not.toContain('data-testid="key-figures"');
    expect(html).not.toContain("<details");
    expect(html).toContain("Liga BetPlay");
  });

  test("the points to the zone name the concrete place when the reading carries it, never a code it does not know", () => {
    const reading = (facts: ReadingFact[]): MatchReading => ({
      fixture_id: 11,
      version: "reading-v1",
      complete: true,
      data_at: "2026-10-25T10:30:00Z",
      forecast_at: null,
      sections: [{ key: "context", facts }],
    });
    const gap = (team: string, zone: string, place?: string): ReadingFact => ({
      code: "stakes_gap_up",
      params: { team, gap: 4, zone, ...(place ? { place } : {}) },
      ref: "packet:table",
    });
    const html = (facts: ReadingFact[]) =>
      renderToStaticMarkup(
        <ReadingView load={load(reading(facts))} teams={{ home: "Blackburn", away: "Pumas" }} />,
      );
    // FBI_CONTEXT_PLACES on: the play-off of a division that sends teams up
    expect(
      html([gap("Blackburn", "promotion", "playoff"), gap("Pumas", "europe", "uel")]),
    ).toContain("a 4 puntos del playoff de ascenso");
    expect(
      html([gap("Blackburn", "promotion", "playoff"), gap("Pumas", "europe", "uel")]),
    ).toContain("a 4 puntos de Europa League");
    // the own tournament's next phase, once Intelligence sends it
    expect(html([gap("Pumas", "playoff")])).toContain("a 4 puntos de la siguiente fase");
    // a zone this page does not know: no cell with a raw code
    const unknown = html([gap("Pumas", "galactic_zone")]);
    expect(unknown).not.toContain("galactic_zone");
    // UX-325: no distance is a tie, never «0 a título» (Al-Nassr in production on 15-dic)
    const level = renderToStaticMarkup(
      <ReadingView
        load={load(
          reading([
            {
              code: "stakes_gap_up",
              params: { team: "Al-Nassr", gap: 0, zone: "title" },
              ref: "packet:table",
            },
          ]),
        )}
        teams={{ home: "Al-Hilal", away: "Al-Nassr" }}
      />,
    );
    expect(level).toContain("a la par del título");
    expect(level).not.toContain("0 puntos");
    // UX-326 (IA-390): a side in no zone takes its rank from its distance (Colchester, 22.º, in production on 15-dic)
    const ranked = renderToStaticMarkup(
      <ReadingView
        load={load(
          reading([
            {
              code: "stakes_gap_down",
              params: {
                team: "Colchester",
                gap: 0,
                zone: "relegation",
                place: "relegation",
                rank: 22,
              },
              ref: "packet:table",
            },
            {
              code: "stakes_zone",
              params: { team: "Port Vale", zone: "promotion", place: "playoff", rank: 7 },
              ref: "packet:table",
            },
          ]),
        )}
        teams={{ home: "Colchester", away: "Port Vale" }}
      />,
    );
    expect(ranked).toContain("22.º");
    expect(ranked).toContain("7.º");
    expect(ranked).toContain("a la par del descenso directo");
    // above the place it could fall to: how far, with its article (UX-505)
    const above = html([
      {
        code: "stakes_gap_down",
        params: { team: "Pumas", gap: 1, zone: "relegation", place: "relegation" },
        ref: "packet:table",
      },
    ]);
    expect(above).toContain("1 punto por encima del descenso directo");
  });

  test("in English", () => {
    setLocale("en");
    const { reading, home, away } = match(4);
    const html = renderToStaticMarkup(<ReadingView load={load(reading)} teams={{ home, away }} />);
    expect(html).toContain("Key figures");
    expect(html).toContain("How the table would look");
    expect(html).toContain("If they draw");
  });
});
