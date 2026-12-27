/// <reference types="bun" />
/**
 * «Sin noticia nueva» (IA-572, UX-525): who was out for an earlier match and has had no news since is told apart from the news of this one, in
 * the server's own two sentences, under the crest of his team and with who said it that day; also when the match has no news at all. It is
 * never counted as news, and nothing is drawn while the API sends nobody.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Envelope } from "@/lib/api/v1/types";
import type { CarriedAbsence, MatchNews, NewsItem, NewsSource } from "@/lib/api/v1/types_news";
import { NewsView } from "./NewsTab";

setLocale("es");
afterEach(() => setLocale("es"));

const NOW = Date.parse("2026-12-26T18:00:00Z");
const TEAMS = { home: { name: "Valencia" }, away: { name: "Betis" } };
const source = (name: string): NewsSource =>
  ({
    name,
    tier: "media",
    url: `https://${name}/x`,
    published_at: "2026-12-19T10:00:00Z",
    published_day_only: false,
  }) as NewsSource;

const one = (side: "home" | "away", player: string, sources: NewsSource[]): CarriedAbsence => ({
  team: { id: side === "home" ? 1 : 2, name: side === "home" ? "Valencia" : "Betis", side },
  player,
  kind: "injury",
  last_word_on: "2026-12-19",
  rival: "Getafe",
  missed_squads: 2,
  sources,
  text_es: "Fue baja por lesión el 19 de diciembre. Desde entonces no hay noticia nueva.",
  text_en: "Out injured on 19 December. No new word since.",
});

const NEWS = {
  id: "n1",
  kind: "injury",
  status: "CONFIRMED",
  relevance: "high",
  team: { id: 1, name: "Valencia", side: "home" },
  player: "Baba Diocou",
  claims: [
    { text: "Baba Diocou es baja.", lang: "es", assertion: "out", sources: [source("sport.es")] },
  ],
  published_at: "2026-12-26T10:00:00Z",
  published_day_only: false,
  seen_at: "2026-12-26T10:05:00Z",
} as unknown as NewsItem;

function tab(items: NewsItem[], carried: CarriedAbsence[] | null | undefined) {
  const envelope = {
    status: items.length ? "ok" : "empty",
    reason: null,
    data: { fixture_id: 7, items, counts: {}, search: null, carried },
  } as unknown as Envelope<MatchNews | null>;
  return renderToStaticMarkup(
    <NewsView load={{ status: "success", envelope }} now={NOW} teams={TEAMS} />,
  );
}

const LIST = [
  one("home", "Marco Vidal", [source("superdeporte.es")]),
  one("away", "Luis Prado", []),
  one("away", "Joel Ruano", [source("marca.com")]),
];
const block = (html: string) => html.slice(html.indexOf('data-testid="news-unheard"'));

describe("who was out for an earlier match and nobody speaks of", () => {
  test("apart from the news and not counted among them, folded, each under his team", () => {
    const html = tab([NEWS], LIST);
    expect(html).toContain("1 noticia");
    expect(html).toMatch(/<details class="group" data-testid="news-unheard">/);
    const own = block(html);
    expect(own).toContain("Sin noticia nueva");
    expect(own.match(/data-testid="news-unheard-player"/g)).toHaveLength(3);
    expect(own.indexOf("Marco Vidal")).toBeLessThan(own.indexOf("Betis"));
    expect(own).toContain("Fue baja por lesión el 19 de diciembre.");
    for (const label of ["Confirmado", "Probable", "Rumor"]) expect(own).not.toContain(label);
  });

  test("who said it that day, and nothing of the source when none did", () => {
    const own = block(tab([NEWS], LIST));
    expect(own.match(/data-testid="news-source"/g)).toHaveLength(2);
    expect(own).toContain("superdeporte.es");
  });

  test("open when the match has no news of its own", () => {
    const html = tab([], LIST);
    expect(html).toContain('data-testid="news-empty"');
    expect(html).toMatch(/<details class="group" open="" data-testid="news-unheard">/);
  });

  test("in English, the server's English", () => {
    setLocale("en");
    const own = block(tab([NEWS], LIST));
    expect(own).toContain("No new word");
    expect(own).toContain("Out injured on 19 December.");
  });

  test("nobody, the switch off or an older API: nothing is drawn", () => {
    for (const none of [[], null, undefined])
      expect(tab([NEWS], none)).not.toContain("news-unheard");
  });
});
