/** «Cómo termina» (UX-635): what the count says and what it does not, which lines have a column, and the page drawn from an answer of the API. */
import { afterAll, beforeAll, describe, expect, setSystemTime, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { OutlookLine, SeasonOutlook } from "@/lib/api/v1/types_outlook";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { competitionTabs } from "./model";
import { club, line, LINES, told, x } from "./outlookFixture";
import { OutlookView } from "./OutlookTab";
import {
  apart,
  axisOf,
  dayPlaces,
  firstOf,
  linesFor,
  markOf,
  openLine,
  shortLabel,
  shortName,
  softened,
  spreadOf,
  worthOf,
} from "./outlookModel";
import { saying } from "./outlookWords";

const TEAMS = [
  club(1, "Arsenal", [x(0.593), x(0.97), x(0.02), x(0, "out")]),
  club(5, "Leeds", [x(0.002), x(0.39), x(0.11), x(0.0001)], {
    next: {
      match_id: 9,
      kickoff_at: "2027-01-02T15:00:00Z",
      home: false,
      rival: { id: 14, name: "Everton", provider_team_id: 14 },
      win: [0.004, 0.47, 0.12, 0],
      draw: [0.001, 0.33, 0.11, 0],
      loss: [0, 0.28, 0.1, 0.001],
    },
  }),
  club(20, "Ipswich", [x(0, "out"), x(0), x(0), x(0.998)]),
];
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
async function draw(data: SeasonOutlook, mine: number[] = []): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => <OutlookView told={data} mine={new Set(mine)} />,
    }),
    history: createMemoryHistory({ initialEntries: ["/competitions/1"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

beforeAll(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
  setSystemTime(new Date("2027-01-01T14:00:00Z"));
});
afterAll(() => {
  setSystemTime();
  setLocale("es");
});

describe("what a figure says", () => {
  test("a share is a number of a hundred, and never a proof", () => {
    expect(markOf(x(0.593))).toEqual({ mark: "number", n: 59 });
    expect(markOf(x(0))).toEqual({ mark: "little", n: null });
    expect(markOf(x(0.004))).toEqual({ mark: "little", n: null });
    expect(markOf(x(1))).toEqual({ mark: "nearly", n: null });
    expect(markOf(x(1, "in"))).toEqual({ mark: "in", n: null });
    expect(markOf(x(0, "out"))).toEqual({ mark: "out", n: null });
    expect(markOf(x(null))).toEqual({ mark: "unsaid", n: null });
  });

  test("the sentence of each line, and what the results already prove", () => {
    const [title, cup, , down] = LINES as [OutlookLine, OutlookLine, OutlookLine, OutlookLine];
    expect(saying("Arsenal", title, x(0.593))).toBe("Arsenal sería campeón en 59 de cada 100");
    expect(saying("Arsenal", title, x(1))).toBe("Arsenal sería campeón en más de 99 de cada 100");
    expect(saying("Arsenal", title, x(1, "in"))).toBe("Arsenal ya es campeón");
    expect(saying("Leeds", cup, x(0.39))).toBe(
      "Leeds entra a la Champions League en 39 de cada 100",
    );
    expect(saying("Ipswich", down, x(0.77))).toBe("Ipswich desciende en 77 de cada 100");
    expect(saying("Ipswich", down, x(1, "in"))).toBe("Ipswich ya descendió");
    const up = line("promotion", "Ascenso directo");
    expect(saying("Castellón", up, x(0.95))).toBe(
      "Castellón acaba en zona de ascenso directo en 95 de cada 100",
    );
    const all = line("promotion", "Ascenso", { by: "knockout" });
    expect(saying("Castellón", all, x(0.96))).toBe("Castellón sube de división en 96 de cada 100");
    const next = line("next_phase", "Cuartos de final");
    expect(saying("Toluca", next, x(1, "in"))).toBe(
      "Toluca ya aseguró su puesto: cuartos de final",
    );
    const out = line("eliminated", "Fuera de la fase final");
    expect(saying("Puebla", out, x(0.86))).toBe(
      "Puebla se queda por fuera de la fase final en 86 de cada 100",
    );
  });
});

describe("what has room", () => {
  test("on a phone, the title, what comes after it and who goes down; the rest in their order", () => {
    expect(linesFor(LINES, 3)).toEqual([0, 1, 3]);
    expect(linesFor(LINES, 5)).toEqual([0, 1, 2, 3]);
    const mx = [
      line("next_phase", "Cuartos de final"),
      line("playoff_place", "Repechaje"),
      line("eliminated", "Fuera de la fase final"),
    ];
    expect(linesFor(mx, 2)).toEqual([0, 2]);
    expect(linesFor([], 3)).toEqual([]);
  });

  test("a club is told by the line it still plays for, the furthest from settled", () => {
    expect(openLine(TEAMS[0]!)).toBe(0);
    expect(openLine(TEAMS[1]!)).toBe(1);
    expect(openLine(TEAMS[2]!)).toBeNull();
  });

  test("the page opens with who has most of the title; where nothing is said of it, of the first line", () => {
    expect(firstOf(LINES, TEAMS)).toMatchObject({ line: 0, team: { team: { name: "Arsenal" } } });
    const quiet = TEAMS.map((c) => ({ ...c, lines: [x(null), ...c.lines.slice(1)] }));
    expect(firstOf(LINES, quiet)).toMatchObject({ line: 1, team: { team: { name: "Arsenal" } } });
    expect(firstOf(LINES, [])).toBeNull();
  });

  test("names that fit, and labels that do not step on each other", () => {
    expect(shortName("Manchester City")).toBe("Manchester City");
    expect(shortName("Estudiantes de La Plata")).toBe("Estudiantes");
    expect(shortLabel("Champions League")).toBe("Champions");
    expect(shortLabel("Libertadores, fase de grupos")).toBe("Libertadores");
    expect(softened("Champions")).toBe("Cham\u00adpions");
    expect(softened("Championship group")).toBe("Cham\u00adpion\u00adship group");
    expect(softened("Cuartos de final")).toBe("Cuartos de final");
    expect(apart([100, 104, 20], 18, 0, 110)).toEqual([92, 110, 20]);
    expect(dayPlaces(["2026-08-14", "2026-08-16", "2026-08-24"])).toEqual([0, 0.2, 1]);
    expect(dayPlaces(["2026-08-14"])).toEqual([0]);
  });

  test("between which places it ends eight of ten times, the one that comes most, and what each one gives", () => {
    expect(spreadOf([0.04, 0.1, 0.15, 0.3, 0.2, 0.11, 0.06, 0.04])).toEqual({
      low: 2,
      high: 6,
      most: 4,
    });
    expect(spreadOf([1, 0, 0])).toEqual({ low: 1, high: 1, most: 1 });
    expect(spreadOf(null)).toBeNull();
    expect(spreadOf([0, 0, 0])).toBeNull();
    expect([1, 4, 5, 9, 18].map((p) => worthOf(LINES, p))).toEqual([
      "good",
      "good",
      "good",
      null,
      "bad",
    ]);
  });

  test("the axis of the race ends in the first round number that holds every share", () => {
    expect(axisOf([0.04, null])).toEqual([0, 5, 10]);
    expect(axisOf([0.12, 0.254])).toEqual([0, 10, 20, 30]);
    expect(axisOf([0.31])).toEqual([0, 20, 40]);
    expect(axisOf([0.593, 0.2])).toEqual([0, 20, 40, 60]);
    expect(axisOf([1])).toEqual([0, 25, 50, 75, 100]);
    expect(axisOf([])).toEqual([0, 5, 10]);
  });
});

describe("the page", () => {
  test("who would be champion, the reader's club with each result of its next match, and every club", async () => {
    const html = await draw(told(TEAMS), [5]);
    const said = words(html);
    expect(said).toContain("Jugamos el final 10.000 veces");
    expect(said).toContain("Arsenal sería campeón en 59 de cada 100");
    expect(said).toContain("Con nuestro pronóstico de los 200 partidos que faltan.");
    expect(said).toContain("Tu equipo Leeds entra a la Champions League en 39 de cada 100");
    expect(said).toContain("Visita a Everton mañana Si gana 47 Si empata 33 Si pierde 28");
    expect(said).toContain("Termina entre 60 y 72 puntos 8 de cada 10 veces.");
    expect(said).toContain("* Puede cambiar según quién gane la copa del país");
    expect(said).toContain(
      "De los clubes a los que daba entre 50 y 60 de cada 100 de ser campeones, lo fueron 55.",
    );
    expect(html.match(/data-testid="outlook-row"/g)).toHaveLength(3);
    // a zero is not «it cannot be»: a screen reader is told which of the two it is
    expect(said).toContain("menos de 1 de cada 100");
    expect(said).toContain("ya no puede");
    expect(said).not.toContain("Tu equipo Arsenal");
  });

  test("a reader with no club in it gets no card of theirs, and a season with two tables says which is shown", async () => {
    const one = told(TEAMS);
    const alone = await draw(one);
    expect(alone).not.toContain('data-testid="outlook-mine"');
    expect(alone).not.toContain('data-testid="outlook-tables"');
    const two = { ...one, tables: [...one.tables, { ...one.tables[0]!, key: "b", name: "B" }] };
    expect(await draw(two)).toContain('data-testid="outlook-tables"');
  });

  test("its tab is there when the competition says so, beside the table it ends in", () => {
    const has = { recap: true, table: true, outlook: true, leaders: false, format: true };
    expect(competitionTabs(has)).toEqual(["recap", "table", "outlook", "calendar", "format"]);
    expect(competitionTabs({ ...has, outlook: false })).not.toContain("outlook");
  });
});
