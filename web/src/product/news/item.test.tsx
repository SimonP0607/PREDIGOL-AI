/// <reference types="bun" />
/**
 * One news item's page (maqueta 09; UX-509): the pure reading of the item (sources, official ones, order, related) and what the page
 * says - the news as its title, how sure it is and what that rests on, each source once with its time and its link, the match and the
 * team, and the match's other news. Never an article's text, title or picture.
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
import type { MatchSummary } from "@/lib/api/v1/types";
import type { NewsItem, NewsStatus, NewsTier } from "@/lib/api/v1/types_news";
import { ItemBody } from "./ItemPage";
import {
  confirmedByList,
  distinctSources,
  firstLink,
  itemOf,
  officialCount,
  relatedOf,
  timelineOf,
} from "./item";
import { NEWSITEM_CATALOG, t } from "./itemText";

function item(id: string, at: string, status: NewsStatus = "CONFIRMED"): NewsItem {
  return {
    id,
    kind: "lineup",
    status,
    relevance: "high",
    team: { id: 7, name: "Atlético Cordillera", side: "home" },
    player: "J. Ramírez",
    claims: [
      {
        text: "J. Ramírez está en la lista de convocados.",
        lang: "es",
        assertion: "starts",
        sources: [
          {
            name: "Atlético Cordillera",
            tier: "club",
            url: "https://club.example/lista",
            published_at: "2026-11-21T13:20:00Z",
            published_day_only: false,
          },
          {
            name: "Diario Ejemplo",
            tier: "media",
            url: null,
            published_at: "2026-11-21T12:55:00Z",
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
  };
}

const MATCH = {
  id: 55,
  kickoff_at: "2026-12-01T23:00:00Z",
  home: { id: 7, name: "Atlético Cordillera" },
  away: { id: 8, name: "Real Altiplano" },
  competition: { id: 3, name: "Liga Andina" },
} as unknown as MatchSummary;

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

describe("reading an item", () => {
  const it1 = item("a1", "2026-11-21T13:26:00Z");

  test("finds the item", () => {
    expect(itemOf([it1], "a1")).toBe(it1);
    expect(itemOf([it1], "zz")).toBeNull();
  });

  test("sources: each outlet once, the official ones counted, the first link", () => {
    const dup = {
      ...it1,
      claims: [it1.claims[0]!, { ...it1.claims[0]!, sources: [it1.claims[0]!.sources[0]!] }],
    };
    expect(distinctSources(dup)).toHaveLength(2);
    expect(officialCount(it1)).toBe(1);
    expect(firstLink(it1)?.name).toBe("Atlético Cordillera");
    expect(firstLink({ ...it1, claims: [] })).toBeNull();
  });

  test("a source with a page replaces the same outlet without one", () => {
    const first = it1.claims[0]!;
    const withoutUrl = {
      ...it1,
      claims: [
        { ...first, sources: [{ ...first.sources[0]!, url: null }] },
        { ...first, sources: [first.sources[0]!] },
      ],
    };
    expect(distinctSources(withoutUrl)[0]?.url).toBe("https://club.example/lista");
  });

  test("the timeline goes oldest first and the undated last", () => {
    const undated = {
      ...it1.claims[0]!.sources[1]!,
      name: "Radio",
      published_at: null,
    };
    const x = {
      ...it1,
      claims: [{ ...it1.claims[0]!, sources: [undated, ...it1.claims[0]!.sources] }],
    };
    expect(timelineOf(x).map((s) => s.name)).toEqual([
      "Diario Ejemplo",
      "Atlético Cordillera",
      "Radio",
    ]);
  });

  test("related: the others of the match, newest first, never the outdated, capped", () => {
    const list = [
      it1,
      item("b", "2026-11-21T14:00:00Z"),
      item("c", "2026-11-21T15:00:00Z", "OUTDATED"),
      item("d", "2026-11-21T16:00:00Z"),
      item("e", "2026-11-21T17:00:00Z"),
      item("f", "2026-11-21T18:00:00Z"),
    ];
    expect(relatedOf(list, "a1").map((i) => i.id)).toEqual(["f", "e", "d"]);
    expect(relatedOf(list, "a1", 1)).toHaveLength(1);
    // what others say of the same player opens the list, however old: the match's own shows one version of each (UX-509)
    const other = (id: string, player: string, at: string) => ({ ...item(id, at), player });
    const mixed = [
      item("one", "2026-12-01T10:00:00Z"),
      other("new", "Luis Vega", "2026-12-01T17:00:00Z"),
      other("same", "Juan Ramírez", "2026-11-28T10:00:00Z"),
    ];
    expect(relatedOf(mixed, "one").map((i) => i.id)).toEqual(["same", "new"]);
  });
});

const words = (html: string) =>
  html
    .replace(/<!-- -->/g, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ");

describe("the page of an item", () => {
  test("the news, how sure it is, each source once and in the order they told it, the match, the team and the rest of its news", async () => {
    const html = await wrap(
      <ItemBody
        item={item("a1", "2026-11-21T13:26:00Z")}
        match={MATCH}
        related={[item("b", "2026-11-21T14:00:00Z", "PROBABLE")]}
        fixtureId="55"
      />,
    );
    expect(html).toMatch(/<h1 class="[^"]*md:text-\[1\.75rem\][^"]*">Titular a1<\/h1>/);
    // the initial stays with its surname (UX-448)
    expect(html).toContain(
      '<span class="whitespace-nowrap">J. Ramírez</span> está en la lista de convocados.',
    );
    const page = words(html);
    expect(page).toContain("Qué tan segura es Confirmado Lo dice una fuente oficial");
    expect(page).toContain("La cuentan 2 fuentes. 1 es del club, la liga o fuente oficial.");
    // its own level alone, not the four
    expect(page).not.toMatch(/Rumor|Contradictorio/);
    expect(html.match(/data-testid="item-source"/g)).toHaveLength(2);
    expect(html.indexOf("Diario Ejemplo")).toBeLessThan(
      html.lastIndexOf('href="https://club.example/lista"'),
    );
    expect(page).toContain("Diario Ejemplo 21 nov 07:55 · Sin enlace público");
    expect(page).toContain("Leer en Atlético Cordillera");
    expect(html).toContain('rel="noopener noreferrer"');
    expect(page).toContain("Atlético Cordillera – Real Altiplano");
    expect(html).toContain('href="/matches/55#news"');
    expect(html).toContain('href="/teams/7"');
    expect(page).toContain("Más noticias de este partido Titular b Probable");
    expect(html).toContain('href="/news/item/55/b"');
    expect(html).toContain('data-testid="item-rights"');
    expect(html).not.toContain("<img");
  });

  test("confirmed by the match's official list: it does not say that none is official (UX-480)", async () => {
    const told = (status: NewsStatus, ...tiers: NewsTier[]): NewsItem => {
      const x = item("a1", "2026-11-21T13:26:00Z", status);
      const source = x.claims[0]!.sources[1]!;
      x.claims[0]!.sources = tiers.map((tier, i) => ({ ...source, name: `Fuente ${i}`, tier }));
      return x;
    };
    expect(confirmedByList(told("CONFIRMED", "unknown"))).toBe(true);
    expect(confirmedByList(told("CONFIRMED", "media", "unknown"))).toBe(true);
    // two outlets, or an official source, are the reason themselves; and only a confirmed one is confirmed
    expect(confirmedByList(told("CONFIRMED", "media", "journalist"))).toBe(false);
    expect(confirmedByList(told("CONFIRMED", "club"))).toBe(false);
    expect(confirmedByList(told("PROBABLE", "unknown"))).toBe(false);
    const page = async (x: NewsItem) =>
      wrap(<ItemBody item={x} match={null} related={[]} fixtureId="55" />);
    const listed = await page(told("CONFIRMED", "unknown"));
    expect(listed).toContain("La cuenta 1 fuente.");
    expect(listed).not.toContain("Ninguna es oficial.");
    expect(await page(told("PROBABLE", "unknown"))).toContain("Ninguna es oficial.");
  });

  test("what confirms it, when the server says it: one reason and not the three that could be (UX-539)", async () => {
    const page = async (by: NewsItem["confirmed_by"], tier: NewsTier, status?: NewsStatus) => {
      const x = item("a1", "2026-11-21T13:26:00Z", status ?? "CONFIRMED");
      x.claims[0]!.sources = [{ ...x.claims[0]!.sources[0]!, tier }];
      return words(
        await wrap(
          <ItemBody
            item={{ ...x, confirmed_by: by ?? null }}
            match={null}
            related={[]}
            fixtureId="55"
          />,
        ),
      );
    };
    const list = await page("list", "media");
    expect(list).toContain("La lista oficial del partido no lo nombra. La cuenta 1 fuente.");
    expect(list).not.toContain("Ninguna es oficial.");
    const official = await page("official", "media");
    expect(official).toContain("o la alineación oficial del partido. La cuenta 1 fuente.");
    expect(official).not.toContain("Ninguna es oficial."); // the line-up is, though no outlet of it is
    expect(await page("media", "media")).toContain(
      "Lo cuentan dos medios independientes o más. La cuenta 1 fuente. Ninguna es oficial.",
    );
    // before the server said it, and what is not confirmed, as they were
    expect(await page(null, "media")).toContain(
      "Lo dice una fuente oficial con fecha, la alineación",
    );
    expect(await page("media", "media", "PROBABLE")).toContain("falta que se confirme.");
  });

  test("without the match and without other news it still reads", async () => {
    const lone = item("a1", "2026-11-21T13:26:00Z");
    lone.claims[0]!.sources = [lone.claims[0]!.sources[0]!];
    const html = await wrap(<ItemBody item={lone} match={null} related={[]} fixtureId="55" />);
    expect(html).toContain("Titular a1");
    expect(html).not.toContain('data-testid="item-match"');
    expect(html).not.toContain('data-testid="item-related"');
    expect(html).toContain("La cuenta 1 fuente.");
  });

  test("a contradiction shows what each side says, with its own sources, and none of them as the title", async () => {
    const c = item("k", "2026-11-21T13:26:00Z", "CONTRADICTORY");
    c.headline_es = null;
    c.claims = [
      { ...c.claims[0]!, text: "Dice que juega." },
      {
        ...c.claims[0]!,
        assertion: "out",
        text: "Dice que no juega.",
        sources: [{ ...c.claims[0]!.sources[1]!, name: "Otro medio" }],
      },
    ];
    const html = await wrap(<ItemBody item={c} match={MATCH} related={[]} fixtureId="55" />);
    const page = words(html);
    expect(html.match(/data-testid="item-version"/g)).toHaveLength(2);
    expect(page).toContain("Las fuentes no coinciden sobre J. Ramírez (Atlético Cordillera)");
    expect(page).toContain("Qué dice cada fuente Titular Dice que juega.");
    expect(page).toContain("Fuera de la alineación Dice que no juega.");
  });

  test("English words", async () => {
    setLocale("en");
    const html = await wrap(
      <ItemBody
        item={item("a1", "2026-11-21T13:26:00Z")}
        match={MATCH}
        related={[]}
        fixtureId="55"
      />,
    );
    const page = words(html);
    expect(page).toContain("How sure it is Confirmed");
    expect(page).toContain("2 sources say it. 1 is the club, the league or an official source.");
    expect(page).toContain("Who says it");
    expect(page).toContain("(in Spanish)");
  });
});

describe("the words", () => {
  test("both languages have the same keys", () => {
    const keys = (o: Record<string, unknown>, p = ""): string[] =>
      Object.entries(o).flatMap(([k, v]) =>
        typeof v === "string" ? [p + k] : keys(v as Record<string, unknown>, `${p}${k}.`),
      );
    expect(keys(NEWSITEM_CATALOG.en)).toEqual(keys(NEWSITEM_CATALOG.es));
    expect(t("newsitem.back")).toBe("Noticias");
  });
});
