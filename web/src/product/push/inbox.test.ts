import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { setLocale, t } from "@/lib/i18n";
import { formatDate, setTimeZone } from "@/lib/time";
import type { InboxItem, InboxMatch } from "@/lib/api/v1/types_inbox";
import { bellFigure, noticeTarget } from "./inbox";
import { cardsOf, groupByDay, noticeDay, noticeWhen } from "./inboxDays";

describe("«Avisos» (decision 1)", () => {
  test("the bell writes nothing at zero and «9+» beyond nine", () => {
    expect(bellFigure(0)).toBeNull();
    expect(bellFigure(-1)).toBeNull();
    expect(bellFigure(1)).toBe("1");
    expect(bellFigure(9)).toBe("9");
    expect(bellFigure(10)).toBe("9+");
  });
  test("a notice opens a page of PrediGol, never another site", () => {
    expect(noticeTarget("/matches/7#postmatch")).toEqual({ path: "/matches/7", hash: "postmatch" });
    expect(noticeTarget("/my-picks")).toEqual({ path: "/my-picks" });
    expect(noticeTarget("/matches/7?notice=result#postmatch")).toEqual({
      path: "/matches/7",
      hash: "postmatch",
    });
    expect(noticeTarget("//evil.example/x")).toEqual({ path: "/home" });
    expect(noticeTarget("https://evil.example")).toEqual({ path: "/home" });
    expect(noticeTarget("")).toEqual({ path: "/home" });
  });
});

describe("«Avisos» agrupados por día (UX-250, decisión C-02)", () => {
  // the reader's zone is the one of their profile, wherever the device is (UX-517)
  beforeEach(() => {
    setLocale("es");
    setTimeZone("America/Bogota");
  });
  afterEach(() => setTimeZone("UTC"));
  const now = Date.parse("2026-11-26T15:00:00-05:00");
  const at = (d: number, h = 9) =>
    new Date(
      Date.parse(`2026-11-${String(d).padStart(2, "0")}T00:00:00-05:00`) + h * 3_600_000,
    ).toISOString();
  const item = (id: number, when: string, patch: Partial<InboxItem> = {}): InboxItem => ({
    id,
    category: "result",
    title: `n${id}`,
    body: "",
    url: "/home",
    at: when,
    read: false,
    match_id: null,
    moment: null,
    line: null,
    ...patch,
  });

  test("hoy, ayer, esta semana y antes, por el día del lector, no por las últimas 24 horas", () => {
    expect(noticeDay(at(26, 0), now)).toBe("today");
    expect(noticeDay(at(25, 23), now)).toBe("yesterday");
    expect(noticeDay(at(25, 0), now)).toBe("yesterday");
    expect(noticeDay(at(24), now)).toBe("week");
    expect(noticeDay(at(19), now)).toBe("week");
    expect(noticeDay(at(18), now)).toBe("earlier");
    expect(noticeDay(at(1), now)).toBe("earlier");
    // the same moment is another day for a reader in Madrid
    setTimeZone("Europe/Madrid");
    expect(noticeDay(at(25, 23), now)).toBe("today");
  });

  test("cada aviso dice cuándo llegó con lo que su grupo no dice: hace cuánto, la hora o el día", () => {
    expect(noticeWhen(at(26, 13), now)).toBe("hace 2 h");
    expect(noticeWhen(at(25, 18), now)).toBe("18:00");
    expect(noticeWhen(at(24, 18), now)).toBe(formatDate(at(24, 18)));
    expect(noticeWhen(at(2), now)).toBe(formatDate(at(2)));
  });

  test("un aviso con hora algo adelantada sigue siendo de hoy y una fecha ilegible va a «Antes»", () => {
    expect(noticeDay(new Date(now + 30_000).toISOString(), now)).toBe("today");
    expect(noticeDay("not-a-date", now)).toBe("earlier");
  });

  test("los grupos salen en orden, cada uno con sus avisos en el orden del servidor, y no hay grupos vacíos", () => {
    const groups = groupByDay(
      [item(1, at(26, 12)), item(2, at(26, 8)), item(3, at(24)), item(4, at(2))],
      now,
    );
    expect(groups.map((g) => g.day)).toEqual(["today", "week", "earlier"]);
    expect(groups[0]!.items.map((i) => i.id)).toEqual([1, 2]);
    expect(groupByDay([], now)).toEqual([]);
  });

  test("de un partido, todo junto donde está lo último; lo demás comparte tarjeta mientras vaya seguido (UX-594)", () => {
    const match = (id: number): InboxMatch => ({
      fixture_id: id,
      home: { id: 1, name: "Junior", logo_url: null, is_national: false },
      away: { id: 2, name: "Nacional", logo_url: null, is_national: false },
      status_group: "live",
      status_short: "2H",
      kickoff_at: at(26, 12),
      goals_home: 1,
      goals_away: 0,
    });
    const of = (id: number, when: string, match_id: number, line: string | null = "Gol") =>
      item(id, when, { match_id, line });
    const cards = cardsOf(
      [
        of(9, at(26, 14), 70),
        item(8, at(26, 13.5)),
        of(7, at(26, 13), 70, "Empezó"),
        item(6, at(26, 11)),
        of(5, at(26, 10), 71), // the only thing told of that match
        of(4, at(26, 9), 72, null), // a notice of before, without its line
        of(3, at(26, 8), 99), // a match the server did not send
        of(2, at(25), 70, "Ya hay alineaciones"),
      ],
      [match(70), match(71), match(72)],
      now,
    );
    expect(cards.map((c) => [c.kind, c.key, c.items.map((i) => i.id)])).toEqual([
      ["match", "m70", [9, 7, 2]],
      ["list", "n8", [8, 6, 5, 4, 3]],
    ]);
    // a card is of the day of its newest notice, and two days never share one
    expect(groupByDay(cards, now).map((g) => [g.day, g.items.length])).toEqual([["today", 2]]);
    const two = cardsOf([item(2, at(26)), item(1, at(25))], [], now);
    expect(two.map((c) => c.key)).toEqual(["n2", "n1"]);
    expect(cardsOf([], [], now)).toEqual([]);
  });

  test("cada grupo tiene su palabra en español", () => {
    for (const d of ["today", "yesterday", "week", "earlier"]) {
      expect(t(`push.inbox.group.${d}`)).not.toContain("push.inbox.group");
    }
  });
});
