/// <reference types="bun" />
/**
 * «¿Quién gana?» (UX-527), without a browser: what the card says before voting, after, in play and at the end; that nothing of the others is
 * told before; the few votes, a reader without prices and the duel; and every sentence of the result.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { live } from "@/lib/api/v1/queries";
import type { MatchVote, VoteChoice, VoteViews } from "@/lib/api/v1/types_votes";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import es from "@/locales/es/votes.json";
import en from "@/locales/en/votes.json";
import { MatchVoteBlock, MatchVoteView } from "./MatchVote";
import { likeliest, othersLine, resultLine, worthShowing } from "./model";

beforeEach(() => setLocale("es"));
afterEach(() => setLocale("es"));

const TEAMS = {
  home: { name: "Nacional", logo_url: null },
  away: { name: "Millonarios", logo_url: null },
};
const NAMES = { home: "Nacional", away: "Millonarios" };
const VIEWS: VoteViews = {
  readers: { total: 1248, split: { home: 0.58, draw: 0.17, away: 0.25 }, needed: 20 },
  predigol: { home: 0.46, draw: 0.28, away: 0.26 },
  houses: { home: 0.44, draw: 0.28, away: 0.28 },
};
const DUEL = { votes: 34, compared: 30, reader: 14, predigol: 17, needed: 10 };
const BEFORE: MatchVote = {
  fixture_id: 9,
  open: true,
  mine: null,
  views: null,
  result: null,
  predigol: null,
  duel: DUEL,
};
const VOTED: MatchVote = { ...BEFORE, mine: "home", views: VIEWS };
const DONE: MatchVote = {
  ...VOTED,
  open: false,
  views: { ...VIEWS, houses: null },
  result: "home",
  predigol: "home",
};
const FEW: VoteViews = { ...VIEWS, readers: { total: 7, split: null, needed: 20 } };

const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;|\u00a0/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const card = async (v: MatchVote, more: { failed?: VoteChoice } = {}) =>
  renderPage(<MatchVoteView v={v} teams={TEAMS} {...more} />);

describe("the card, moment by moment", () => {
  test("before voting it asks, and tells nothing of the others", async () => {
    const html = await card(BEFORE);
    const text = words(html);
    expect(text).toContain("¿Quién gana? Nacional = Empate Millonarios");
    expect(text).toContain("Vota y mira qué piensan los demás");
    expect(text).not.toContain("Así lo ven");
    expect(html).not.toContain('aria-pressed="true"');
    expect(text).toContain("Tú contra PrediGol");
  });

  test("after voting: the reader's own, and the three views", async () => {
    const html = await card(VOTED);
    const text = words(html);
    expect(html.match(/aria-pressed="true"/g)).toHaveLength(1);
    expect(text).toContain("Votaste por Nacional. Puedes cambiarlo hasta que empiece.");
    expect(text).toContain("Los lectores 1248 votos Nacional 58 %, empate 17 %, Millonarios 25 %");
    expect(text).toContain("PrediGol su pronóstico");
    expect(text).toContain("Las casas según sus cuotas");
    expect(html.match(/data-likely="true"/g)).toHaveLength(3);
    expect(text).toContain("aciertos tuyos 14");
    expect(text).toContain("de PrediGol 17");
    expect(text).toContain("En los 30 partidos en que votaste y PrediGol dio su pronóstico.");
    expect(words(await card({ ...VOTED, mine: "draw" }))).toContain("Votaste por el empate.");
  });

  test("few votes are counted, not turned into a share", async () => {
    const text = words(await card({ ...VOTED, views: FEW }));
    expect(text).toContain("Los lectores: van 7 votos. El porcentaje sale desde 20.");
    expect(text).toContain("PrediGol su pronóstico");
    const one = { ...FEW, readers: { total: 1, split: null, needed: 20 } };
    expect(words(await card({ ...VOTED, views: one }))).toContain("Los lectores: va 1 voto.");
  });

  test("without prices or a forecast, those rows are not there", async () => {
    const text = words(await card({ ...VOTED, views: { ...VIEWS, houses: null } }));
    expect(text).not.toContain("Las casas");
    const none = words(await card({ ...VOTED, views: { ...FEW, predigol: null, houses: null } }));
    expect(none).toContain("Así lo ven Los lectores: van 7 votos.");
  });

  test("the duel is told from ten matches on; before, what is missing", async () => {
    const early = { ...DUEL, votes: 4, compared: 3 };
    const text = words(await card({ ...VOTED, duel: early }));
    expect(text).toContain(
      "Cuando terminen 10 partidos con tu voto, aquí ves quién acierta más: tú o PrediGol. Van 3.",
    );
    expect(words(await card({ ...VOTED, duel: { ...early, compared: 0 } }))).not.toContain("Van 0");
    const first = { votes: 0, compared: 0, reader: 0, predigol: 0, needed: 10 };
    expect(words(await card({ ...BEFORE, duel: first }))).not.toContain("Tú contra PrediGol");
  });

  test("in play it takes no more votes: the reader's own and how they saw it", async () => {
    const html = await card({ ...VOTED, open: false, views: { ...VIEWS, houses: null } });
    const text = words(html);
    expect(html).not.toContain("vote-home");
    expect(text).toContain("Votaste por Nacional. Así lo ven");
    expect(text).not.toContain("Puedes cambiarlo");
  });

  test("at the end: whether it was right, and who else was", async () => {
    const text = words(await card(DONE));
    expect(text).toContain("Acertaste: ganó Nacional");
    expect(text).toContain("También acertaron PrediGol y 58 de cada 100 lectores.");
    expect(text).not.toContain("Así lo ven");
  });

  test("a vote that was not saved says so and can be sent again", async () => {
    const text = words(await card(BEFORE, { failed: "away" }));
    expect(text).toContain("No pudimos guardar tu voto. Reintentar");
  });

  test("a match that takes no votes and has nothing to tell leaves no card", async () => {
    const nothing: MatchVote = { ...DONE, mine: null, views: { ...FEW, houses: null } };
    expect(worthShowing(nothing)).toBe(false);
    expect(await card(nothing)).not.toContain("match-vote");
    const shares = { ...nothing, views: VIEWS };
    expect(words(await card(shares))).toContain("58 de cada 100 lectores votaron por Nacional.");
  });

  test("before the match its place is held while it is read; afterwards it is not", async () => {
    const block = (coming: boolean) =>
      renderPage(<MatchVoteBlock fixtureId="9" teams={TEAMS} coming={coming} />);
    expect(words(await block(true))).toContain("¿Quién gana?");
    expect(words(await block(false))).not.toContain("¿Quién gana?");
    const read = await renderPage(<MatchVoteBlock fixtureId="9" teams={TEAMS} coming />, (client) =>
      client.setQueryData(live.matchVote("9").queryKey, { status: "ok", data: VOTED } as never),
    );
    expect(words(read)).toContain("Votaste por Nacional.");
  });
});

describe("every way it can end", () => {
  const end = (mine: VoteChoice | null, result: VoteChoice, over: Partial<MatchVote> = {}) => {
    const v: MatchVote = { ...DONE, mine, result, ...over };
    return [resultLine(v, NAMES), othersLine(v, NAMES)];
  };
  const few = { views: { ...FEW, houses: null } };

  test("right", () => {
    expect(end("home", "home")).toEqual([
      "Acertaste: ganó Nacional",
      "También acertaron PrediGol y 58 de cada 100 lectores.",
    ]);
    expect(end("draw", "draw")).toEqual([
      "Acertaste: fue empate",
      "PrediGol no acertó. De los lectores, 17 de cada 100.",
    ]);
    expect(end("home", "home", few)[1]).toBe("También acertó PrediGol.");
    expect(end("away", "away", few)[1]).toBe("PrediGol no acertó esta vez.");
    expect(end("home", "home", { predigol: null })[1]).toBe(
      "También acertaron 58 de cada 100 lectores.",
    );
    expect(end("home", "home", { predigol: null, ...few })[1]).toBeNull();
  });

  test("wrong", () => {
    expect(end("away", "home")).toEqual([
      "Votaste por Millonarios y ganó Nacional",
      "PrediGol acertó esta vez.",
    ]);
    expect(end("home", "draw")).toEqual([
      "Votaste por Nacional y fue empate",
      "PrediGol tampoco acertó.",
    ]);
    expect(end("draw", "away")[0]).toBe("Votaste por el empate y ganó Millonarios");
    expect(end("away", "home", { predigol: null })[1]).toBeNull();
  });

  test("not voted", () => {
    expect(end(null, "home")).toEqual([null, "58 de cada 100 lectores votaron por Nacional."]);
    expect(end(null, "draw")[1]).toBe("17 de cada 100 lectores votaron por el empate.");
    expect(end(null, "home", few)).toEqual([null, null]);
  });
});

test("of two equal ones the first is the likeliest, as on the page", () => {
  expect(likeliest({ home: 0.34, draw: 0.34, away: 0.32 })).toBe("home");
  expect(likeliest({ home: 0.2, draw: 0.3, away: 0.5 })).toBe("away");
});

test("no word of it is a prize or a promise", () => {
  for (const catalog of [es, en])
    expect(JSON.stringify(catalog)).not.toMatch(
      /premio|puntos|apuesta|segur|prize|points|\bbet\b/i,
    );
});
