/// <reference types="bun" />
/**
 * The news cards (plan UX, A10; section 27): every status with its label and its explanation in both languages (the status
 * reads without the colour); the headline from the kind and its protagonist - a contradiction by its topic, taking neither
 * side -; the time relative, a day-only date as the source's own day, or when PrediGol saw it; PrediGol's own summary, or a
 * sentence from the card's facts when it could not be sent - never empty -, labelled «(in Spanish)» on an English page; the
 * groups of the order; and each card's seven elements, the link in a new tab without the opener, the exact sentence when
 * there is no coverage and the owner's switch said, never hidden.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import esMatch from "@/locales/es/match.json";
import enMatch from "@/locales/en/match.json";
import type { Envelope } from "@/lib/api/v1/types";
import type {
  MatchNews,
  NewsItem,
  NewsSearch,
  NewsStatus,
  TodayNews,
  TodayNewsItem,
} from "@/lib/api/v1/types_news";
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRouter,
} from "@tanstack/react-router";
import { NewsBlock, type TodayNewsQuery } from "@/product/home/NewsBlock";
import type { FollowReason } from "@/lib/api/v1/types_today";
import {
  byTopic,
  emptyText,
  headline,
  homeNews,
  layoutOfTab,
  pressAbsences,
  relation,
  searchLine,
  shownInSpanish,
  summaryLang,
  statusHelp,
  statusLabel,
  summary,
  whenText,
} from "./news";
import { NewsView } from "./NewsTab";

const NOW = Date.parse("2026-10-25T18:00:00Z");
const STATUSES: NewsStatus[] = ["CONFIRMED", "PROBABLE", "CONTRADICTORY", "RUMOR", "OUTDATED"];

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => {
  setLocale("es");
  setTimeZone("UTC");
});

let next = 1;
function item(over: Partial<NewsItem> = {}): NewsItem {
  return {
    id: `n${next++}`,
    kind: "injury",
    status: "PROBABLE",
    relevance: "high",
    team: { id: 1, name: "Tenerife", side: "home" },
    player: "Baba Diocou",
    claims: [
      {
        text: "Según Sport, Baba Diocou es baja por lesión para este partido.",
        lang: "es",
        assertion: "out",
        sources: [
          {
            name: "sport.es",
            tier: "media",
            url: "https://www.sport.es/es/noticias/1",
            published_at: "2026-10-25T15:00:00Z",
            published_day_only: false,
          },
        ],
      },
    ],
    published_at: "2026-10-25T15:00:00Z",
    published_day_only: false,
    seen_at: "2026-10-25T16:00:00Z",
    ...over,
  };
}

function text(html: string): string {
  return html
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, "&")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function ok(items: NewsItem[], search?: NewsSearch | null): Envelope<MatchNews | null> {
  return {
    status: items.length ? "ok" : "empty",
    data: {
      fixture_id: 7,
      items,
      counts: { CONFIRMED: 0, PROBABLE: 0, CONTRADICTORY: 0, RUMOR: 0, OUTDATED: 0 },
      ...(search === undefined ? {} : { search }),
    },
    reason: items.length ? null : "No verified news relevant to this match.",
    meta: {},
  } as unknown as Envelope<MatchNews | null>;
}

test("a kind or a relevance this page has no word for yet leaves the card whole: «Noticia», and no chip (UX-495)", () => {
  const odd = item({ kind: "statement" as never, relevance: "none" as never });
  const html = renderToStaticMarkup(
    <NewsView load={{ status: "success", envelope: ok([odd, item()]) }} now={NOW} />,
  );
  const said = text(html);
  expect(said).toContain("Noticia");
  expect(said).toContain("Baba Diocou");
  expect(said).not.toContain("match.news");
  expect(html).not.toContain('data-relevance="none"');
  expect(html.match(/data-testid="news-relevance"/g)).toHaveLength(1);
});

describe("the status, in words", () => {
  test("every status has its label and its explanation, in Spanish and in English", () => {
    const es = STATUSES.map((s) => [statusLabel(s), statusHelp(s)]);
    expect(es.map(([label]) => label)).toEqual([
      "Confirmado",
      "Probable",
      "Contradictorio",
      "Rumor",
      "Desactualizado",
    ]);
    setLocale("en");
    const en = STATUSES.map((s) => [statusLabel(s), statusHelp(s)]);
    expect(en.map(([label]) => label)).toEqual([
      "Confirmed",
      "Probable",
      "Contradictory",
      "Rumour",
      "Outdated",
    ]);
    for (const [label, help] of [...es, ...en]) {
      expect(label?.length).toBeGreaterThan(3);
      expect(help?.length).toBeGreaterThan(30);
      expect(help).not.toContain("match.news");
    }
    expect(statusHelp("RUMOR")).toContain("not take it as a fact");
  });

  test("a card shows its status as text, with the explanation for a tap and for a screen reader", () => {
    const html = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([item({ status: "RUMOR" })]) }}
        now={NOW}
      />,
    );
    expect(html).toContain('data-status="RUMOR"');
    expect(text(html)).toContain("Rumor");
    expect(html).toContain(`data-hint="${statusHelp("RUMOR")}"`);
    expect(html).toContain('class="sr-only"');
  });
});

describe("the headline, the time and the summary", () => {
  test("the kind and its protagonist; a contradiction by its topic; the team alone; nobody", () => {
    expect(headline(item())).toBe("Baja por lesión · Baba Diocou (Tenerife)");
    const both = item({
      status: "CONTRADICTORY",
      kind: "suspension",
      claims: [
        { ...item().claims[0]!, assertion: "available" },
        { ...item().claims[0]!, assertion: "out" },
      ],
    });
    expect(headline(both)).toBe("Sanción · Baba Diocou (Tenerife)");
    expect(headline(item({ player: null }))).toBe("Baja por lesión · Tenerife");
    expect(headline(item({ player: null, team: null, kind: "news" }))).toBe("Noticia");
    setLocale("en");
    expect(headline(item())).toBe("Out injured · Baba Diocou (Tenerife)");
  });

  test("relative; a day-only date is the source's own day, never the evening before in America; or when PrediGol saw it", () => {
    expect(whenText(item(), NOW)).toBe("Publicada hace 3 h");
    const dayOnly = { published_at: "2026-10-24T00:00:00Z", published_day_only: true };
    const day = whenText(dayOnly, NOW);
    expect(day).toStartWith("Publicada el ");
    expect(day).toContain("24 oct");
    expect(day).not.toContain("23");
    expect(
      whenText(
        { published_at: null, published_day_only: false, seen_at: "2026-10-25T16:00:00Z" },
        NOW,
      ),
    ).toBe("Vista por PrediGol hace 2 h");
  });

  test("PrediGol's own summary; when it could not be sent, a sentence from the card's facts - never empty", () => {
    const own = item();
    expect(summary(own, own.claims[0]!)).toBe(
      "Según Sport, Baba Diocou es baja por lesión para este partido.",
    );
    const unsent = { ...own.claims[0]!, text: null };
    expect(summary(own, unsent)).toBe("Baba Diocou (Tenerife) no jugará, según sport.es.");
    expect(summary({ player: null, team: own.team }, unsent)).toBe(
      "Tenerife tendrá bajas, según sport.es.",
    );
    expect(summary({ player: null, team: null }, { ...unsent, sources: [] })).toBe(
      "el equipo tendrá bajas, según una fuente.",
    );
    setLocale("en");
    expect(summary(own, { ...unsent, assertion: "doubtful" })).toBe(
      "Baba Diocou (Tenerife) is doubtful, according to sport.es.",
    );
  });

  test("the card's own headline and the English summary (A11) in their language, the words of A10 otherwise", () => {
    const own = item({
      headline_es: "Baba Diocou, baja por lesión",
      headline_en: "Baba Diocou out injured",
    });
    const translated = {
      ...own.claims[0]!,
      text_en: "According to Sport, Baba Diocou is out injured.",
    };
    expect(headline(own)).toBe("Baba Diocou, baja por lesión");
    expect(summary(own, translated)).toBe(own.claims[0]!.text!);
    expect(summaryLang(translated)).toBe("es");
    setLocale("en");
    expect(headline(own)).toBe("Baba Diocou out injured");
    expect(headline(item({ headline_es: "Solo en español" }))).toBe(
      "Out injured · Baba Diocou (Tenerife)",
    );
    expect(summary(own, translated)).toBe("According to Sport, Baba Diocou is out injured.");
    expect(shownInSpanish(translated)).toBe(false);
    expect(summaryLang(translated)).toBeUndefined();
    const html = renderToStaticMarkup(
      <NewsView
        load={{
          status: "success",
          envelope: ok([{ ...own, claims: [translated] }]),
        }}
        now={NOW}
      />,
    );
    expect(text(html)).toContain("According to Sport, Baba Diocou is out injured.");
    expect(text(html)).toContain("Baba Diocou out injured");
    expect(text(html)).not.toContain("(in Spanish)");
  });

  test("the Spanish summary is labelled on an English page, and only there", () => {
    const claim = item().claims[0]!;
    expect(shownInSpanish(claim)).toBe(false);
    setLocale("en");
    expect(shownInSpanish(claim)).toBe(true);
    expect(shownInSpanish({ ...claim, text: null })).toBe(false);
    const html = renderToStaticMarkup(
      <NewsView load={{ status: "success", envelope: ok([item()]) }} now={NOW} />,
    );
    expect(text(html)).toContain("(in Spanish)");
    expect(html).toContain('lang="es"');
  });
});

describe("the order and where else they show", () => {
  const HOME = { id: 1, name: "Tenerife", side: "home" } as const;
  const AWAY = { id: 2, name: "Zaragoza", side: "away" } as const;
  const ids = (list: NewsItem[]) => list.map((i) => i.id);

  test("each side with its own: who plays, the coach and the squad, what they say; a confirmed statement never before a probable absence (UX-496)", () => {
    // as the API sends them: confirmed first, whatever they are about
    const list = [
      item({ id: "said", kind: "news", news_type: "statement", status: "CONFIRMED", team: HOME }),
      item({ id: "bench", kind: "coach", news_type: "coach", status: "CONFIRMED", team: AWAY }),
      item({ id: "out", status: "PROBABLE", team: HOME }),
      item({ id: "in", kind: "lineup", status: "PROBABLE", team: AWAY }),
      item({ id: "signed", kind: "transfer", news_type: "transfer", team: HOME }),
      item({ id: "ground", kind: "schedule", team: null, player: null }),
      item({ id: "both", status: "CONTRADICTORY", team: HOME }),
      item({ id: "talk", kind: "news", news_type: "statement", status: "RUMOR", team: AWAY }),
      item({ id: "old", status: "OUTDATED", team: HOME }),
    ];
    const all = layoutOfTab(list);
    expect([ids(all.home), ids(all.away), ids(all.match)]).toEqual([
      ["out", "both", "signed", "said"],
      ["in", "bench"],
      ["ground"],
    ]);
    expect([ids(all.rumor), ids(all.outdated)]).toEqual([["talk"], ["old"]]);
    // the chips add up to the tab's count
    expect(all.topics).toEqual([
      { topic: "plays", count: 4 },
      { topic: "changes", count: 2 },
      { topic: "said", count: 2 },
      { topic: "rest", count: 1 },
    ]);
    expect(all.topics.reduce((n, x) => n + x.count, 0)).toBe(list.length);
    // one topic: its cards of both sides and its rumours, and nothing else
    const said = layoutOfTab(list, "said");
    expect([
      ids(said.home),
      ids(said.away),
      ids(said.match),
      ids(said.rumor),
      ids(said.outdated),
    ]).toEqual([["said"], [], [], ["talk"], []]);
    // a topic a newer answer does not have any more: all of them
    const gone = layoutOfTab([item({ id: "one" })], "said");
    expect([gone.topic, ids(gone.home)]).toEqual([null, ["one"]]);
  });

  test("a statement is «Declaración» and a contract «Plantilla»; a type without a name of its own keeps its kind's", () => {
    const claims = [{ ...item().claims[0]!, assertion: "info" as const }];
    const said = item({ kind: "news", news_type: "statement", player: null, claims });
    expect(headline({ ...said, person: "Hugo Salinas" })).toBe(
      "Declaración · Hugo Salinas (Tenerife)",
    );
    expect(headline({ ...said, person: "Hugo Salinas" }, true)).toBe("Declaración · Hugo Salinas");
    expect(headline(said, true)).toBe("Declaración");
    expect(headline(said)).toBe("Declaración · Tenerife");
    expect(relation(said)).toBe("Declaración · equipo local");
    expect(
      headline(
        item({ kind: "transfer", news_type: "transfer", player: null, person: "R. Manaj", claims }),
      ),
    ).toBe("Plantilla · R. Manaj (Tenerife)");
    expect(headline(item({ kind: "transfer", player: null, claims }))).toBe("Fichaje · Tenerife");
    expect(headline(item({ kind: "news", news_type: "opinion", player: null, claims }))).toBe(
      "Noticia · Tenerife",
    );
    setLocale("en");
    expect(headline(said)).toBe("Statement · Tenerife");
  });

  test("where only two fit, who plays goes first: a confirmed statement does not take the place of a probable absence", () => {
    const list = [
      item({ id: "said", kind: "news", news_type: "statement", status: "CONFIRMED" }),
      item({ id: "bench", kind: "coach", news_type: "coach", status: "CONFIRMED" }),
      item({ id: "out", status: "PROBABLE" }),
      item({ id: "maybe", status: "RUMOR" }),
      item({ id: "in", kind: "lineup", status: "PROBABLE" }),
      item({ id: "old", status: "OUTDATED" }),
    ];
    expect(ids(byTopic(list))).toEqual(["out", "in", "bench", "said", "maybe", "old"]);
    expect(ids(list)[0]).toBe("said");
  });

  test("the tab: each team under its crest, the chips when there is more than one topic, and a team nobody writes about says so", () => {
    const teams = { home: { name: "Tenerife" }, away: { name: "Zaragoza" } };
    const view = (items: NewsItem[]) =>
      renderToStaticMarkup(
        <NewsView load={{ status: "success", envelope: ok(items) }} teams={teams} now={NOW} />,
      );
    const claims = [{ ...item().claims[0]!, assertion: "info" as const }];
    const said = item({ kind: "news", news_type: "statement", player: null, claims });
    const html = view([said, item(), item(), item({ status: "RUMOR" })]);
    const page = text(html);
    expect(page).toContain("Todas 4 Quién juega 3 Declaraciones 1");
    expect(page).toContain("Tenerife 3 Baja por lesión · Baba Diocou Probable");
    expect(page).toContain("Zaragoza 0 Nada de Zaragoza por ahora.");
    // under its team the title does not name it again; a rumour, apart from both, does
    expect(page.match(/Baba Diocou \(Tenerife\)/g)).toHaveLength(1);
    expect(html.indexOf("Declaración")).toBeGreaterThan(
      html.lastIndexOf("Baja por lesión · Baba Diocou<"),
    );
    expect(view([item(), item({ status: "RUMOR" })])).not.toContain('data-testid="news-topics"');
    // nothing about either side but something of the match: no empty sides
    const only = view([item({ kind: "schedule", team: null, player: null, claims })]);
    expect(text(only)).toContain("Del partido 1");
    expect(only).not.toContain('data-testid="news-side-empty"');
  });

  test("PrediGol's own headline keeps the kind of news beside it", () => {
    const html = renderToStaticMarkup(
      <NewsView
        load={{
          status: "success",
          envelope: ok([item({ headline_es: "El Tenerife pierde a su central" })]),
        }}
        now={NOW}
      />,
    );
    const page = text(html);
    expect(page).toContain("El Tenerife pierde a su central Probable");
    expect(page).toContain("Baja por lesión");
    expect(page).not.toContain("Lesión · equipo local");
  });

  test("Alineaciones gets the press's absences and doubts - never a rumour, an outdated item or a return", () => {
    const list = [
      item({ status: "CONFIRMED" }),
      item({ status: "RUMOR" }),
      item({ status: "OUTDATED" }),
      item({ kind: "doubtful", claims: [{ ...item().claims[0]!, assertion: "doubtful" }] }),
      item({ claims: [{ ...item().claims[0]!, assertion: "available" }] }),
      item({ kind: "lineup", claims: [{ ...item().claims[0]!, assertion: "starts" }] }),
    ];
    expect(pressAbsences(list).map((i) => [i.status, i.kind])).toEqual([
      ["CONFIRMED", "injury"],
      ["PROBABLE", "doubtful"],
    ]);
  });

  test("Inicio keeps the server's summary: confirmed, probable, then the one rumour, three at most", () => {
    const at = (status: NewsStatus, kickoff = "2026-10-26T01:00:00Z"): TodayNewsItem => ({
      match: {
        fixture_id: next++,
        kickoff_at: kickoff,
        status_group: "scheduled",
        home: "Nacional",
        away: "Millonarios",
        competition: "Liga BetPlay",
      },
      item: item({ status }),
    });
    const list = [
      at("RUMOR"),
      at("PROBABLE"),
      at("CONFIRMED", "2026-10-27T18:00:00Z"),
      at("PROBABLE"),
    ];
    const shown = homeNews(list);
    expect(shown.map((i) => i.item.status)).toEqual(["CONFIRMED", "PROBABLE", "PROBABLE"]);
    expect(homeNews(list, 2)).toHaveLength(2);
    expect(homeNews(list.slice(0, 2)).map((i) => i.item.status)).toEqual(["PROBABLE", "RUMOR"]);
  });
});

describe("what the section says", () => {
  test("each card has its seven elements, and the link opens the source in a new tab without the opener", () => {
    const html = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([item({ status: "CONFIRMED" })]) }}
        now={NOW}
      />,
    );
    const page = text(html);
    expect(page).toContain("Tenerife 1 Baja por lesión · Baba Diocou"); // its team, what it is and about whom
    expect(page).toContain("Fuente: sport.es · medio de comunicación"); // source and standing
    expect(page).toContain("Publicada hace 3 h"); // time
    expect(page).toContain("Según Sport, Baba Diocou es baja por lesión para este partido."); // own summary
    expect(page).toContain("Relevancia alta"); // relevance
    expect(page).toContain("Confirmado"); // status
    expect(page).toContain("Leer en la fuente"); // link
    expect(html).toContain('href="https://www.sport.es/es/noticias/1"');
    expect(html).toContain('target="_blank"');
    expect(html).toContain('rel="noopener noreferrer"');
  });

  test("a contradiction shows each claim with its own source", () => {
    const both = item({
      status: "CONTRADICTORY",
      kind: "suspension",
      claims: [
        {
          text: "Según As, Baba Diocou ya cumplió su sanción y está disponible para este partido.",
          lang: "es",
          assertion: "available",
          sources: [
            {
              name: "as.com",
              tier: "media",
              url: "https://as.com/2",
              published_at: null,
              published_day_only: false,
            },
          ],
        },
        {
          text: "Según Marca, Baba Diocou cumple sanción y no jugará este partido.",
          lang: "es",
          assertion: "out",
          sources: [
            {
              name: "marca.com",
              tier: "media",
              url: "https://www.marca.com/2",
              published_at: null,
              published_day_only: false,
            },
          ],
        },
      ],
    });
    const html = renderToStaticMarkup(
      <NewsView load={{ status: "success", envelope: ok([both]) }} now={NOW} />,
    );
    expect((html.match(/data-testid="news-claim"/g) ?? []).length).toBe(2);
    const page = text(html);
    expect(page).toContain("Disponible tras su sanción");
    expect(page).toContain("Baja por sanción");
    expect(page).toContain("Fuente: as.com · medio de comunicación");
    expect(page).toContain("Fuente: marca.com · medio de comunicación");
    expect(page).toContain(statusLabel("CONTRADICTORY"));
  });

  test("the rumours and the outdated fold away under verified news, and stay open when they are all there is", () => {
    const mixed = renderToStaticMarkup(
      <NewsView
        load={{
          status: "success",
          envelope: ok([
            item({ status: "PROBABLE" }),
            item({ status: "RUMOR" }),
            item({ status: "OUTDATED" }),
          ]),
        }}
        now={NOW}
      />,
    );
    expect(mixed).toMatch(/<details[^>]*data-testid="news-group-rumor"/);
    expect(mixed).toMatch(/<details[^>]*data-testid="news-group-outdated"/);
    expect(mixed).not.toMatch(/<details[^>]*open/);
    expect(mixed).toMatch(/<section[^>]*data-testid="news-side-home"/);
    const rumours = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([item({ status: "RUMOR" })]) }}
        now={NOW}
      />,
    );
    expect(rumours).not.toContain("<details");
    expect(rumours).toMatch(/<section[^>]*data-testid="news-group-rumor"/);
  });

  test("no coverage: not searched yet, searched with nothing found, or (unknown) nothing found; the owner's switch: said; a failure: its retry", () => {
    const unknown = text(
      renderToStaticMarkup(<NewsView load={{ status: "success", envelope: ok([]) }} />),
    );
    expect(unknown).toContain("No encontramos noticias relevantes para este partido.");
    expect(unknown).not.toContain("verificadas");
    const never = renderToStaticMarkup(
      <NewsView load={{ status: "success", envelope: ok([], { searched: "no" }) }} now={NOW} />,
    );
    expect(text(never)).toContain("Aún no se ha buscado ninguna noticia de este partido.");
    expect(never).toContain('data-searched="no"');
    expect(text(never)).not.toContain("No encontramos");
    const searched = renderToStaticMarkup(
      <NewsView
        load={{
          status: "success",
          envelope: ok([], {
            searched: "yes",
            last_searched_at: "2026-10-25T15:00:00Z",
            searches: 2,
            sources_read: 6,
          }),
        }}
        now={NOW}
      />,
    );
    expect(text(searched)).toContain(
      "Buscamos el 25 oct 10:00 y no encontramos noticias relevantes para este partido.",
    );
    expect(text(searched)).toContain("Última búsqueda hace 3 h · 6 fuentes leídas");
    const off = {
      status: "not_available",
      data: null,
      reason: "off",
      meta: {},
    } as unknown as Envelope<MatchNews | null>;
    expect(
      text(renderToStaticMarkup(<NewsView load={{ status: "success", envelope: off }} />)),
    ).toContain("Las noticias no están disponibles en este momento.");
    const failed = text(
      renderToStaticMarkup(
        <NewsView load={{ status: "error", error: new Error("x"), retry: () => {} }} />,
      ),
    );
    expect(failed).toContain("Reintentar");
    expect(failed).not.toContain("No encontramos noticias");
  });

  test("the header says when the match was last searched and how many pages were read (IA-016)", () => {
    const html = renderToStaticMarkup(
      <NewsView
        load={{
          status: "success",
          envelope: ok([item({ status: "RUMOR" })], {
            searched: "yes",
            last_searched_at: "2026-10-25T17:00:00Z",
            searches: 1,
            sources_read: 1,
          }),
        }}
        now={NOW}
      />,
    );
    expect(html).toContain('data-testid="news-search"');
    expect(text(html)).toContain("Última búsqueda hace 1 h · 1 fuente leída");
    expect(text(html)).not.toContain("verificad");
    expect(
      searchLine(
        { searched: "yes", last_searched_at: "2026-10-25T17:00:00Z", sources_read: null },
        NOW,
      ),
    ).toBe("Última búsqueda hace 1 h");
    expect(searchLine({ searched: "no" }, NOW)).toBe("Aún no se ha buscado");
    expect(searchLine({ searched: "unknown" }, NOW)).toBeNull();
    expect(searchLine(undefined, NOW)).toBeNull();
    const before = renderToStaticMarkup(
      <NewsView load={{ status: "success", envelope: ok([item()]) }} now={NOW} />,
    );
    expect(before).not.toContain('data-testid="news-search"'); // an API from before IA-016
    setLocale("en");
    expect(
      searchLine(
        { searched: "yes", last_searched_at: "2026-10-25T17:00:00Z", sources_read: 3 },
        NOW,
      ),
    ).toContain("3 sources read");
    expect(emptyText({ searched: "no" })).toBe(
      "This match has not been searched for news yet. We search on match day.",
    );
    expect(emptyText(null)).toBe("We found no news relevant to this match.");
  });

  test("a match not searched says exactly why, and promises a search only when one is planned (IA-263)", () => {
    setLocale("es");
    expect(emptyText({ searched: "no", plan: "outside_coverage" })).toContain(
      "hoy no entra en la cobertura diaria de noticias de PrediGol",
    );
    expect(emptyText({ searched: "no", plan: "outside_coverage" })).not.toContain(
      "Buscamos el día del partido",
    );
    const planned = {
      searched: "no",
      plan: "scheduled",
      planned_from: "2026-12-03T05:05:00Z",
    } as const;
    expect(emptyText(planned, Date.parse("2026-12-02T18:00:00Z"))).toContain(
      "La búsqueda empieza el",
    );
    // the hour has passed and nothing has run yet: no start is announced for a time already gone
    expect(emptyText(planned, Date.parse("2026-12-03T05:15:00Z"))).toBe(
      "Aún no se ha buscado ninguna noticia de este partido. Buscamos el día del partido.",
    );
    expect(emptyText({ searched: "no", plan: "kicked_off" })).toBe(
      "Este partido empezó sin que se buscaran noticias.",
    );
    // an older API without the plan keeps the old sentence
    expect(emptyText({ searched: "no" })).toContain("Aún no se ha buscado");
  });

  test("each card says its relation with the match: what it is about and the side it touches (IA-016)", () => {
    expect(
      relation({ kind: "suspension", team: { id: 2, name: "Real Madrid", side: "away" } }),
    ).toBe("Sanción · equipo visitante");
    expect(relation({ kind: "lineup", team: { id: 1, name: "Valencia", side: "home" } })).toBe(
      "Alineación · equipo local",
    );
    expect(relation({ kind: "news", team: null })).toBe("Noticia · el partido");
    // on its own - a rumour, Inicio - the card says it; under its team's crest (UX-496) the heading and the title do
    const alone = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([item({ status: "RUMOR" })]) }}
        now={NOW}
      />,
    );
    expect(text(alone)).toContain("Lesión · equipo local");
    const under = renderToStaticMarkup(
      <NewsView load={{ status: "success", envelope: ok([item()]) }} now={NOW} />,
    );
    expect(under).toContain('data-testid="news-side-home"');
    expect(under).not.toContain('data-testid="news-relation"');
    setLocale("en");
    expect(
      relation({ kind: "suspension", team: { id: 2, name: "Real Madrid", side: "away" } }),
    ).toBe("Suspension · away side");
  });

  test("no word of certainty or of betting in what the news say", () => {
    const VETOED_ES = /\b(valor|seguro|segura|fijo|fija|garantizad[oa]s?|apuesta|apostar)\b/i;
    const VETOED_EN = /\b(value|sure|guaranteed|lock|bet|betting)\b/i;
    const strings = (node: unknown): string[] =>
      typeof node === "string"
        ? [node]
        : node && typeof node === "object"
          ? Object.values(node).flatMap(strings)
          : [];
    for (const s of strings(esMatch.news)) expect(s).not.toMatch(VETOED_ES);
    for (const s of strings(enMatch.news)) expect(s).not.toMatch(VETOED_EN);
  });
});

describe("Inicio's news (plan UX, B2; UX-506)", () => {
  const load = (news: TodayNews | null) =>
    ({
      data: { status: "ok", data: news, reason: null, meta: {} },
      dataUpdatedAt: NOW,
    }) as unknown as TodayNewsQuery;
  async function page(general: TodayNews | null, mine: TodayNews | null = null): Promise<string> {
    const router = createRouter({
      routeTree: createRootRoute({
        component: () => <NewsBlock mine={mine && load(mine)} general={load(general)} now={NOW} />,
      }),
      history: createMemoryHistory({ initialEntries: ["/"] }),
    });
    await router.load();
    return renderToStaticMarkup(<RouterProvider router={router} />);
  }
  const tonight = "2026-10-26T01:00:00Z";
  const entry = (fixture: number, followed: FollowReason | null = null): TodayNewsItem => ({
    match: {
      fixture_id: fixture,
      kickoff_at: tonight,
      status_group: "scheduled",
      home: "Nacional",
      away: "Millonarios",
      competition: "Liga BetPlay",
      followed,
    },
    item: item({ status: "CONFIRMED" }),
  });
  const league: FollowReason = { kind: "league", names: ["Liga BetPlay"] };
  const matchesOf = (markup: string) =>
    [...markup.matchAll(/href="\/matches\/(\d+)#news"/g)].map((x) => Number(x[1]));

  test("one list: the reader's first, each saying why it is theirs, then the ones that matter most of the rest", async () => {
    setLocale("es");
    const mine = {
      items: [entry(1, { kind: "team", names: ["Atlético Nacional"] }), entry(2, league)],
      suggested: false,
    };
    const markup = await page({ items: [entry(5), entry(6), entry(7)] }, mine);
    expect(matchesOf(markup)).toEqual([1, 2, 5, 6]);
    const shown = text(markup);
    expect(shown.match(/Noticias/g)).toHaveLength(1);
    expect(shown).toContain("Sigues a Atlético Nacional");
    expect(shown).toContain("Tu liga");
    expect(markup.match(/data-testid="home-news-why"/g)).toHaveLength(2);
  });

  test("two of the reader's at most, and one that is in both lists is said once, as theirs", async () => {
    setLocale("es");
    const own = [1, 2, 3].map((n) => entry(n, league));
    const markup = await page({ items: [own[0]!, entry(9)] }, { items: own, suggested: false });
    expect(matchesOf(markup)).toEqual([1, 2, 9]);
  });

  test("without favourites: four of the general ones, a phone keeps three, and none says «tuyo»", async () => {
    setLocale("es");
    const items = [1, 2, 3, 4, 5].map((n) => entry(n, league));
    const markup = await page({ items, suggested: true });
    expect(matchesOf(markup)).toEqual([1, 2, 3, 4]);
    expect(markup.match(/<li class="max-sm:hidden">/g)).toHaveLength(1);
    expect(markup).not.toContain('data-testid="home-news-why"');
  });

  test("each one is its level, its match, its headline and one sentence - and opens it on the match", async () => {
    setLocale("es");
    const rumor: TodayNewsItem = { ...entry(7), item: item({ status: "RUMOR" }) };
    const markup = await page({ items: [entry(8), rumor] });
    expect(markup).toContain('data-status="RUMOR"');
    expect(text(markup)).toContain("Rumor");
    expect(markup.match(/data-testid="home-news-summary"/g)).toHaveLength(2);
    expect(text(markup)).toContain("Nacional – Millonarios · ");
  });

  test("with none, or while they are not known, the block is out of the page", async () => {
    expect(await page({ items: [] })).toBe("");
    expect(await page(null)).toBe("");
  });
});

describe("the front of Noticias (UX-158, maqueta 08)", () => {
  const entry = (
    id: string,
    relevance: "high" | "low",
    status: "CONFIRMED" | "PROBABLE",
    at: string,
  ) =>
    ({
      match: { fixture_id: 1, home: "A", away: "B", competition: "L", kickoff_at: at },
      item: {
        id,
        relevance,
        status,
        published_at: at,
        seen_at: at,
        claims: [],
        kind: "injury",
        team: null,
        player: null,
        published_day_only: false,
      },
    }) as unknown as import("@/lib/api/v1/types_news").TodayNewsItem;

  test("the lead is the high-relevance confirmed item, the next four by time are «Última hora», the rest follows", async () => {
    const { frontOf } = await import("./NewsFeedPage");
    const items = [
      entry("a", "low", "PROBABLE", "2026-11-16T10:00:00Z"),
      entry("b", "high", "CONFIRMED", "2026-11-16T08:00:00Z"),
      entry("c", "low", "CONFIRMED", "2026-11-16T12:00:00Z"),
      entry("d", "low", "PROBABLE", "2026-11-16T07:00:00Z"),
      entry("e", "low", "PROBABLE", "2026-11-16T06:00:00Z"),
      entry("f", "low", "PROBABLE", "2026-11-16T05:00:00Z"),
    ];
    const front = frontOf(items);
    expect(front.lead?.item.id).toBe("b");
    expect(front.breaking.map((e) => e.item.id)).toEqual(["c", "a", "d", "e"]);
    expect(front.rest.map((e) => e.item.id)).toEqual(["f"]);
    expect(frontOf([])).toEqual({ lead: null, breaking: [], rest: [] });
    // a rumour is never up front
    const rumour = {
      ...items[2]!,
      item: { ...items[2]!.item, id: "r", status: "RUMOR" },
    } as (typeof items)[number];
    const withRumour = frontOf([rumour, ...items]);
    expect(withRumour.lead?.item.id).toBe("b");
    expect(withRumour.breaking.map((e) => e.item.id)).not.toContain("r");
    expect(withRumour.rest.map((e) => e.item.id)).toContain("r");
  });

  test("the front does not wait for FBI_NEWS_V2: the feed without a search or a filter has it, a search, a filter or «Solo lo que sigo» keeps the plain list", async () => {
    const { withFront } = await import("./NewsFeedPage");
    const { EMPTY_FIND } = await import("./find");
    expect(withFront(EMPTY_FIND, false)).toBe(true);
    expect(withFront({ ...EMPTY_FIND, levels: ["CONFIRMED"] }, false)).toBe(false);
    expect(withFront({ ...EMPTY_FIND, query: "cordillera" }, false)).toBe(false);
    expect(withFront({ ...EMPTY_FIND, sort: "relevant" }, false)).toBe(false);
    expect(withFront(EMPTY_FIND, true)).toBe(false);
    const source = await Bun.file(new URL("./NewsFeedPage.tsx", import.meta.url)).text();
    expect(source).toContain("{withFront(find, mine) ? (");
    expect(source).not.toContain("v2 && status");
  });
});

describe("a match with no news of its own (AP-P11)", () => {
  const SEARCHED: NewsSearch = {
    searched: "yes",
    last_searched_at: "2026-10-25T15:00:00Z",
    sources_read: 12,
  } as NewsSearch;

  test("shows the latest news of each side, with its date, and says when it searched", () => {
    const html = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([], SEARCHED) }}
        now={NOW}
        teamNews={[
          { team: "Tenerife", items: [item({ id: "t1" })] },
          { team: "Racing", items: [] },
        ]}
      />,
    );
    const page = text(html);
    expect(html).toContain('data-testid="news-team-latest"');
    expect(page).toContain("Este partido todavía no tiene noticias propias");
    expect(page).toContain("Últimas noticias de Tenerife");
    expect(page).not.toContain("Últimas noticias de Racing");
    expect(page).not.toContain("No encontramos noticias relevantes");
    expect(html).toContain('data-testid="news-search"');
    expect(page).toContain("12 fuentes leídas");
  });

  test("with no news of either side it keeps saying what it said before", () => {
    const html = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([], SEARCHED) }}
        now={NOW}
        teamNews={[
          { team: "Tenerife", items: [] },
          { team: "Racing", items: [] },
        ]}
      />,
    );
    expect(html).not.toContain('data-testid="news-team-latest"');
    expect(text(html)).toContain("y no encontramos noticias relevantes para este partido");
  });

  test("a match that has its own news never shows the sides' latest", () => {
    const html = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([item()]) }}
        now={NOW}
        teamNews={[{ team: "Tenerife", items: [item({ id: "t2" })] }]}
      />,
    );
    expect(html).not.toContain('data-testid="news-team-latest"');
  });

  test("in English", () => {
    setLocale("en");
    const html = renderToStaticMarkup(
      <NewsView
        load={{ status: "success", envelope: ok([], SEARCHED) }}
        now={NOW}
        teamNews={[{ team: "Tenerife", items: [item({ id: "t3" })] }]}
      />,
    );
    expect(text(html)).toContain("Latest news of Tenerife");
  });
});
