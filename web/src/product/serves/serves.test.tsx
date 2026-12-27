/// <reference types="bun" />
/**
 * «Qué le sirve» (UX-532), without a browser: how a range and a wish are said, what a result does to the zone the club is in, the card with
 * its three results, the two clubs of a match, and that no word of it is a forecast or a price.
 */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import { live } from "@/lib/api/v1/queries";
import type { TeamNeeds } from "@/lib/api/v1/types_team_needs";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import en from "@/locales/en/serves.json";
import es from "@/locales/es/serves.json";
import { renderPage } from "@/product/match/phaseFixtures";
import { MatchServesView, TeamServes } from "./blocks";
import { ARSENAL, UNITED, club, game } from "./fixtures";
import { landsOf, levelWith, rangeOf, samePlace, wishOf, wishesOf, zoneLine } from "./model";
import { HomeServesView, ofToday } from "./HomeServes";
import { ServesPage } from "./ServesPage";

const NOW = Date.parse("2026-12-27T13:00:00Z");

beforeEach(() => {
  setSystemTime(new Date(NOW));
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => {
  setSystemTime();
  setLocale("es");
  setTimeZone("UTC");
});

const reach = (best: number, worst: number, points = 30) => ({
  points,
  best,
  worst,
  wishes: [],
  level: [],
});

describe("how it is said", () => {
  test("a place, two places and several", () => {
    expect([reach(1, 1), reach(1, 2), reach(7, 8), reach(2, 5)].map(rangeOf)).toEqual([
      "1.º",
      "1.º o 2.º",
      "7.º u 8.º", // it is read «octavo»
      "2.º a 5.º",
    ]);
    expect(landsOf(reach(3, 3))).toBe(
      "Queda 3.º con 30 puntos, pase lo que pase en los demás partidos.",
    );
    expect(landsOf(reach(3, 6, 1))).toBe("Queda entre el 3.º y el 6.º, con 1 punto.");
    setLocale("en");
    expect([rangeOf(reach(1, 2)), rangeOf(reach(3, 11))]).toEqual(["1st or 2nd", "3rd to 11th"]);
  });

  test("a wish names one side, and never says the opposite of what serves", () => {
    const m = game(1, "Hull City", "Liverpool");
    const said = (...r: Parameters<typeof wishOf>[1]) => wishOf(m, r).text;
    expect(said("home")).toBe("Que gane Hull City");
    expect(said("away")).toBe("Que gane Liverpool");
    expect(said("draw")).toBe("Que empaten");
    expect(said("home", "draw")).toBe("Que no gane Liverpool");
    expect(said("draw", "away")).toBe("Que no gane Hull City");
    expect(said("home", "away")).toBe("Que no empaten");
    expect(wishOf(m, ["home", "draw"]).teams).toEqual([club("Liverpool")]);
    expect(wishOf(m, ["draw"]).teams).toHaveLength(2);
  });

  test("the wishes of a result, and who it would be level with", () => {
    expect(wishesOf(UNITED, UNITED.win).map((w) => w.text)).toEqual(["Que no gane Crystal Palace"]);
    expect(wishesOf(UNITED, UNITED.draw).map((w) => w.text)).toEqual(["Que gane Arsenal"]);
    expect(levelWith(UNITED, UNITED.draw)).toBe("Crystal Palace");
    expect(levelWith(UNITED, UNITED.win)).toBeNull();
  });
});

describe("what it does to its zone", () => {
  const at = (rank: number): TeamNeeds => ({ ...UNITED, rank });
  test("down first: falling, or getting out", () => {
    expect(zoneLine(UNITED, UNITED.win)).toBe("Puede salir de los puestos de descenso directo.");
    expect(zoneLine(UNITED, reach(16, 17))).toBe("Sale de los puestos de descenso directo.");
    expect(zoneLine(UNITED, UNITED.loss)).toBeNull();
    expect(zoneLine(at(17), reach(16, 19))).toBe("Puede caer a puestos de descenso directo.");
    expect(zoneLine(at(17), reach(18, 19))).toBe("Cae a puestos de descenso directo.");
  });
  test("the places above: entering them, or leaving those it has", () => {
    expect(zoneLine(at(6), reach(4, 6))).toBe("Puede entrar a puestos de Champions League.");
    expect(zoneLine(at(5), reach(3, 4))).toBe("Entra a puestos de Champions League.");
    expect(zoneLine(at(4), reach(4, 6))).toBe("Puede salir de los puestos de Champions League.");
    expect(zoneLine(at(4), reach(5, 6))).toBe("Sale de los puestos de Champions League.");
    expect(zoneLine(at(10), reach(8, 12))).toBeNull();
    expect(zoneLine(at(2), reach(1, 2))).toBeNull(); // the first place is said by its number
  });
  test("a table nobody read against its rules says what its marks mean, never the words of its source", () => {
    const plain = {
      ...at(17),
      zones_reviewed: false,
      rows: UNITED.rows.map((r) => ({
        ...r,
        zone: null,
        place: null,
        description: r.rank > 17 ? "Relegation - Championship" : null,
      })),
    };
    expect(zoneLine(plain, reach(17, 18))).toBe("Puede caer a puestos de descenso.");
  });
});

describe("on the page", () => {
  test("the three results side by side, the first one told whole, and the way to the other match", async () => {
    const html = await renderPage(<TeamServes data={UNITED} />);
    const text = html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ");
    for (const words of [
      "Si gana 17.º o 18.º",
      "Si empata 19.º o 20.º",
      "Si pierde 20.º",
      "Queda 17.º o 18.º, con 14 puntos.",
      "Para quedar 17.º le sirve",
      "Que no gane Crystal Palace",
      "Crystal Palace – Arsenal · hoy 14:00",
    ])
      expect(text).toContain(words);
    expect(html).toContain('href="/matches/7893"');
    expect(html.match(/data-in="true"/g)).toHaveLength(2);
    expect(html).toContain('aria-label="Resultado de Manchester United"');
  });

  test("a place nothing can move is said once; one that only its own match moves asks for nothing", async () => {
    expect(samePlace(ARSENAL)).toBe(1);
    const html = await renderPage(<TeamServes data={ARSENAL} />);
    expect(html).toContain("Gane, empate o pierda, termina esta fecha 1.º.");
    expect(html).not.toContain("serves-result");
    const alone = await renderPage(<TeamServes data={{ ...ARSENAL, loss: reach(2, 2) }} />);
    expect(alone).toContain("Queda 1.º con 40 puntos, pase lo que pase en los demás partidos.");
    expect(alone).not.toContain("serves-wishes");
  });

  test("a match says it of its two clubs; one without a table is left out, and none leaves nothing", async () => {
    const both = await renderPage(
      <MatchServesView data={{ fixture_id: 7893, home: UNITED, away: ARSENAL }} />,
    );
    expect(both).toContain('aria-label="Qué le sirve a Arsenal"');
    expect(both.match(/<tr/g)).toHaveLength(3);
    const one = await renderPage(
      <MatchServesView data={{ fixture_id: 7893, home: null, away: ARSENAL }} />,
    );
    expect(one.match(/<tr/g)).toHaveLength(2);
    expect(
      await renderPage(<MatchServesView data={{ fixture_id: 1, home: null, away: null }} />),
    ).not.toContain("match-serves");
  });

  test("the reader's clubs; without any, where to choose them", async () => {
    const page = (teams: TeamNeeds[], follows: number) =>
      renderPage(<ServesPage />, (client) => {
        client.setQueryData(live.myNeeds.queryKey, { data: teams });
        client.setQueryData(live.favorites.queryKey, { teams: Array(follows).fill(club("Leeds")) });
      });
    const full = await page([UNITED, ARSENAL], 2);
    expect(full.match(/data-testid="serves-team"/g)).toHaveLength(2);
    expect(full).toContain("Hoy es 20.º, con 11 puntos");
    expect(await page([], 0)).toContain(es.empty.noTeams);
    expect(await page([], 1)).toContain(es.empty.none);
  });

  test("the teams suggested for Colombia are nobody's: who has not chosen is asked to", async () => {
    const html = await renderPage(<ServesPage />, (client) => {
      client.setQueryData(live.myNeeds.queryKey, { data: [] });
      client.setQueryData(live.favorites.queryKey, { teams: [club("Colombia")], suggested: true });
    });
    expect(html).toContain(es.empty.noTeams);
    expect(html).toContain(es.empty.choose);
    expect(html).not.toContain(es.empty.none);
  });
});

describe("Inicio's line", () => {
  const later = { ...UNITED, match: { ...UNITED.match, kickoff_at: "2026-12-29T19:00:00Z" } };
  test("the first club that plays today, and never one whose place nothing can move", async () => {
    expect(ofToday([ARSENAL, later, UNITED])).toBe(UNITED);
    const html = await renderPage(<HomeServesView teams={[ARSENAL, UNITED]} />);
    expect(html).toContain("Manchester United: si gana, queda 17.º o 18.º");
    expect(html).toContain("Hoy es 20.º · juega a las 14:00");
    expect(html).toContain('href="/que-le-sirve"');
  });
  test("a day without one has no line; one being played says so", async () => {
    expect(await renderPage(<HomeServesView teams={[ARSENAL, later]} />)).not.toContain(
      "home-serves",
    );
    const playing = { ...later, match: { ...later.match, status_group: "live" } };
    expect(await renderPage(<HomeServesView teams={[playing]} />)).toContain(
      "Hoy es 20.º · en juego",
    );
  });
});

test("both languages say the same things, and none is a forecast or a price", () => {
  const keys = (x: object, at = ""): string[] =>
    Object.entries(x).flatMap(([k, v]) =>
      typeof v === "string" ? [`${at}${k}`] : keys(v as object, `${at}${k}.`),
    );
  expect(keys(en)).toEqual(keys(es));
  expect(JSON.stringify(es)).not.toMatch(/cuota|apuesta|probab|proveedor/i);
});
