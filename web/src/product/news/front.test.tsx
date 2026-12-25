/// <reference types="bun" />
/**
 * Noticias' front page (maqueta 08, UX-260): the layout puts each item in one block only, never a rumour as the banner or the
 * lead; the search folds accents; the sections are the front, the latest, the reader's teams and the busiest competitions;
 * the parts draw monograms (no third-party picture), the levels in words and the figures of the front. Both languages.
 */
import { beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { NewsKind, NewsStatus, TodayNewsItem } from "@/lib/api/v1/types_news";
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import {
  fold,
  hueOf,
  frontOf,
  layoutOf,
  matchesQuery,
  monogram,
  officialSources,
  sectionKey,
  sourceNames,
  topCompetitions,
} from "./front";
import {
  Banner,
  Legend,
  LeadCard,
  Monogram,
  Origin,
  SearchBox,
  TeamRow,
  Timeline,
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
  } = {},
): TodayNewsItem {
  return {
    match: {
      fixture_id: Number(id.replace(/\D/g, "")) || 1,
      kickoff_at: "2026-12-01T20:00:00Z",
      status_group: "scheduled",
      home: extra.home ?? "Atlético Cordillera",
      away: extra.away ?? "Real Altiplano",
      competition: extra.competition ?? "Liga Andina",
    },
    item: {
      id,
      kind: extra.kind ?? "injury",
      status: extra.status ?? "PROBABLE",
      relevance: "medium",
      team: { id: 1, name: extra.home ?? "Atlético Cordillera", side: "home" },
      player: extra.player === undefined ? "J. Ramírez" : extra.player,
      claims: [
        {
          text: `Resumen de ${id}`,
          lang: "es",
          assertion: "out",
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
      headline_es: `Titular ${id}`,
      headline_en: `Headline ${id}`,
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

describe("the layout of the front", () => {
  const many = [
    entry("a1", "2026-12-01T17:50:00Z", { status: "CONFIRMED" }),
    entry("a2", "2026-12-01T17:40:00Z"),
    entry("a3", "2026-12-01T17:30:00Z"),
    entry("a4", "2026-12-01T17:20:00Z", { competition: "Copa", kind: "suspension" }),
    entry("a5", "2026-12-01T17:10:00Z", { competition: "Copa" }),
    entry("a6", "2026-12-01T17:00:00Z", { kind: "transfer", status: "RUMOR" }),
    entry("a7", "2026-12-01T16:50:00Z", { competition: "Copa", kind: "doubtful" }),
    entry("a8", "2026-12-01T16:40:00Z"),
    entry("a9", "2026-12-01T16:30:00Z"),
    entry("a10", "2026-12-01T16:20:00Z", { kind: "lineup" }),
    entry("a11", "2026-12-01T16:10:00Z", { competition: "Copa" }),
    entry("a12", "2026-12-01T16:00:00Z"),
  ];

  test("each item is in one block only, and the banner and the lead are never a rumour", () => {
    const layout = layoutOf(many);
    const ids = [
      layout.lead,
      layout.banner,
      ...layout.recent,
      ...layout.competitions.flatMap((c) => c.items),
      ...layout.absences,
      ...layout.kinds.flatMap((k) => k.items),
    ]
      .filter((e): e is TodayNewsItem => e !== null)
      .map((e) => e.item.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(layout.lead?.item.id).toBe("a1");
    expect(layout.banner?.item.id).toBe("a2");
    expect(layout.recent.map((e) => e.item.id)).toEqual(["a3", "a4", "a5", "a6", "a7", "a8"]);
    // the recent ones are newest first
    const at = layout.recent.map((e) => Date.parse(e.item.published_at!));
    expect([...at].sort((x, y) => y - x)).toEqual(at);
  });

  test("what somebody said is neither the banner nor «Última hora», however new; alone, it is the front (UX-496)", () => {
    const said = entry("s1", "2026-12-01T18:00:00Z", { status: "CONFIRMED", kind: "news" });
    said.item.news_type = "statement";
    const layout = layoutOf([said, ...many]);
    expect(layout.lead?.item.id).toBe("a1");
    expect(layout.banner?.item.id).toBe("a2");
    expect(layout.recent[0]?.item.id).toBe("s1");
    const { lead, breaking, rest } = frontOf([said, ...many]);
    expect(lead?.item.id).toBe("a1");
    expect(breaking.map((e) => e.item.id)).not.toContain("s1");
    expect(rest.map((e) => e.item.id)).toContain("s1");
    expect(layoutOf([said]).lead?.item.id).toBe("s1");
  });

  test("a rumour is never the banner or the lead; with only rumours there is neither", () => {
    const only = [entry("r1", "2026-12-01T17:00:00Z", { status: "RUMOR" })];
    const layout = layoutOf(only);
    expect(layout.lead).toBeNull();
    expect(layout.banner).toBeNull();
    expect(layout.recent.map((e) => e.item.id)).toEqual(["r1"]);
  });

  test("absences are the availability kinds; the kinds are transfers, line-ups and coaches; competitions the busiest", () => {
    const layout = layoutOf(many, {
      recent: 1,
      competition: 2,
      competitions: 2,
      absences: 5,
      kind: 3,
    });
    expect(
      layout.absences.every((e) => ["injury", "suspension", "doubtful"].includes(e.item.kind)),
    ).toBe(true);
    expect(layout.competitions.length).toBeGreaterThan(0);
    expect(topCompetitions(many, 2)).toEqual(["Liga Andina", "Copa"]);
    // without competition blocks the kinds take what is left
    const kinds = layoutOf(many, {
      recent: 1,
      competition: 2,
      competitions: 0,
      absences: 5,
      kind: 3,
    });
    expect(kinds.kinds.map((k) => k.kind)).toEqual(["transfer", "lineup"]);
  });

  test("UX-475: two leagues of one name are two blocks, each with its country, and the search finds them by it", () => {
    const of = (id: string, at: string, country: string) => {
      const e = entry(id, at, { competition: "Premier League" });
      return { ...e, match: { ...e.match, competition_country: country } };
    };
    const items = [
      of("e1", "2026-12-01T10:00:00Z", "England"),
      of("e2", "2026-12-01T11:00:00Z", "England"),
      of("e3", "2026-12-01T12:00:00Z", "Egypt"),
    ];
    expect(topCompetitions(items)).toEqual([
      "Premier League · Inglaterra",
      "Premier League · Egipto",
    ]);
    expect(items.filter((e) => matchesQuery(e, "egipto")).map((e) => e.item.id)).toEqual(["e3"]);
  });

  test("an empty or short feed fills fewer blocks and breaks nothing", () => {
    const layout = layoutOf([]);
    expect(layout).toEqual({
      banner: null,
      lead: null,
      recent: [],
      competitions: [],
      absences: [],
      kinds: [],
    });
    const one = layoutOf([entry("z", "2026-12-01T10:00:00Z")]);
    expect(one.lead?.item.id).toBe("z");
    expect(one.banner).toBeNull();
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

  test("the section key is stable", () => {
    expect(sectionKey({ kind: "front" })).toBe("front");
    expect(sectionKey({ kind: "competition", name: "Copa" })).toBe("competition:Copa");
  });

  test("monograms and hues depend only on the name", () => {
    expect(monogram("Atlético Cordillera")).toBe("AC");
    expect(monogram("Junior")).toBe("JU");
    expect(hueOf("Junior")).toBe(hueOf("Junior"));
    expect(hueOf("Junior")).toBeGreaterThanOrEqual(0);
    expect(hueOf("Junior")).toBeLessThan(360);
  });

  test("the figures of the origin count outlets once and the official ones apart", () => {
    const items = [
      entry("o1", "2026-12-01T10:00:00Z", { source: { name: "Club A", tier: "club" } }),
      entry("o2", "2026-12-01T10:00:00Z", { source: { name: "Club A", tier: "club" } }),
      entry("o3", "2026-12-01T10:00:00Z", { source: { name: "Diario", tier: "media" } }),
    ];
    expect(sourceNames(items)).toEqual(["Club A", "Diario"]);
    expect(officialSources(items)).toBe(1);
  });
});

describe("the parts", async () => {
  const e = entry("p1", "2026-12-01T17:40:00Z", { status: "CONFIRMED" });

  test("the lead has its own graphic; without crests it draws the app's shield with the initials of both teams", async () => {
    const html = await wrap(<LeadCard entry={e} now={NOW} />);
    expect(html).toContain('data-testid="news-lead-graphic"');
    expect(html).not.toContain("<img");
    expect(html).toContain('data-has-logo="false"');
    // the lead's 64 px crests carry the canvas's three-letter code
    expect(html).toContain('data-initials="ACO"');
    expect(html).toContain('data-initials="RAL"');
    expect(html).toContain("Titular p1");
    expect(html).toContain("Resumen de p1");
    expect(html).toContain('rel="noopener noreferrer"');
  });

  test("the lead, the team row and the match link draw each team's own crest when the server gave it", async () => {
    const withCrests: TodayNewsItem = {
      ...e,
      match: {
        ...e.match,
        home_id: 1,
        away_id: 2,
        home_logo: "https://media.api-sports.io/football/teams/1.png",
        away_logo: "https://media.api-sports.io/football/teams/2.png",
      },
    };
    const lead = await wrap(<LeadCard entry={withCrests} now={NOW} />);
    expect(lead).toContain('src="/media/football/teams/1.png"');
    expect(lead).toContain('src="/media/football/teams/2.png"');
    expect(lead).not.toContain('data-initials="ACO"');
    // the lead shows each crest twice: on its graphic and on the link to the match, home first
    expect(lead.split('src="/media/football/teams/1.png"').length - 1).toBe(2);
    // the row of a team that hosts shows the home crest; one that visits, the away one
    const hosts = await wrap(<TeamRow entry={withCrests} now={NOW} />);
    expect(hosts).toContain('src="/media/football/teams/1.png"');
    expect(hosts).not.toContain("teams/2.png");
    const visits = await wrap(
      <TeamRow
        entry={{
          ...withCrests,
          item: { ...withCrests.item, team: { id: 2, name: "Real Altiplano", side: "away" } },
        }}
        now={NOW}
      />,
    );
    expect(visits).toContain('src="/media/football/teams/2.png"');
    expect(visits).not.toContain("teams/1.png");
  });

  test("a crest the server did not give is never borrowed from the other team", async () => {
    const onlyHome: TodayNewsItem = {
      ...e,
      match: {
        ...e.match,
        home_logo: "https://media.api-sports.io/football/teams/1.png",
        away_logo: null,
      },
    };
    const html = await wrap(<LeadCard entry={onlyHome} now={NOW} />);
    expect(html).toContain('data-initials="RA"');
    expect(html.match(/<img/g)?.length).toBe(2); // the home crest, on the graphic and on the link
  });

  test("a timeline line names the match with a crest per team, and keeps both names when there is none", async () => {
    const withCrests: TodayNewsItem = {
      ...e,
      match: {
        ...e.match,
        home_logo: "https://media.api-sports.io/football/teams/1.png",
        away_logo: "https://media.api-sports.io/football/teams/2.png",
      },
    };
    const html = await wrap(<Timeline entries={[withCrests]} now={NOW} />);
    expect(html).toContain('data-testid="news-match-line"');
    expect(html).toContain('src="/media/football/teams/1.png"');
    expect(html).toContain('src="/media/football/teams/2.png"');
    const bare = await wrap(<Timeline entries={[e]} now={NOW} />);
    expect(bare).not.toContain("<img");
    expect(bare).toContain("Atlético Cordillera");
    expect(bare).toContain("Real Altiplano");
  });

  test("the banner says «Última hora» and leads to the item's page", async () => {
    const html = await wrap(<Banner entry={e} now={NOW} />);
    expect(html).toContain("Última hora");
    expect(html).toContain("Titular p1");
    expect(html).toContain("/news/item/");
  });

  test("a team row says whether the team hosts or visits and shows its crest", async () => {
    const html = await wrap(<TeamRow entry={e} now={NOW} />);
    expect(html).toContain("recibe a Real Altiplano");
    expect(html).toContain('data-testid="news-crest"');
    const away = {
      ...e,
      item: { ...e.item, team: { id: 2, name: "Real Altiplano", side: "away" as const } },
    };
    expect(await wrap(<TeamRow entry={away} now={NOW} />)).toContain(
      "visita a Atlético Cordillera",
    );
  });

  test("the legend gives the four levels in words and the origin its figures", async () => {
    const legend = await wrap(<Legend />);
    for (const word of ["Confirmado", "Probable", "Contradictorio", "Rumor"])
      expect(legend).toContain(word);
    const origin = await wrap(<Origin total={144} entries={[e]} />);
    expect(origin).toContain("144");
    expect(origin).toContain("De dónde sale la portada de hoy");
  });

  test("the search and the chips are labelled and the chosen section is checked", async () => {
    const search = await wrap(<SearchBox value="" onChange={() => {}} />);
    expect(search).toContain('role="search"');
    expect(search).toContain("Equipo, jugador o tema");
    expect(search).not.toContain("news-search-clear");
    expect(await wrap(<SearchBox value="kiel" onChange={() => {}} />)).toContain(
      "news-search-clear",
    );
    const chips = await wrap(
      <SectionChips
        label={tf("newsfront.sections.label")}
        options={[
          { key: "front", label: "Portada" },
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
    expect(tf("newsfront.sections.breaking")).toBe("Latest");
    expect(tf("newsfront.origin.title")).toBe("Where today's front page comes from");
    setLocale("es");
    expect(tf("newsfront.sections.breaking")).toBe("Última hora");
  });
});
