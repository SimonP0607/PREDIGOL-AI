/// <reference types="bun" />
/**
 * One news item's page (maqueta 09): the pure reading of the item (sources, official ones, order, related) and what the page
 * says - the summary and the dates, the four levels with the current one marked, why, each source with its link, the match, who
 * it is about and the match's other news. Never an article's text, title or picture.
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
import { NewsCard } from "./NewsCard";
import {
  confirmedByList,
  distinctSources,
  firstLink,
  itemOf,
  itemPath,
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

  test("finds the item and writes its address", () => {
    expect(itemOf([it1], "a1")).toBe(it1);
    expect(itemOf([it1], "zz")).toBeNull();
    expect(itemPath(55, "a 1")).toBe("/news/item/55/a%201");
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
  });
});

describe("the page of an item", () => {
  test("says the essentials, the levels, the sources, the match and who it is about", async () => {
    const html = await wrap(
      <ItemBody
        item={item("a1", "2026-11-21T13:26:00Z")}
        match={MATCH}
        related={[item("b", "2026-11-21T14:00:00Z", "PROBABLE")]}
        fixtureId="55"
      />,
    );
    expect(html).toContain("Titular a1");
    // the initial stays with its surname (UX-448)
    expect(html).toContain(
      '<span class="whitespace-nowrap">J. Ramírez</span> está en la lista de convocados.',
    );
    expect(html).toContain("Lo esencial");
    expect(html.match(/data-testid="item-level"/g)).toHaveLength(4);
    expect(html).toContain('data-current="true"');
    expect(html).toContain("Por qué «");
    expect(html).toContain("Se apoya en 2 fuentes distintas.");
    expect(html).toContain("1 es del club, la liga o fuente oficial.");
    expect(html.match(/data-testid="item-source"/g)).toHaveLength(2);
    expect(html).toContain("https://club.example/lista");
    expect(html).toContain('rel="noopener noreferrer"');
    expect(html).toContain("Sin página pública");
    expect(html).toContain("Cómo afecta al partido");
    expect(html).toContain("Atlético Cordillera – Real Altiplano");
    expect(html).toContain('href="/teams/7"');
    expect(html).toContain("De quién habla");
    expect(html).toContain("Cómo se fue sabiendo");
    expect(html).toContain("Noticias relacionadas");
    expect(html).toContain('href="/news/item/55/b"');
    expect(html).toContain('data-testid="item-rights"');
    expect(html).not.toContain("<img");
  });

  test("confirmed by the match's official list and by no official source: it says so (UX-480)", async () => {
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
    expect(listed).toContain("La confirma la alineación o la convocatoria oficial del partido.");
    expect(listed).not.toContain("Ninguna es oficial.");
    expect(await page(told("PROBABLE", "unknown"))).toContain("Ninguna es oficial.");
  });

  test("without the match it still reads, and a lone source has no timeline", async () => {
    const lone = item("a1", "2026-11-21T13:26:00Z");
    lone.claims[0]!.sources = [lone.claims[0]!.sources[0]!];
    const html = await wrap(<ItemBody item={lone} match={null} related={[]} fixtureId="55" />);
    expect(html).toContain("Titular a1");
    expect(html).not.toContain("Cómo afecta al partido");
    expect(html).not.toContain("Cómo se fue sabiendo");
    expect(html).not.toContain("Noticias relacionadas");
    expect(html).toContain("Se apoya en 1 fuente.");
  });

  test("a contradiction shows each version with its own sources and marks that level", async () => {
    const c = item("k", "2026-11-21T13:26:00Z", "CONTRADICTORY");
    c.claims = [
      { ...c.claims[0]!, text: "Dice que juega." },
      {
        ...c.claims[0]!,
        text: "Dice que no juega.",
        sources: [{ ...c.claims[0]!.sources[1]!, name: "Otro medio" }],
      },
    ];
    const html = await wrap(<ItemBody item={c} match={MATCH} related={[]} fixtureId="55" />);
    expect(html.match(/data-testid="item-version"/g)).toHaveLength(2);
    expect(html).toContain("Dice que juega.");
    expect(html).toContain("Dice que no juega.");
    expect(html).toContain("Versión 2");
  });

  test("an outdated item adds its own level to the four", async () => {
    const o = item("o", "2026-11-19T13:26:00Z", "OUTDATED");
    const html = await wrap(<ItemBody item={o} match={MATCH} related={[]} fixtureId="55" />);
    expect(html.match(/data-testid="item-level"/g)).toHaveLength(5);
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
    expect(html).toContain("The essentials");
    expect(html).toContain("Level of confirmation");
    expect(html).toContain("It rests on 2 distinct sources.");
  });
});

describe("lámina 09 and 10 (UX-304)", () => {
  test("the headline is the page's title in display size and the two actions share the row", async () => {
    const html = await wrap(
      <ItemBody
        item={item("a1", "2026-11-21T13:26:00Z")}
        match={MATCH}
        related={[]}
        fixtureId="55"
      />,
    );
    expect(html).toMatch(/<h1 class="[^"]*md:text-\[1\.75rem\][^"]*">Titular a1<\/h1>/);
    expect(html).toContain("flex-1 items-center justify-center");
  });

  test("a search result's way into the item sits inside its card", async () => {
    const html = await wrap(
      <NewsCard item={item("a1", "2026-11-21T13:26:00Z")} action={<a href="/x">Abrir</a>} />,
    );
    const card = html.slice(
      html.indexOf('data-testid="news-card"'),
      html.lastIndexOf("</article>"),
    );
    expect(card).toContain('href="/x"');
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
