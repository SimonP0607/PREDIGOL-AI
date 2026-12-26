import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { setLocale, t } from "@/lib/i18n";
import { formatDate, setTimeZone } from "@/lib/time";
import type { InboxItem } from "@/lib/api/v1/types_inbox";
import { bellFigure, noticeTarget } from "./inbox";
import { groupByDay, noticeDay, noticeWhen } from "./inboxDays";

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
  const item = (id: number, when: string): InboxItem => ({
    id,
    category: "result",
    title: `n${id}`,
    body: "",
    url: "/home",
    at: when,
    read: false,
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

  test("cada grupo tiene su palabra en español", () => {
    for (const d of ["today", "yesterday", "week", "earlier"]) {
      expect(t(`push.inbox.group.${d}`)).not.toContain("push.inbox.group");
    }
  });
});
