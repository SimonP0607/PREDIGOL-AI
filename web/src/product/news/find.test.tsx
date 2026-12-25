/// <reference types="bun" />
/**
 * Search and filters of Noticias (maqueta 10): what a search with its filters leaves, the counts each filter shows (with the others
 * applied), what would bring stories back when there are none, the chips of the filters in force and the pieces that draw them.
 */
import { beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { NewsKind, NewsStatus, TodayNewsItem } from "@/lib/api/v1/types_news";
import {
  EMPTY_FIND,
  activeCount,
  appliedChips,
  categoryOf,
  cleared,
  facetsOf,
  findEntries,
  isFinding,
  sourcesOf,
  toggle,
  widenings,
  widerRange,
  without,
} from "./find";
import {
  AppliedChips,
  ExpandRange,
  FilterSheet,
  NoResults,
  ResultsLine,
  SortToggle,
} from "./FindParts";

const NOW = Date.parse("2026-12-01T18:00:00Z");
const hoursAgo = (h: number) => new Date(NOW - h * 3_600_000).toISOString();

function entry(
  id: string,
  hours: number,
  x: {
    status?: NewsStatus;
    kind?: NewsKind;
    competition?: string;
    team?: string;
    player?: string | null;
    relevance?: "high" | "medium" | "low";
    source?: string;
  } = {},
): TodayNewsItem {
  const at = hoursAgo(hours);
  return {
    match: {
      fixture_id: 1,
      kickoff_at: hoursAgo(-5),
      status_group: "scheduled",
      home: x.team ?? "Academia del Sur",
      away: "Real Altiplano",
      competition: x.competition ?? "Liga Andina",
    },
    item: {
      id,
      kind: x.kind ?? "transfer",
      status: x.status ?? "CONFIRMED",
      relevance: x.relevance ?? "medium",
      team: { id: 1, name: x.team ?? "Academia del Sur", side: "home" },
      player: x.player === undefined ? "L. Pérez" : x.player,
      claims: [
        {
          text: `Resumen ${id}`,
          lang: "es",
          assertion: "info",
          sources: [
            {
              name: x.source ?? "Club",
              tier: "club",
              url: null,
              published_at: at,
              published_day_only: false,
            },
          ],
        },
      ],
      headline_es: `Titular ${id}`,
      headline_en: `Headline ${id}`,
      published_at: at,
      published_day_only: false,
      seen_at: at,
    },
  };
}

const ITEMS = [
  entry("a", 2, { relevance: "high", source: "Club" }),
  entry("b", 30, { status: "CONTRADICTORY", player: "W. Pineda", source: "Diario" }),
  entry("c", 100, { status: "RUMOR", kind: "transfer", team: "Otro FC", source: "Portal" }),
  entry("d", 200, { kind: "injury", competition: "Copa", player: "D. Rueda", source: "Liga" }),
  entry("e", 900, { kind: "lineup", status: "PROBABLE", source: "Club" }),
];

const ids = (list: readonly TodayNewsItem[]) => list.map((e) => e.item.id);

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});

describe("what a search leaves", () => {
  test("nothing asked leaves everything, newest first", () => {
    expect(ids(findEntries(ITEMS, EMPTY_FIND, NOW))).toEqual(["a", "b", "c", "d", "e"]);
    expect(isFinding(EMPTY_FIND)).toBe(false);
  });

  test("words, with or without accents, and the filters one by one", () => {
    expect(ids(findEntries(ITEMS, { ...EMPTY_FIND, query: "PEREZ" }, NOW))).toEqual([
      "a",
      "c",
      "e",
    ]);
    expect(ids(findEntries(ITEMS, { ...EMPTY_FIND, competition: "Copa" }, NOW))).toEqual(["d"]);
    expect(ids(findEntries(ITEMS, { ...EMPTY_FIND, team: "Otro FC" }, NOW))).toEqual(["c"]);
    expect(ids(findEntries(ITEMS, { ...EMPTY_FIND, player: "pineda" }, NOW))).toEqual(["b"]);
    expect(ids(findEntries(ITEMS, { ...EMPTY_FIND, categories: ["absences"] }, NOW))).toEqual([
      "d",
    ]);
    expect(ids(findEntries(ITEMS, { ...EMPTY_FIND, levels: ["RUMOR", "PROBABLE"] }, NOW))).toEqual([
      "c",
      "e",
    ]);
  });

  test("the dates: 24 h, 7 d, 30 d, everything", () => {
    const at = (range: "24h" | "7d" | "30d" | "all") =>
      ids(findEntries(ITEMS, { ...EMPTY_FIND, range }, NOW));
    expect(at("24h")).toEqual(["a"]);
    expect(at("7d")).toEqual(["a", "b", "c"]);
    expect(at("30d")).toEqual(["a", "b", "c", "d"]);
    expect(at("all")).toEqual(["a", "b", "c", "d", "e"]);
  });

  test("the order «Relevante»: relevance, then how confirmed, then the newest", () => {
    expect(ids(findEntries(ITEMS, { ...EMPTY_FIND, sort: "relevant" }, NOW))).toEqual([
      "a",
      "d",
      "e",
      "b",
      "c",
    ]);
    expect(isFinding({ ...EMPTY_FIND, sort: "relevant" })).toBe(true);
  });

  test("the kinds read as categories", () => {
    expect(categoryOf("injury")).toBe("absences");
    expect(categoryOf("suspension")).toBe("absences");
    expect(categoryOf("weather")).toBe("other");
    expect(categoryOf("transfer")).toBe("transfer");
  });

  test("the filters in force are counted, the words and the order are not", () => {
    expect(activeCount({ ...EMPTY_FIND, query: "x", sort: "relevant" })).toBe(0);
    expect(
      activeCount({ ...EMPTY_FIND, team: "A", range: "7d", levels: ["RUMOR", "PROBABLE"] }, true),
    ).toBe(4);
  });
});

describe("the counts and what would widen a search", () => {
  test("each facet is counted with the others applied", () => {
    const f = { ...EMPTY_FIND, levels: ["CONFIRMED" as const], range: "7d" as const };
    const facets = facetsOf(ITEMS, f, NOW);
    // levels: counted without the level filter but with the range: a, b and c are within 7 d
    expect(facets.levels).toMatchObject({ CONFIRMED: 1, CONTRADICTORY: 1, RUMOR: 1, PROBABLE: 0 });
    // competitions: with the level and the range applied (only a)
    expect(facets.competitions).toEqual([{ name: "Liga Andina", count: 1 }]);
    // categories: with the level and the range applied, without the category filter
    expect(facets.categories).toMatchObject({ transfer: 1, absences: 0 });
  });

  test("UX-475: England's «Premier League» and Egypt's are two options, and choosing one leaves the other out", () => {
    const of = (id: string, country: string) => {
      const e = entry(id, 2, { competition: "Premier League" });
      return { ...e, match: { ...e.match, competition_country: country } };
    };
    const items = [of("x", "England"), of("y", "Egypt"), of("z", "Egypt")];
    expect(facetsOf(items, EMPTY_FIND, NOW).competitions).toEqual([
      { name: "Premier League · Egipto", count: 2 },
      { name: "Premier League · Inglaterra", count: 1 },
    ]);
    const egypt = { ...EMPTY_FIND, competition: "Premier League · Egipto" };
    expect(ids(findEntries(items, egypt, NOW)).sort()).toEqual(["y", "z"]);
  });

  test("sources are counted once", () => {
    expect(sourcesOf(ITEMS)).toBe(4);
    expect(sourcesOf([])).toBe(0);
  });

  test("nothing left: every level, or the next wider dates - only when they bring stories", () => {
    const f = { ...EMPTY_FIND, levels: ["PROBABLE" as const], range: "24h" as const };
    expect(findEntries(ITEMS, f, NOW)).toHaveLength(0);
    // without the level the last 24 h hold one story; the next range holds no probable one
    expect(widenings(ITEMS, f, NOW)).toEqual([{ kind: "levels", count: 1 }]);
    const g = { ...EMPTY_FIND, levels: ["PROBABLE" as const], range: "30d" as const };
    expect(findEntries(ITEMS, g, NOW)).toHaveLength(0);
    expect(widenings(ITEMS, g, NOW)).toEqual([
      { kind: "levels", count: 4 },
      { kind: "range", to: "all", count: 1 },
    ]);
  });

  test("the next wider range, with its count, only when it adds stories", () => {
    expect(widerRange(ITEMS, { ...EMPTY_FIND, range: "24h" }, NOW)).toEqual({ to: "7d", count: 3 });
    expect(widerRange(ITEMS, { ...EMPTY_FIND, range: "7d" }, NOW)).toEqual({ to: "30d", count: 4 });
    expect(widerRange(ITEMS, { ...EMPTY_FIND, range: "30d" }, NOW)).toEqual({
      to: "all",
      count: 5,
    });
    expect(widerRange(ITEMS, { ...EMPTY_FIND, range: "7d", team: "Otro FC" }, NOW)).toBeNull();
    expect(widerRange(ITEMS, EMPTY_FIND, NOW)).toBeNull();
  });
});

describe("the chips", () => {
  const f = {
    ...EMPTY_FIND,
    team: "Academia del Sur",
    player: " W. Pineda ",
    range: "24h" as const,
    categories: ["transfer" as const],
    levels: ["CONFIRMED" as const],
  };

  test("one chip per filter and per value, each removable on its own", () => {
    const chips = appliedChips(f);
    expect(chips.map((c) => c.key)).toEqual(["team", "player", "range", "category", "level"]);
    for (const c of chips) expect(activeCount(without(f, c))).toBe(activeCount(f) - 1);
    expect(without(f, { key: "player", value: "x" }).player).toBe("");
  });

  test("clearing keeps the words and the order", () => {
    expect(cleared({ ...f, query: "pe", sort: "relevant" })).toEqual({
      ...EMPTY_FIND,
      query: "pe",
      sort: "relevant",
    });
    expect(toggle(["a"], "a")).toEqual([]);
    expect(toggle(["a"], "b")).toEqual(["a", "b"]);
  });
});

async function wrap(node: React.ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <>{node}</> }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const noop = () => {};

describe("the pieces", () => {
  test("the order and the chips", async () => {
    const html = await wrap(
      <>
        <SortToggle value="relevant" onChange={noop} />
        <AppliedChips
          find={{ ...EMPTY_FIND, team: "Academia del Sur", range: "7d" }}
          mine
          onChange={noop}
          onMine={noop}
        />
      </>,
    );
    expect(html).toContain("Reciente");
    expect(html).toContain('aria-checked="true"');
    expect(html).toContain("Academia del Sur");
    expect(html).toContain("Últimos 7 días");
    expect(html).toContain("Solo lo que sigo");
    expect(html).toContain("Quitar el filtro: Últimos 7 días");
  });

  test("no chips when nothing is on", async () => {
    const html = await wrap(
      <AppliedChips find={EMPTY_FIND} mine={false} onChange={noop} onMine={noop} />,
    );
    expect(html).toBe("");
  });

  test("the sheet: its fields, its counts and its two buttons", async () => {
    const html = await wrap(
      <FilterSheet
        find={{ ...EMPTY_FIND, levels: ["RUMOR"] }}
        facets={facetsOf(ITEMS, { ...EMPTY_FIND, levels: ["RUMOR"] }, NOW)}
        mine={false}
        shown={1}
        onChange={noop}
        onMine={noop}
        onClose={noop}
      />,
    );
    for (const word of [
      "Competición",
      "Equipo",
      "Jugador",
      "Fecha",
      "Categoría",
      "Nivel de confirmación",
      "Avisos",
      "Limpiar",
      "Ver 1 noticia",
      "Los filtros se aplican al momento.",
    ])
      expect(html).toContain(word);
    expect(html).toContain("Liga Andina (1)");
    expect(html.match(/data-testid="news-f-level-/g)).toHaveLength(4);
    expect(html).toContain("Bajas y sanciones");
  });

  test("the result line", async () => {
    const html = await wrap(<ResultsLine entries={ITEMS} />);
    expect(html).toContain("5 noticias");
    expect(html).toContain("de 4 fuentes");
    expect(await wrap(<ResultsLine entries={[ITEMS[0]!]} />)).toContain("de 1 fuente");
  });

  test("nothing left: the sentence, what would bring stories back, and clearing", async () => {
    const f = { ...EMPTY_FIND, levels: ["CONFIRMED" as const], range: "24h" as const, team: "X" };
    const html = await wrap(
      <NoResults
        query=""
        find={f}
        widen={[
          { kind: "levels", count: 1 },
          { kind: "range", to: "7d", count: 2 },
        ]}
        onChange={noop}
        onClear={noop}
      />,
    );
    expect(html).toContain("Ninguna noticia con estos filtros");
    expect(html).toContain("Incluir todos los niveles · 1 noticia");
    expect(html).toContain("Ampliar a 7 días · 2 noticias");
    expect(html).toContain("Limpiar los filtros");
  });

  test("a word that matches nothing keeps its own sentence", async () => {
    const html = await wrap(
      <NoResults query="zzz" find={EMPTY_FIND} widen={[]} onChange={noop} onClear={noop} />,
    );
    expect(html).toContain("zzz");
    expect(html).not.toContain("Limpiar los filtros");
  });

  test("widening the dates at the end of a list", async () => {
    const html = await wrap(<ExpandRange range="7d" to="30d" count={17} onExpand={noop} />);
    expect(html).toContain("No hay más noticias en los últimos 7 días.");
    expect(html).toContain("Ampliar a 30 días (17)");
  });
});
