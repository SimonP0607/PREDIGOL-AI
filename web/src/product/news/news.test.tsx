/// <reference types="bun" />
/**
 * The news cards (plan UX, A10; section 27): every status with its label and its explanation in both languages (the status
 * reads without the colour); the news itself as its title (UX-509) - a contradiction takes neither side -; the time relative, a
 * day-only date as the source's own day, or when PrediGol saw it; PrediGol's own summary, or a sentence from the card's facts when it
 * could not be sent - never empty -, labelled «(in Spanish)» on an English page; the groups of the order and who plays in one list; and
 * what each card says, the link in a new tab without the opener, the sentence when there is no coverage and the owner's switch said,
 * never hidden.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { NewsCard } from "./NewsCard";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import esMatch from "@/locales/es/match.json";
import enMatch from "@/locales/en/match.json";
import type { Envelope } from "@/lib/api/v1/types";
import type {
  MatchNews,
  NewsItem,
  NewsSearch,
  NewsSource,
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
  kindBeside,
  layoutOfTab,
  pressAbsences,
  searchLine,
  shownInSpanish,
  sourcesLine,
  summaryLang,
  statusHelp,
  statusLabel,
  summary,
  told,
  whenBrief,
  whenText,
  whoPlays,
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

test("a confirmed item says by whom; the others, and one that does not tell it, only their level (UX-539)", () => {
  const card = (over: Partial<NewsItem>) =>
    renderToStaticMarkup(
      <NewsCard item={item({ kind: "coach", player: null, ...over })} now={NOW} />,
    );
  const said = (by: NewsItem["confirmed_by"]) =>
    text(card({ status: "CONFIRMED", confirmed_by: by ?? null }));
  expect(said("official")).toContain(
    "con fecha, o la alineación oficial del partido. por una fuente oficial",
  );
  expect(said("list")).toContain(
    "Confirmado : La lista oficial del partido no lo nombra. por la lista del partido",
  );
  expect(said("media")).toContain("por dos medios o más");
  for (const html of [
    card({ status: "CONFIRMED" }),
    card({ status: "PROBABLE", confirmed_by: null }),
  ])
    expect(html).not.toContain("news-confirmed-by");
  // in the list of who plays, a name and its level: by whom is what the level answers when it is asked
  const row = renderToStaticMarkup(
    <NewsView
      load={{
        status: "success",
        envelope: ok([item({ status: "CONFIRMED", confirmed_by: "list" })]),
      }}
      now={NOW}
    />,
  );
  expect(row).toContain('data-hint="La lista oficial del partido no lo nombra."');
});

test("a kind or a relevance this page has no word for yet leaves the card whole (UX-495)", () => {
  const odd = item({ kind: "statement" as never, relevance: "none" as never });
  const html = renderToStaticMarkup(
    <NewsView load={{ status: "success", envelope: ok([odd, item()]) }} now={NOW} />,
  );
  const said = text(html);
  // the news itself is its title, whatever its kind is called
  expect(said).toContain("Según Sport, Baba Diocou es baja por lesión para este partido Probable");
  expect(said).not.toContain("match.news");
  expect(html.match(/data-testid="news-card"/g)).toHaveLength(2);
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
        load={{
          status: "success",
          envelope: ok([item(), item({ status: "RUMOR", player: "Uno" })]),
        }}
        now={NOW}
      />,
    );
    expect(text(html)).toContain("Baba Diocou Probable");
    expect(html).toContain(`data-hint="${statusHelp("PROBABLE")}"`);
    expect(html).toContain('class="sr-only"');
    // the rumours' own title says what they are: not each of their lines too (UX-509)
    expect(html).toContain('data-status="RUMOR"');
    expect(text(html)).toContain("Rumores 1");
    expect(html).not.toContain(`data-hint="${statusHelp("RUMOR")}"`);
  });
});

describe("the headline, the time and the summary", () => {
  test("the news itself is its title (UX-509): who plays by his name, the rest by what is said of it, and a contradiction takes no side", () => {
    expect(headline(item())).toBe("Baba Diocou (Tenerife), baja por lesión");
    expect(headline(item(), true)).toBe("Baba Diocou, baja por lesión");
    // under it, what is left to say
    expect(told(item()).body).toBe(
      "Según Sport, Baba Diocou es baja por lesión para este partido.",
    );
    const both = item({
      status: "CONTRADICTORY",
      kind: "suspension",
      claims: [
        { ...item().claims[0]!, assertion: "available" },
        { ...item().claims[0]!, assertion: "out" },
      ],
    });
    expect(headline(both)).toBe("Las fuentes no coinciden sobre Baba Diocou (Tenerife)");
    const says = (text: string | null, over: Partial<NewsItem> = {}) =>
      told(
        item({
          kind: "coach",
          player: null,
          claims: [{ ...item().claims[0]!, assertion: "info", text }],
          ...over,
        }),
      );
    // the first sentence is the title, without its full stop, and the rest goes under it
    expect(says("El Tenerife nombró a Óscar Lleras. Llega hasta junio de 2028.")).toEqual({
      title: "El Tenerife nombró a Óscar Lleras",
      body: "Llega hasta junio de 2028.",
    });
    // the full stop of an initial or of a short name ends no sentence
    expect(says("Se despide J. Ramírez, que fue del Atl. Nacional.")).toEqual({
      title: "Se despide J. Ramírez, que fue del Atl. Nacional",
      body: null,
    });
    expect(says("Empezará a las 9:30 a. m.").title).toBe("Empezará a las 9:30 a. m.");
    // words that could not be sent: a sentence from the card's facts
    expect(says(null)).toEqual({
      title: "sport.es publica información sobre Tenerife",
      body: null,
    });
    setLocale("en");
    expect(headline(item())).toBe("Baba Diocou (Tenerife), out injured");
    // in Spanish alone: what it is and about whom, and the words under it, labelled
    expect(says("El Tenerife nombró a Óscar Lleras.")).toEqual({
      title: "Coach · Tenerife",
      body: "El Tenerife nombró a Óscar Lleras.",
    });
  });

  test("who says it, in a line: its standing only where it says something, each outlet once, and the rest counted", () => {
    const from = (name: string, tier: NewsSource["tier"] = "media"): NewsSource => ({
      name,
      tier,
      url: null,
      published_at: null,
      published_day_only: false,
    });
    expect(sourcesLine([from("sport.es"), from("sport.es")])).toBe("Según sport.es");
    // who speaks for the club goes first, and what nobody has checked last
    expect(
      sourcesLine([from("blog.net", "unknown"), from("sport.es"), from("cdt.es", "club")]),
    ).toBe("Según cdt.es (el club), sport.es y blog.net (sin contrastar)");
    expect(sourcesLine(["a", "b", "c", "d"].map((n) => from(n)))).toBe("Según a, b, c y d");
    expect(sourcesLine(["a", "b", "c", "d", "e"].map((n) => from(n)))).toBe(
      "Según a, b, c y 2 más",
    );
    expect(sourcesLine([])).toBe("Según una fuente");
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
    // beside its status or its source, without the word
    expect(whenBrief(item(), NOW)).toBe("hace 3 h");
    expect(whenBrief(dayOnly, NOW)).toMatch(/^el .*24 oct/);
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
      "Baba Diocou (Tenerife), out injured",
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
    // in the list of who plays he goes by his name, under «Out», with PrediGol's own headline of it
    expect(text(html)).toMatch(/Out 1 Baba Diocou Probable : [^.]+\. Baba Diocou out injured/);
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

  test("what kind of news it is, beside its status, only where the title does not say it", () => {
    const claims = [{ ...item().claims[0]!, assertion: "info" as const }];
    const said = item({ kind: "news", news_type: "statement", player: null, claims });
    expect(kindBeside(said)).toBe("Declaración");
    expect(
      kindBeside(item({ kind: "transfer", news_type: "transfer", player: null, claims })),
    ).toBe("Nómina");
    expect(kindBeside(item({ kind: "transfer", player: null, claims }))).toBe("Fichaje");
    // «Viktor Lund, baja por lesión» says it, and «Noticia» says nothing
    expect(kindBeside(item())).toBeNull();
    expect(
      kindBeside(item({ kind: "news", news_type: "opinion", player: null, claims })),
    ).toBeNull();
    // PrediGol's own headline does not name it
    expect(kindBeside(item({ headline_es: "El Tenerife pierde a su central" }))).toBe(
      "Baja por lesión",
    );
    setLocale("en");
    expect(kindBeside(said)).toBe("Statement");
  });

  test("who plays, in one list: out, in doubt, back and starting; what the sources do not agree on or names nobody, apart", () => {
    const says = (id: string, assertion: NewsItem["claims"][number]["assertion"], over = {}) =>
      item({ id, claims: [{ ...item().claims[0]!, assertion }], ...over });
    const both = item({ id: "both", status: "CONTRADICTORY" });
    both.claims = [both.claims[0]!, { ...both.claims[0]!, assertion: "available" }];
    const { groups, rest } = whoPlays([
      says("doubt", "doubtful", { kind: "doubtful" }),
      says("out", "out"),
      both,
      says("in", "starts", { kind: "lineup" }),
      says("news", "info"),
      says("team", "out", { player: null }),
      says("back", "available"),
    ]);
    expect(groups.map((g) => [g.standing, ids(g.items)])).toEqual([
      ["out", ["out"]],
      ["doubtful", ["doubt"]],
      ["available", ["back"]],
      ["starts", ["in"]],
      // hurt, and nobody says whether he plays
      ["info", ["news"]],
    ]);
    expect(ids(rest)).toEqual(["both", "team"]);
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
    const html = view([
      said,
      item(),
      item({ player: "Uno" }),
      item({ player: "Dos", status: "RUMOR" }),
      // the same player as a rumour too: he is already there, in a surer version
      item({ status: "RUMOR" }),
    ]);
    const page = text(html);
    expect(page).toContain("Todas 4 Quién juega 3 Declaraciones 1");
    // who plays in one list, a line each, and then what is said; the rumours are lists too, under their team
    expect(page).toContain("Tenerife 3 Bajas 2 Baba Diocou Probable");
    expect(html.match(/data-form="line"/g)).toHaveLength(3);
    expect(page).toContain("Rumores 1");
    expect(page).toMatch(/Tenerife 1 Bajas 1 Dos/);
    expect(page).toContain("Zaragoza 0 Nada de Zaragoza por ahora.");
    expect(page).not.toContain("(Tenerife)");
    const known = html.slice(0, html.indexOf('data-testid="news-group-rumor"'));
    expect(known.indexOf("Declaración")).toBeGreaterThan(known.lastIndexOf('data-form="line"'));
    expect(view([item(), item({ player: "Uno", status: "RUMOR" })])).not.toContain(
      'data-testid="news-topics"',
    );
    // nothing about either side but something of the match: no empty sides
    const only = view([item({ kind: "schedule", team: null, player: null, claims })]);
    expect(text(only)).toContain("Del partido 1");
    expect(only).not.toContain('data-testid="news-side-empty"');
  });

  test("Alineaciones gets the press's absences and doubts - never a rumour, an outdated item or a return", () => {
    const list = [
      item({ status: "CONFIRMED" }),
      item({ status: "RUMOR" }),
      item({ status: "OUTDATED" }),
      item({
        player: "Uno",
        kind: "doubtful",
        claims: [{ ...item().claims[0]!, assertion: "doubtful" }],
      }),
      item({ player: "Dos", claims: [{ ...item().claims[0]!, assertion: "available" }] }),
      item({
        player: "Tres",
        kind: "lineup",
        claims: [{ ...item().claims[0]!, assertion: "starts" }],
      }),
      // the same man once: the club says he is out, an outlet had him in doubt (UX-509)
      item({ kind: "doubtful", claims: [{ ...item().claims[0]!, assertion: "doubtful" }] }),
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
  test("each card says the news, how sure it is, what kind, when and who, and the link opens the source in a new tab without the opener", () => {
    const claims = [
      {
        ...item().claims[0]!,
        assertion: "info" as const,
        text: "El Tenerife nombró a Óscar Lleras. Llega hasta 2028.",
      },
    ];
    const html = renderToStaticMarkup(
      <NewsView
        load={{
          status: "success",
          envelope: ok([item({ status: "CONFIRMED", kind: "coach", player: null, claims })]),
        }}
        now={NOW}
      />,
    );
    const page = text(html);
    expect(page).toContain("Tenerife 1 El Tenerife nombró a Óscar Lleras Llega hasta 2028.");
    expect(page).toMatch(/Confirmado : [^.]+\. Técnico hace 3 h Según sport\.es/);
    expect(page).toContain("Leer en sport.es , se abre en una pestaña nueva");
    // it was on every card, so it said nothing (UX-509)
    expect(page).not.toContain("Relevancia");
    expect(html).toContain('href="https://www.sport.es/es/noticias/1"');
    expect(html).toContain('target="_blank"');
    expect(html).toContain('rel="noopener noreferrer"');
  });

  test("a line of who plays: his name, how sure it is and what is said of him; without a page to open, its own source", () => {
    const html = renderToStaticMarkup(
      <NewsView load={{ status: "success", envelope: ok([item()]) }} now={NOW} />,
    );
    const page = text(html);
    expect(page).toMatch(
      /Bajas 1 Baba Diocou Probable : [^.]+\. Según Sport, Baba Diocou es baja por lesión para este partido\. Según sport\.es · hace 3 h Leer en sport\.es/,
    );
    expect(html).toContain("data-item=");
    expect(html).toContain('href="https://www.sport.es/es/noticias/1"');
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
    expect(page).toContain("Según as.com");
    expect(page).toContain("Según marca.com");
    expect(page).toContain(statusLabel("CONTRADICTORY"));
  });

  test("the rumours and the outdated fold away under verified news, and stay open when they are all there is", () => {
    const mixed = renderToStaticMarkup(
      <NewsView
        load={{
          status: "success",
          envelope: ok([
            item({ status: "PROBABLE" }),
            item({ status: "RUMOR", player: "Uno" }),
            item({ status: "OUTDATED", player: "Dos" }),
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
    expect(unknown).toContain("No encontramos noticias de este partido.");
    expect(unknown).not.toContain("verificadas");
    const never = renderToStaticMarkup(
      <NewsView load={{ status: "success", envelope: ok([], { searched: "no" }) }} now={NOW} />,
    );
    expect(text(never)).toContain("Todavía no hay noticias de este partido");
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
      "Buscamos el 25 oct 10:00 y no encontramos noticias de este partido.",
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
      "There is no news of this match yet: we look for it on match day.",
    );
    expect(emptyText(null)).toBe("We found no news of this match.");
  });

  test("a match not searched promises a search only when one is planned (IA-263)", () => {
    setLocale("es");
    // whatever keeps it out of today's, the reader is told the same, in his words (UX-509)
    for (const plan of ["outside_coverage", "budget", "no_market", "not_tracked"] as const)
      expect(emptyText({ searched: "no", plan })).toBe(
        "Este partido tiene poca cobertura de noticias.",
      );
    const planned = {
      searched: "no",
      plan: "scheduled",
      planned_from: "2026-12-03T05:05:00Z",
    } as const;
    expect(emptyText(planned, Date.parse("2026-12-02T18:00:00Z"))).toContain(
      "empezamos a buscarlas el",
    );
    // the hour has passed and nothing has run yet: no start is announced for a time already gone
    expect(emptyText(planned, Date.parse("2026-12-03T05:15:00Z"))).toBe(
      "Todavía no hay noticias de este partido: las buscamos el día que se juega.",
    );
    expect(emptyText({ searched: "no", plan: "kicked_off" })).toBe(
      "Este partido empezó sin noticias.",
    );
    // an older API without the plan keeps the old sentence
    expect(emptyText({ searched: "no" })).toContain("las buscamos el día que se juega");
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

test("the page by match does not wait for FBI_NEWS_V2: the feed without a search or a filter has it, a search, a filter or «Solo lo que sigo» keeps the plain list", async () => {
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
    expect(page).not.toContain("No encontramos noticias de este partido");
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
    expect(text(html)).toContain("y no encontramos noticias de este partido");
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
