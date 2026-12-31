/// <reference types="bun" />
/**
 * Noticias (maqueta 08, UX-260; UX-509): the news of each match together, with who is missing in one line for each side; what opens the
 * page is something that happened, never a rumour, an absence or what somebody said; the search folds accents; the parts draw crests or
 * monograms (no third-party picture) and the levels in words. Both languages.
 */
import { beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { NewsItem, NewsKind, NewsStatus, TodayNewsItem } from "@/lib/api/v1/types_news";
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import {
  byMatch,
  each,
  fold,
  hueOf,
  leadOf,
  matchesQuery,
  monogram,
  sourceNames,
  topicsOf,
  type Entry,
} from "./front";
import {
  LeadCard,
  Legend,
  MatchNewsCard,
  Monogram,
  SearchBox,
  Timeline,
  namesOf,
} from "./FrontParts";
import { SectionChips } from "./SectionChips";
import { NEWSFRONT_CATALOG } from "./frontText";
import { t as tf } from "./frontText";

const NOW = Date.parse("2026-12-01T18:00:00Z");

function entry(
  id: string,
  at: string,
  extra: {
    status?: NewsStatus;
    kind?: NewsKind;
    competition?: string;
    home?: string;
    away?: string;
    player?: string | null;
    source?: { name: string; tier: "club" | "media" | "official" };
    fixture?: number;
    side?: "home" | "away";
    assertion?: "out" | "doubtful" | "available" | "starts" | "info";
    type?: NewsItem["news_type"];
    own?: boolean;
  } = {},
): TodayNewsItem {
  const home = extra.home ?? "Atlético Cordillera";
  const away = extra.away ?? "Real Altiplano";
  return {
    match: {
      fixture_id: extra.fixture ?? (Number(id.replace(/\D/g, "")) || 1),
      kickoff_at: "2026-12-01T20:00:00Z",
      status_group: "scheduled",
      home,
      away,
      competition: extra.competition ?? "Liga Andina",
    },
    item: {
      id,
      kind: extra.kind ?? "injury",
      status: extra.status ?? "PROBABLE",
      relevance: "medium",
      team:
        extra.side === "away"
          ? { id: 2, name: away, side: "away" }
          : { id: 1, name: home, side: "home" },
      ...(extra.type === undefined ? {} : { news_type: extra.type }),
      player: extra.player === undefined ? "J. Ramírez" : extra.player,
      claims: [
        {
          text: `Resumen de ${id}`,
          lang: "es",
          assertion: extra.assertion ?? "out",
          sources: [
            {
              name: extra.source?.name ?? "fc.de",
              tier: extra.source?.tier ?? "media",
              url: "https://example.com/a",
              published_at: at,
              published_day_only: false,
            },
          ],
        },
      ],
      ...(extra.own === false
        ? {}
        : { headline_es: `Titular ${id}`, headline_en: `Headline ${id}` }),
      published_at: at,
      published_day_only: false,
      seen_at: at,
    },
  };
}

async function wrap(node: React.ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <>{node}</> }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});

const words = (html: string) =>
  html
    .replace(/<!-- -->/g, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

describe("the news of each match together (UX-509)", () => {
  const absent = (id: string, player: string, extra: Parameters<typeof entry>[2] = {}) =>
    entry(id, "2026-12-01T12:00:00Z", { fixture: 7, player, own: false, ...extra });
  const items = [
    entry("c1", "2026-12-01T17:00:00Z", { fixture: 9, kind: "coach", player: null }),
    absent("a1", "Viktor Lund", { status: "CONFIRMED" }),
    absent("a2", "Adama Okoro", { status: "CONFIRMED", kind: "suspension" }),
    absent("a3", "Evan Marsh", { side: "away" }),
    absent("a4", "Arne Stein", { side: "away", kind: "doubtful", assertion: "doubtful" }),
    absent("a5", "Rumoreado", { status: "RUMOR" }),
    absent("a6", "Recuperado", { assertion: "available" }),
    entry("s1", "2026-12-01T13:00:00Z", {
      fixture: 7,
      kind: "news",
      type: "statement",
      player: null,
      assertion: "info",
      own: false,
    }),
  ];

  test("a match once, in the order they come; who is missing by side, the home one first, and the rumours counted", () => {
    const groups = byMatch(items);
    expect(groups.map((g) => [g.match.fixture_id, g.count])).toEqual([
      [9, 1],
      [7, 7],
    ]);
    const match = groups[1]!;
    const ids = (list: Entry[]) => list.map((e) => e.item.id);
    expect(match.missing.map((m) => [m.team.side, ids(m.out), ids(m.doubtful), m.rumours])).toEqual(
      [
        ["home", ["a1", "a2"], [], 1],
        ["away", ["a3"], ["a4"], 0],
      ],
    );
    // who is back is on the match's own page, and counted: here, only what is not about who plays
    expect(ids(match.others)).toEqual(["s1"]);
    // unless there is nothing else: then they are what its card says (UX-579)
    const starter = (id: string, at: string) =>
      entry(id, at, { fixture: 5, kind: "doubtful", assertion: "starts", status: "PROBABLE" });
    const only = byMatch([
      starter("t1", "2026-12-01T09:00:00Z"),
      starter("t2", "2026-12-01T12:00:00Z"),
    ])[0]!;
    expect([ids(only.others), only.missing, only.count]).toEqual([["t2", "t1"], [], 2]);
    // with anything else to say, they stay on the match's own page
    const seven = byMatch([
      ...items,
      { ...starter("t3", "2026-12-01T09:00:00Z"), match: match.match },
    ]);
    expect(ids(seven.find((g) => g.match.fixture_id === 7)!.others)).toEqual(["s1"]);
    expect(byMatch([])).toEqual([]);
    // of the rest, a rumour goes after what is known, however new it is
    const coach = (id: string, at: string, status: NewsStatus) =>
      entry(id, at, { fixture: 3, kind: "coach", player: null, status });
    expect(
      ids(
        byMatch([
          coach("r", "2026-12-01T17:00:00Z", "RUMOR"),
          coach("p", "2026-12-01T09:00:00Z", "PROBABLE"),
        ])[0]!.others,
      ),
    ).toEqual(["p", "r"]);
  });

  test("its card: its two sides in a line each, how many are still to be confirmed, and the way to the rest", async () => {
    const group = byMatch([
      ...items,
      entry("x1", "2026-12-01T10:00:00Z", { fixture: 7, kind: "transfer", player: null }),
    ]).find((g) => g.match.fixture_id === 7)!;
    const html = await wrap(<MatchNewsCard group={group} now={NOW} />);
    const page = words(html);
    expect(page).toContain(
      "2 bajas en Atlético Cordillera Viktor Lund y Adama Okoro Confirmado 1 rumor más",
    );
    expect(page).toContain("1 baja y 1 duda en Real Altiplano Evan Marsh En duda: Arne Stein");
    // both of the away side are «Probable»
    expect(html).toMatch(/data-side="away".*?data-status="PROBABLE"/s);
    expect(html.match(/data-testid="news-row"/g)).toHaveLength(2);
    expect(page).toContain("Ver las 8 noticias");
    expect(html).toContain('href="/matches/7#news"');
    expect(html).toContain('href="/news/item/7/s1"');
    // one of the two confirmed: how many are left, not a level that is not everyone's
    const mixed = byMatch([
      absent("m2", "Dos", { status: "PROBABLE" }),
      absent("m1", "Uno", { status: "CONFIRMED" }),
    ])[0]!;
    const all = words(await wrap(<MatchNewsCard group={mixed} now={NOW} />));
    expect(all).toContain("2 bajas en Atlético Cordillera Uno y Dos 1 por confirmar");
    // everything it has is on the card: there is no «Ver las 2 noticias»
    expect(all).not.toContain("Ver las");
    setLocale("en");
    expect(words(await wrap(<MatchNewsCard group={group} now={NOW} />))).toContain(
      "1 out and 1 doubt at Real Altiplano",
    );
  });

  test("a side with rumours and nothing else says that nothing is confirmed, and names nobody", async () => {
    const group = byMatch([
      absent("r1", "Rumoreado", { status: "RUMOR" }),
      absent("r2", "Otro", { status: "RUMOR", kind: "doubtful", assertion: "doubtful" }),
    ])[0]!;
    const page = words(await wrap(<MatchNewsCard group={group} now={NOW} />));
    expect(page).toContain(
      "Nada confirmado en Atlético Cordillera 2 rumores de bajas o dudas Ver las 2 noticias",
    );
    expect(page).not.toContain("Rumoreado");
  });

  test("a rumour of the rest is told only where there is nothing else to say of the match", async () => {
    const rumour = entry("z1", "2026-12-01T17:00:00Z", {
      fixture: 7,
      kind: "coach",
      player: null,
      status: "RUMOR",
    });
    const card = async (list: Entry[]) =>
      words(await wrap(<MatchNewsCard group={byMatch(list)[0]!} now={NOW} />));
    expect(await card([rumour])).toContain("Titular z1 Rumor");
    const beside = await card([rumour, absent("a1", "Viktor Lund")]);
    expect(beside).not.toContain("Titular z1");
    expect(beside).toContain("Ver las 2 noticias");
  });

  test("each player once, whatever the outlets call him: the surest version stands, and nobody else is lost", () => {
    const list = [
      absent("p1", "K. Landa", { status: "RUMOR", kind: "doubtful", assertion: "doubtful" }),
      absent("p2", "Kevin Landa"),
      absent("p3", "Kévin Landa", { status: "RUMOR", assertion: "available" }),
      absent("p4", "Kevin Landa", { side: "away" }),
      absent("p5", "Óscar Landa"),
      entry("p6", "2026-12-01T12:00:00Z", { fixture: 8, player: "Kevin Landa", own: false }),
      // what he said is another piece of news, not who plays
      absent("p7", "Kevin Landa", { kind: "news", type: "statement", assertion: "info" }),
    ];
    expect(each(list).map((e) => e.item.id)).toEqual(["p2", "p4", "p5", "p6", "p7"]);
    // of two as sure, the one more outlets tell; then the newest
    const newer = entry("n2", "2026-12-01T16:00:00Z", { fixture: 7, player: "Uno", own: false });
    const older = absent("n1", "Uno");
    expect(each([older, newer]).map((e) => e.item.id)).toEqual(["n2"]);
    older.item.claims[0]!.sources.push({ ...older.item.claims[0]!.sources[0]!, name: "otro.es" });
    expect(each([older, newer]).map((e) => e.item.id)).toEqual(["n1"]);
  });

  test("the names: three, and the rest counted; four are said whole", () => {
    const of = (n: number) =>
      namesOf(Array.from({ length: n }, (_, i) => absent(`n${i}`, `J${i}`)));
    expect(of(4)).toBe("J0, J1, J2 y J3");
    expect(of(6)).toBe("J0, J1, J2 y 3 más");
  });

  test("what opens the page is something that happened: never a rumour, an absence, what somebody said or context", () => {
    const at = "2026-12-01T17:30:00Z";
    const coach = entry("k", "2026-12-01T09:00:00Z", { kind: "coach", player: null });
    expect(leadOf([...items.slice(1), coach])?.item.id).toBe("k");
    expect(leadOf([entry("r", at, { kind: "coach", status: "RUMOR" }), coach])?.item.id).toBe("k");
    const context = entry("w", at, { kind: "weather", player: null });
    context.item.relevance = "low";
    expect(leadOf([context, coach])?.item.id).toBe("k");
    // nothing but absences: the page opens on the matches
    expect(leadOf(items.slice(1))).toBeNull();
  });

  test("the topics there are, in their order", () => {
    expect(topicsOf(items)).toEqual([
      { topic: "plays", count: 6 },
      { topic: "changes", count: 1 },
      { topic: "said", count: 1 },
    ]);
  });

  test("UX-475: two leagues of one name are told with their country, and the search finds them by it", async () => {
    const of = (id: string, country: string) => {
      const e = entry(id, "2026-12-01T10:00:00Z", { competition: "Premier League" });
      return { ...e, match: { ...e.match, competition_country: country } };
    };
    const two = [of("e1", "England"), of("e3", "Egypt")];
    const page = words(
      await wrap(
        <>
          {byMatch(two).map((g) => (
            <MatchNewsCard key={g.match.fixture_id} group={g} now={NOW} />
          ))}
        </>,
      ),
    );
    expect(page).toContain("Premier League · Inglaterra");
    expect(page).toContain("Premier League · Egipto");
    expect(two.filter((e) => matchesQuery(e, "egipto")).map((e) => e.item.id)).toEqual(["e3"]);
  });
});

describe("the search and the sections", () => {
  test("it folds accents and case and looks at teams, player, competition, headline, summary and sources", () => {
    const e = entry("s1", "2026-12-01T10:00:00Z", {
      player: "Éder Álvarez",
      source: { name: "Radio Cancha", tier: "media" },
    });
    expect(fold("Atlético")).toBe("atletico");
    expect(matchesQuery(e, "atletico cordillera")).toBe(true);
    expect(matchesQuery(e, "ALVAREZ")).toBe(true);
    expect(matchesQuery(e, "liga andina")).toBe(true);
    expect(matchesQuery(e, "radio cancha")).toBe(true);
    expect(matchesQuery(e, "resumen de s1")).toBe(true);
    expect(matchesQuery(e, "titular s1")).toBe(true);
    expect(matchesQuery(e, "boca juniors")).toBe(false);
    expect(matchesQuery(e, "   ")).toBe(true);
  });

  test("monograms and hues depend only on the name", () => {
    expect(monogram("Atlético Cordillera")).toBe("AC");
    expect(monogram("Junior")).toBe("JU");
    expect(hueOf("Junior")).toBe(hueOf("Junior"));
    expect(hueOf("Junior")).toBeGreaterThanOrEqual(0);
    expect(hueOf("Junior")).toBeLessThan(360);
  });

  test("the outlets of the items, each once", () => {
    const items = [
      entry("o1", "2026-12-01T10:00:00Z", { source: { name: "Club A", tier: "club" } }),
      entry("o2", "2026-12-01T10:00:00Z", { source: { name: "Club A", tier: "club" } }),
      entry("o3", "2026-12-01T10:00:00Z", { source: { name: "Diario", tier: "media" } }),
    ];
    expect(sourceNames(items)).toEqual(["Club A", "Diario"]);
  });
});

describe("the parts", async () => {
  const e = entry("p1", "2026-12-01T17:40:00Z", { status: "CONFIRMED" });

  const crests = {
    home_id: 1,
    away_id: 2,
    home_logo: "https://media.api-sports.io/football/teams/1.png",
    away_logo: "https://media.api-sports.io/football/teams/2.png",
  };

  test("the lead: its match, the news as its title, who says it and the way to it; without crests, the app's shield with the initials", async () => {
    const html = await wrap(<LeadCard entry={e} now={NOW} />);
    const page = words(html);
    expect(page).toContain("Titular p1 Resumen de p1");
    expect(page).toContain("Según fc.de");
    expect(page).toContain("Leer en fc.de");
    expect(html).toContain('rel="noopener noreferrer"');
    expect(html).toContain('href="/news/item/1/p1"');
    expect(html).not.toContain("<img");
    expect(html).toContain('data-has-logo="false"');
    const withCrests = { ...e, match: { ...e.match, ...crests } };
    const drawn = await wrap(<LeadCard entry={withCrests} now={NOW} />);
    expect(drawn).toContain('src="/media/football/teams/1.s.png"');
    expect(drawn).toContain('src="/media/football/teams/2.s.png"');
  });

  test("a line has the crest of the team it is about, never borrowed from the other", async () => {
    const line = (over: Partial<TodayNewsItem["match"]>, side: "home" | "away" = "home") =>
      wrap(
        <Timeline
          entries={[
            { ...entry("p1", "2026-12-01T17:40:00Z", { side }), match: { ...e.match, ...over } },
          ]}
          now={NOW}
        />,
      );
    expect(await line(crests)).toContain('src="/media/football/teams/1.png"');
    expect(await line(crests)).not.toContain("teams/2.png");
    expect(await line(crests, "away")).toContain('src="/media/football/teams/2.png"');
    const bare = await line({ ...crests, away_logo: null }, "away");
    expect(bare).not.toContain("<img");
    expect(bare).toContain('data-initials="RA"');
    // away from its match's card, the line says which match it is of
    expect(words(bare)).toContain("Atlético Cordillera – Real Altiplano");
  });

  test("the levels, in words and folded", async () => {
    const legend = await wrap(<Legend />);
    expect(legend).toMatch(/^<details(?![^>]* open)/);
    for (const word of ["Confirmado", "Probable", "Contradictorio", "Rumor"])
      expect(legend).toContain(word);
  });

  test("the search and the chips are labelled and the chosen section is checked", async () => {
    const box = (value: string, filters = 0) =>
      wrap(
        <SearchBox
          value={value}
          onChange={() => {}}
          filters={filters}
          filtersOpen={false}
          onFilters={() => {}}
        />,
      );
    const search = await box("");
    expect(search).toContain('role="search"');
    expect(search).toContain("Equipo, jugador o tema");
    expect(search).not.toContain("news-search-clear");
    expect(await box("kiel")).toContain("news-search-clear");
    // the filters are beside it, with how many are on
    expect(search).toMatch(/aria-expanded="false"[^>]*data-testid="news-filters-toggle"/);
    expect(await box("", 2)).toContain("Filtros · 2");
    const chips = await wrap(
      <SectionChips
        label="Elegir un tema"
        options={[
          { key: "all", label: "Todas" },
          { key: "mine", label: "Tus equipos" },
        ]}
        value="mine"
        onChange={() => {}}
      />,
    );
    expect(chips).toContain('role="radiogroup"');
    expect(chips.match(/aria-checked="true"/g)?.length).toBe(1);
  });

  test("the monogram is a coloured box with letters", async () => {
    const html = await wrap(<Monogram name="Real Altiplano" />);
    expect(html).toContain("RA");
    expect(html).toContain("aria-hidden");
  });
});

describe("the words", () => {
  test("every key is in both languages and English reads in English", () => {
    const keys = (n: unknown, p = ""): string[] =>
      Object.entries(n as Record<string, unknown>).flatMap(([k, v]) =>
        typeof v === "string" ? [`${p}${k}`] : keys(v, `${p}${k}.`),
      );
    expect(keys(NEWSFRONT_CATALOG.en)).toEqual(keys(NEWSFRONT_CATALOG.es));
    setLocale("en");
    expect(tf("newsfront.matches.title")).toBe("By match");
    setLocale("es");
    expect(tf("newsfront.matches.title")).toBe("Por partido");
  });
});
