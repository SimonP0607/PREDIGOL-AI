/// <reference types="bun" />
/**
 * «El reto del día» (UX-526), without a browser: what each moment of a game says, that nothing of who he is reaches the page before the
 * end, the names to say, what is shared, the hour of the next one in the reader's zone and Inicio's line.
 */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import { live } from "@/lib/api/v1/queries";
import type { Challenge, ChallengeStop } from "@/lib/api/v1/types_challenge";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import es from "@/locales/es/challenge.json";
import en from "@/locales/en/challenge.json";
import { ChallengePage } from "./ChallengePage";
import { HomeChallengeView } from "./HomeChallenge";
import { marks, namesToSay, nextLine, shareText, whoLine } from "./model";

const NOW = Date.parse("2026-12-28T15:00:00Z");

beforeEach(() => {
  setSystemTime(new Date(NOW));
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => {
  setSystemTime();
  setLocale("es");
  setTimeZone("UTC");
});

const club = (name: string) => ({ id: 1, name, logo_url: null });
const stop = (since: number | null, name: string | null, last = false): ChallengeStop => ({
  since,
  club: name === null ? null : club(name),
  opens: name === null ? (last ? "last" : "miss") : null,
});
const OPEN: Challenge = {
  number: 128,
  day: "2026-12-28",
  next_at: "2026-12-29T05:00:00Z",
  tries: 5,
  tries_used: 0,
  state: "open",
  position: "Attacker",
  age: 27,
  country: null,
  stops: [stop(2018, "Bucaramanga"), stop(2020, null), stop(2023, null), stop(2025, null, true)],
  missed: [],
  answer: null,
  record: { streak: 0, played: 0, solved: 0, mean_tries: null },
};
const TWO: Challenge = {
  ...OPEN,
  tries_used: 2,
  country: "Colombia",
  stops: [
    stop(2018, "Bucaramanga"),
    stop(2020, "Junior"),
    stop(2023, null),
    stop(2025, null, true),
  ],
  missed: [
    { id: 11, name: "Camilo Rentería" },
    { id: 12, name: "Juan Pablo Osorno" },
  ],
};
const WON: Challenge = {
  ...TWO,
  state: "solved",
  tries_used: 3,
  stops: [stop(null, "Bucaramanga"), stop(2020, "Junior"), stop(2023, "Genk"), stop(2025, "Porto")],
  answer: { id: 7, name: "Andrés Marulanda", country: "Colombia", photo_url: null },
  record: { streak: 12, played: 14, solved: 12, mean_tries: 2.4 },
};
const LOST: Challenge = {
  ...WON,
  state: "lost",
  tries_used: 5,
  record: { streak: 1, played: 1, solved: 0, mean_tries: null },
};

const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;|\u00a0/g, " ")
    .replace(/\s+/g, " ")
    .trim();
const page = (c: Challenge | null) =>
  renderPage(<ChallengePage />, (client) =>
    client.setQueryData(live.challenge.queryKey, {
      status: c ? "ok" : "empty",
      data: c,
      reason: null,
      meta: {},
    } as never),
  );

describe("a game, moment by moment", () => {
  test("it begins with three clues, five tries and nothing else", async () => {
    const text = words(await page(OPEN));
    expect(text).toContain(
      "El reto del día Un jugador escondido. El mismo para todos, uno nuevo cada día.",
    );
    expect(text).toContain("¿Quién es? Delantero · 27 años");
    expect(text).toContain("2018");
    expect(text).toContain("Bucaramanga");
    expect(text).toContain("2020 Se abre si fallas 2023 Se abre si fallas Hoy La última pista");
    expect(text).toContain("Tienes 5 intentos");
    expect(text).not.toContain("Colombia");
  });

  test("two misses open his country and a club, and say what is left", async () => {
    const html = await page(TWO);
    const text = words(html);
    expect(text).toContain("Delantero · 27 años · Colombia");
    expect(text).toContain("Junior 2023 Se abre si fallas Hoy La última pista");
    expect(text).toContain("Camilo Rentería Juan Pablo Osorno");
    expect(text).toContain("Te quedan 3");
    expect(html.match(/data-mark="miss"/g)).toHaveLength(2);
    expect(html.match(/data-mark="left"/g)).toHaveLength(3);
    expect(words(await page({ ...TWO, tries_used: 4 }))).toContain("Te queda uno");
  });

  test("the right one: who he was, in how many, how it goes and all his clubs", async () => {
    const html = await page(WON);
    const text = words(html);
    expect(text).toContain("Andrés Marulanda Lo sacaste en 3");
    expect(text).toContain("Compartir Ver su página");
    expect(html).toContain('href="/players/7"');
    expect(text).toContain("12 días seguidos 86 % acertados 2,4 intentos");
    expect(text).toContain("Antes");
    expect(text).toContain("Genk");
    expect(text).toContain("Mañana, otro. Sale a la medianoche.");
    expect(text).not.toContain("Se abre si fallas");
    expect(html).not.toContain("challenge-input");
    expect(html.match(/data-mark="hit"/g)).toHaveLength(1);
  });

  test("the fifth miss: who he was, and a day played is a day in a row", async () => {
    const text = words(await page(LOST));
    expect(text).toContain("Era Andrés Marulanda No lo sacaste");
    expect(text).toContain("1 día seguido 0 % acertados — intentos");
    expect(text).toContain("El reto de PrediGol n.º 128: no lo saqué. ¿Y tú?");
  });

  test("a day without one says so", async () => {
    expect(words(await page(null))).toContain("Hoy no hay reto Mañana sí.");
  });
});

describe("what it reads", () => {
  test("the tries, one by one", () => {
    expect(marks(OPEN)).toEqual(["left", "left", "left", "left", "left"]);
    expect(marks(WON)).toEqual(["miss", "miss", "hit", "left", "left"]);
    expect(marks(LOST)).toEqual(["miss", "miss", "miss", "miss", "miss"]);
  });

  test("what is shared never says who he is", () => {
    expect(shareText(WON)).toBe("El reto de PrediGol n.º 128: lo saqué en 3 de 5. ¿Y tú?");
    for (const c of [WON, LOST]) expect(shareText(c)).not.toContain("Marulanda");
  });

  test("the next one, at Colombia's midnight, is told in the reader's hours", () => {
    expect(nextLine(OPEN.next_at)).toBe("Mañana, otro. Sale a la medianoche.");
    setTimeZone("Europe/Madrid");
    expect(nextLine(OPEN.next_at)).toBe("El próximo sale a las 06:00.");
  });

  test("a clue that is closed is not in the line", () => {
    expect(whoLine(OPEN)).toBe("Delantero · 27 años");
    expect(whoLine(TWO)).toBe("Delantero · 27 años · Colombia");
  });

  test("two of one name and country are told apart by the year; the others are not", () => {
    const man = (id: number, country: string | null, born: number | null) => ({
      id,
      name: "Luis Díaz",
      country,
      born,
    });
    expect(
      namesToSay([man(1, "Colombia", 1997), man(2, "Colombia", 2001), man(3, "Chile", 1990)]).map(
        (n) => n.note,
      ),
    ).toEqual(["Colombia · 1997", "Colombia · 2001", "Chile"]);
    expect(namesToSay([man(1, null, null)])[0]!.note).toBe("");
  });
});

describe("Inicio's line", () => {
  const line = async (c: Challenge) => words(await renderPage(<HomeChallengeView c={c} />));

  test("before, in the middle and after", async () => {
    expect(await line(OPEN)).toContain("El reto de hoy: ¿quién es? Delantero · 27 años");
    expect(await line(TWO)).toContain("El reto de hoy: ¿quién es? Te quedan 3");
    expect(await line(WON)).toContain("Lo sacaste en 3 Llevas 12 días seguidos");
    expect(await line({ ...WON, tries_used: 1 })).toContain("Lo sacaste a la primera");
    expect(await line(LOST)).toContain("Era Andrés Marulanda Mañana, otro");
  });
});

test("no word of it is a price, a pick or a prize", () => {
  for (const catalog of [es, en])
    expect(JSON.stringify(catalog)).not.toMatch(
      /cuota|apuesta|pick|premio|puntos|odds|bet\b|prize|points/i,
    );
});
