/// <reference types="bun" />
/**
 * The news of football that is of no match (IA-585; contract C-06; UX-552): the page's own words for how sure it is and for what kind it is, in both
 * languages; PrediGol's words in the reader's language, and saying so where they are only in Spanish; the face the site already shows of whom it
 * is about; every outlet once, with only plain web addresses made links; and a story withdrawn at a request shown as such.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type {
  StoryCard,
  StoryDetail,
  StoryEntity,
  StoryFront,
  StoryLevel,
  StoryNewsType,
} from "@/lib/api/v1/types_stories";
import type { Entry } from "./front";
import { NewsFeedPage, toldAbove } from "./NewsFeedPage";
import { StoryBody, StoryResult } from "./StoryPage";
import { StoriesBlock, StoryLead, StoryList } from "./StoryParts";
import {
  certaintyOf,
  facesOf,
  headlineOf,
  initials,
  kindOf,
  lineOfHit,
  namedBy,
  newsOfFront,
  outletsOf,
  restsOn,
  safeUrl,
} from "./stories";

const NOW = Date.parse("2026-12-27T18:00:00Z");
const LEVELS: StoryLevel[] = ["oficial", "dos_origenes", "declaracion", "un_medio", "rumor"];
const KINDS: StoryNewsType[] = [
  "transfer",
  "absence",
  "coach",
  "discipline",
  "statement",
  "stakes",
  "institutional",
  "schedule",
  "opinion",
];
const missing = (reason = "sin_datos") => ({ missing_reason: reason }) as never;
const M = "https://media.api-sports.io/football";

const who = (
  type: StoryEntity["type"],
  id: number,
  name: string,
  over: Partial<StoryEntity> = {},
): StoryEntity => ({
  type,
  id,
  name,
  role: "protagonista",
  method: "alias",
  confidence: 1,
  image_url: `${M}/${type}s/${id}.png`,
  ...over,
});

const source = (name: string, at: string | null, url = `https://${name}/nota`) => ({
  name,
  author: missing("pendiente_derechos"),
  published_at: at ?? missing(),
  published_day_only: false,
  known_at: "2026-12-27T17:00:00Z",
  url,
});

function card(over: Partial<StoryCard> = {}): StoryCard {
  return {
    id: "st-gen-1",
    headline_es: "Iker Lleras deja Envigado y firma con el Celta",
    summary_es: "El delantero llega por tres años, según dos diarios.",
    headline_en: "Iker Lleras leaves Envigado and signs for Celta",
    summary_en: "The forward joins for three years, two papers say.",
    category: "fichajes",
    level: "dos_origenes",
    warnings: [],
    sources_count: 2,
    latest_at: "2026-12-27T16:00:00Z",
    sources: [
      source("diario.example", "2026-12-27T16:00:00Z"),
      source("radio.example", "2026-12-27T09:00:00Z"),
      source("diario.example", "2026-12-27T11:00:00Z", "https://diario.example/antes"),
    ],
    entities: [
      who("player", 41, "I. Lleras"),
      who("team", 7, "Envigado"),
      who("team", 9, "Celta", { role: "mencionado" }),
      who("coach", 3, "R. Salas"),
    ],
    image: { kind: "monograma" },
    news_type: "transfer",
    ...over,
  };
}

const detail = (over: Partial<StoryDetail> = {}): StoryDetail => ({
  ...card(),
  essentials_es: "El delantero llega por tres años, según dos diarios.",
  essentials_en: "The forward joins for three years, two papers say.",
  level_explanation_es: "",
  match_impact: missing("no_aplica"),
  timeline: [],
  related: {
    items: [
      { id: "st-gen-2", headline_es: "Envigado busca otro delantero", level: "rumor" },
      { id: "st-gen-3", headline_es: missing(), level: "un_medio" },
    ],
  } as never,
  rights_notice_es: "",
  ...over,
});

const front = (over: Partial<StoryFront> = {}): StoryFront => ({
  lead_story: card(),
  breaking: { items: [] } as never,
  mine: { items: [] } as never,
  featured: { items: [] } as never,
  counts: [],
  window_hours: 72,
  order_version: "front-v2",
  ...over,
});

async function render(node: React.ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <>{node}</> }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}
const flat = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

afterEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});

describe("in words", () => {
  test("how sure it is, with the page's own words; what somebody said is neither", () => {
    expect(LEVELS.map((level) => certaintyOf({ level }))).toEqual([
      "CONFIRMED",
      "CONFIRMED",
      null,
      "PROBABLE",
      "RUMOR",
    ]);
    expect(certaintyOf({ level: missing() })).toBeNull();
    expect(kindOf({ level: "declaracion" })).toBe("Declaración");
    expect(kindOf({ level: "rumor" })).toBeNull();
  });

  test("what it rests on and what kind it is, whole in both languages", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      const rests = [1, 3].flatMap((n) =>
        LEVELS.map((level) => restsOn({ level, sources_count: n })),
      );
      const kinds = KINDS.map((news_type) => kindOf({ news_type, level: "un_medio" }));
      for (const text of [...rests, ...kinds]) {
        expect(text).toBeTruthy();
        expect(text).not.toMatch(/stories\.|\{/);
      }
      expect(new Set(kinds).size).toBe(KINDS.length);
    }
  });

  test("three outlets that tell what one of them found are still one", () => {
    expect(restsOn({ level: "un_medio", sources_count: 1 })).toBe(
      "Lo cuenta un solo medio. Falta que alguien más lo confirme.",
    );
    expect(restsOn({ level: "un_medio", sources_count: 3 })).toBe(
      "Lo cuentan 3 medios, pero la noticia viene de uno solo. Falta que alguien más la confirme.",
    );
  });

  test("PrediGol's own in the reader's language; in Spanish, and saying so, where there is no other", () => {
    expect(headlineOf(card())).toEqual({
      text: "Iker Lleras deja Envigado y firma con el Celta",
      lang: undefined,
    });
    setLocale("en");
    expect(headlineOf(card())).toEqual({
      text: "Iker Lleras leaves Envigado and signs for Celta",
      lang: undefined,
    });
    const { headline_en: _, ...old } = card();
    expect(headlineOf(old)?.lang).toBe("es");
    expect(headlineOf({ headline_es: missing(), headline_en: missing() })).toBeNull();
  });
});

describe("whose face", () => {
  test("the player's with his club's crest; the club's alone; none where the site knows nobody", () => {
    expect(facesOf(card())).toMatchObject({ player: { id: 41 }, team: { id: 7 } });
    const club = card({
      entities: [who("team", 7, "Envigado"), who("player", 5, "X", { role: "mencionado" })],
    });
    expect(facesOf(club)).toMatchObject({ player: null, team: { id: 7 } });
    expect(facesOf({ entities: [] })).toEqual({ player: null, team: null });
  });

  test("on the page, the photo and the crest of the site; without them, the sign of its kind", async () => {
    const html = await render(<StoryList lines={[card()]} now={NOW} />);
    expect(html).toContain("players/41");
    expect(html).toContain("teams/7");
    const none = await render(
      <StoryList
        lines={[
          lineOfHit({
            story_id: "st-gen-9",
            headline_es: "La liga cambia su calendario",
            level: "oficial",
            category: "actualidad",
            sources_count: 1,
            latest_at: "2026-12-27T15:00:00Z",
            news_type: "schedule",
          }),
        ]}
        now={NOW}
      />,
    );
    expect(none).toContain('data-of="kind"');
    expect(none).not.toContain("<img");
    expect(flat(none)).toContain("La liga cambia su calendario Confirmado Calendario hace 3 h");
  });

  test("the teams and the players it names have a page; a coach, not yet", () => {
    expect(namedBy(card()).map((n) => `${n.type} ${n.id}`)).toEqual([
      "player 41",
      "team 7",
      "team 9",
    ]);
  });
});

describe("the front", () => {
  test("what opens it and the rest, each once and with a title of its own", () => {
    const other = card({ id: "st-gen-2" });
    const got = newsOfFront(
      front({
        featured: { items: [card(), other] } as never,
        breaking: {
          items: [other, card({ id: "st-gen-3", headline_es: missing(), headline_en: missing() })],
        } as never,
        mine: { items: [other] } as never,
      }),
    );
    expect(got.lead?.id).toBe("st-gen-1");
    expect(got.rest.map((c) => c.id)).toEqual(["st-gen-2"]);
    expect(got.mine.map((c) => c.id)).toEqual(["st-gen-2"]);
    expect(newsOfFront(missing())).toEqual({ lead: null, rest: [], mine: [] });
    expect(newsOfFront(front({ lead_story: missing() })).lead).toBeNull();
  });

  test("the first with its sentence and who tells it, first the one who told it first; six more and the rest on a tap", async () => {
    const rest = Array.from({ length: 8 }, (_, i) =>
      card({ id: `st-gen-${i + 10}`, headline_es: `Noticia ${i + 1}` }),
    );
    const text = flat(await render(<StoriesBlock lead={card()} rest={rest} now={NOW} />));
    expect(text).toContain("Actualidad");
    expect(text).toContain("El delantero llega por tres años, según dos diarios.");
    expect(text).toContain("Según radio.example y diario.example");
    expect(text).toContain("Noticia 6");
    expect(text).not.toContain("Noticia 7");
    expect(text).toContain("Ver 2 noticias más");
    const seven = flat(await render(<StoriesBlock lead={card()} rest={rest.slice(1)} now={NOW} />));
    expect(seven).toContain("Noticia 8");
    expect(seven).not.toContain("más noticias");
    expect(await render(<StoriesBlock lead={null} rest={[]} now={NOW} />)).not.toContain("section");
  });

  test("a story its team's next match carries too is told once", () => {
    const entry = (headline_es: string | null) =>
      ({ item: { headline_es, headline_en: null } }) as Entry;
    expect(toldAbove(entry("Iker Lleras deja Envigado y firma con el Celta"), [card()])).toBe(true);
    expect(toldAbove(entry("Otra cosa"), [card(), null])).toBe(false);
    expect(toldAbove(entry(null), [card()])).toBe(false);
  });
});

describe("its page", () => {
  test("the news, what it rests on, each outlet once from the first that told it, and whom it is about", async () => {
    const html = await render(<StoryBody story={detail()} now={NOW} />);
    const text = flat(html);
    for (const words of [
      "Iker Lleras deja Envigado y firma con el Celta",
      "Confirmado Fichajes hace 2 h",
      "Leer en radio.example",
      "Lo cuentan dos medios que no dependen uno del otro.",
      "Más sobre ellos Envigado busca otro delantero Rumor",
    ])
      expect(text).toContain(words);
    expect(html.match(/data-testid="item-source"/g)).toHaveLength(2);
    expect(html.indexOf("radio.example/nota")).toBeLessThan(html.indexOf("diario.example/antes"));
    expect(html.match(/data-testid="story-named"/g)).toHaveLength(3);
    expect(html).toContain('href="/players/41"');
    expect(html).toContain('href="/teams/9"');
    expect(html).toContain('rel="noopener noreferrer"');
  });

  test("on an English page, in English", async () => {
    setLocale("en");
    const text = flat(await render(<StoryBody story={detail()} now={NOW} />));
    expect(text).toContain("Iker Lleras leaves Envigado and signs for Celta");
    expect(text).toContain("The forward joins for three years, two papers say.");
    expect(text).not.toContain("El delantero");
    const { essentials_en: _a, summary_en: _b, ...old } = detail();
    const html = await render(<StoryBody story={old} now={NOW} />);
    expect(html).toContain('lang="es"');
    expect(flat(html)).toContain("(in Spanish)");
  });

  test("only a plain web address is made a link", async () => {
    expect(safeUrl("javascript:alert(1)")).toBeNull();
    expect(safeUrl("nada")).toBeNull();
    expect(safeUrl("https://diario.example/x")).toBe("https://diario.example/x");
    const story = detail({ sources: [source("diario.example", null, "javascript:alert(1)")] });
    expect(outletsOf(story)).toMatchObject([{ name: "diario.example", url: null }]);
    const html = await render(<StoryBody story={story} now={NOW} />);
    expect(html).not.toContain("javascript:");
    expect(flat(html)).toContain("Sin enlace público");
  });

  test("withdrawn, under review or not there: it says which, and nothing of it", async () => {
    const said = async (data: Parameters<typeof StoryResult>[0]["data"]) =>
      flat(await render(<StoryResult data={data} />));
    expect(await said({ missing_reason: "retirado_por_derechos" })).toContain(
      "se retiró a petición",
    );
    expect(await said({ missing_reason: "pendiente_derechos" })).toContain("está en revisión");
    expect(await said(null)).toContain("No encontramos esta noticia");
  });

  test("a story with no title of its own opens nothing", async () => {
    const none = card({ headline_es: missing(), headline_en: missing() });
    expect(flat(await render(<StoryLead card={none} now={NOW} />))).toBe("");
  });
});

describe("the page", () => {
  const FEED = { items: [], total: 0, matches: 0, counts: {}, next_offset: null, suggested: false };
  const page = (on: boolean, given: StoryFront | null) => {
    const client = new QueryClient();
    client.setQueryData(["v1", "news-feed", "match", false], {
      pages: [{ status: "empty", data: FEED, reason: null, meta: {} }],
      pageParams: [0],
    });
    if (given)
      client.setQueryData(["v1", "stories", "front"], {
        status: "ok",
        data: { view: "portada", front: given },
        reason: null,
        meta: {},
      });
    return render(
      <AuthContextForTests.Provider value={{ user: { news_feed: true, news_v2: on } } as never}>
        <QueryClientProvider client={client}>
          <NewsFeedPage />
        </QueryClientProvider>
      </AuthContextForTests.Provider>,
    ).then(flat);
  };

  test("the news of football open it, under a subtitle that says so, on a day without matches too", async () => {
    const text = await page(
      true,
      front({
        featured: { items: [card({ id: "st-gen-2", headline_es: "Otra noticia" })] } as never,
      }),
    );
    expect(text).toContain("Lo que pasa en el fútbol y lo que dice la prensa");
    expect(text).toContain("Filtros Actualidad Iker Lleras deja Envigado");
    expect(text).toContain("Otra noticia");
    expect(text).toContain("No hay noticias de los próximos partidos por ahora.");
  });

  test("closed, or with none, the page is the one it was", async () => {
    for (const text of [
      await page(false, front()),
      await page(true, front({ lead_story: missing() })),
    ]) {
      expect(text).toContain(
        "Lo que dice la prensa de los próximos partidos, resumido por nosotros.",
      );
      expect(text).not.toContain("Actualidad");
      expect(text).not.toContain("Iker Lleras");
    }
  });
});

test("two letters for a name, without its articles", () => {
  expect(initials("Atlético Nacional")).toBe("AN");
  expect(initials("Junior")).toBe("JU");
  expect(initials("FC de la")).toBe("");
});
