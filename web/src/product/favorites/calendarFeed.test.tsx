/// <reference types="bun" />
/**
 * «Tus partidos en tu calendario» (PM-14-06, FE-012): the secret link of the followed teams' matches in Perfil > Tu fútbol. Off, nothing
 * is drawn; the link is shown once, right after it is made, and never kept; making another or taking it away asks first.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import type { QueryClient } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { CalendarFeedStatus } from "@/lib/api/v1/types_calendar_feed";
import type { FavoritesView } from "@/lib/api/v1/types_favorites";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { CalendarFeedCard } from "./CalendarFeed";
import { linksOf } from "./calendarLinks";
import { FootballPanel } from "./FootballPanel";

setLocale("es");

const PATH = "/api/v1/calendar/feed/secreto-de-prueba.ics";
const none: CalendarFeedStatus = { active: false, created_at: null, last_read_at: null, teams: 3 };
const active: CalendarFeedStatus = {
  active: true,
  created_at: "2026-12-24T18:00:00Z",
  last_read_at: null,
  teams: 3,
};
const VIEW: FavoritesView = {
  leagues: [],
  teams: [{ id: 1127, name: "Junior", logo_url: null, country: "Colombia" }],
  players: [],
  markets: [],
  suggested: false,
  max_leagues: 10,
  max_teams: 20,
  max_players: 20,
  max_markets: 7,
  personalization: true,
} as unknown as FavoritesView;

const reader =
  (feed: CalendarFeedStatus | null, me: Record<string, unknown>) => (client: QueryClient) => {
    client.setQueryData(["auth", "me"], { id: 1, role: "USER", ...me });
    client.setQueryData(live.favorites.queryKey, VIEW);
    if (feed) client.setQueryData(live.calendarFeed.queryKey, feed);
  };
const words = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

describe("FE-012 · the calendar of the followed teams", () => {
  test("while the switch is off nothing of it is drawn, whatever the cache holds", async () => {
    const html = await renderPage(<FootballPanel />, reader(active, {}));
    expect(html).toContain("football-panel");
    expect(html).not.toContain("calendar-feed");
  });

  test("on, it sits in «Tu fútbol» with its one button, and «Solo fútbol» keeps it", async () => {
    const wellbeing = { available: true, active: true };
    for (const me of [{ calendar_feed: true }, { calendar_feed: true, wellbeing }]) {
      const html = await renderPage(<FootballPanel />, reader(none, me));
      expect(html).toContain('data-testid="calendar-feed-make"');
      expect(words(html)).toContain("Tus partidos en tu calendario");
      expect(words(html)).toContain("Crear mi enlace");
      expect(html).not.toContain("calendar-feed-url");
    }
  });

  test("without a followed team there is nothing to carry: it says so instead of making an empty calendar", async () => {
    const html = await renderPage(<CalendarFeedCard status={{ ...none, teams: 0 }} />, () => {});
    expect(words(html)).toContain("Primero sigue a un equipo");
    expect(html).not.toContain("calendar-feed-make");
  });

  test("a live link says since when and whether a calendar read it, and never shows its secret", async () => {
    const quiet = words(await renderPage(<CalendarFeedCard status={active} />, () => {}));
    expect(quiet).toContain("Tienes un enlace activo desde el 24 dic 2026.");
    expect(quiet).toContain("Ningún calendario lo ha leído todavía.");
    const read = await renderPage(
      <CalendarFeedCard status={{ ...active, last_read_at: "2026-12-24T20:00:00Z" }} />,
      () => {},
    );
    expect(words(read)).toContain("Tu calendario lo leyó por última vez el 24 dic");
    expect(read).toContain('data-testid="calendar-feed-renew"');
    expect(read).toContain('data-testid="calendar-feed-revoke"');
    expect(read).not.toMatch(/calendar-feed-url|webcal:|\.ics/);
  });

  test("the link just made is there to open or to copy, with the warning that it is not shown again", async () => {
    const html = await renderPage(<CalendarFeedCard status={active} madePath={PATH} />, () => {});
    expect(html).toContain('data-testid="calendar-feed-open"');
    expect(html).toContain('data-testid="calendar-feed-copy"');
    expect(words(html)).toContain("no se vuelve a mostrar");
    expect(words(html)).toContain("«Desde URL»");
    expect(html).not.toContain("calendar-feed-active");
    expect(linksOf(PATH, { origin: "https://predigolai.com", host: "predigolai.com" })).toEqual({
      https: `https://predigolai.com${PATH}`,
      webcal: `webcal://predigolai.com${PATH}`,
    });
  });

  test("on an Android it says first that Google takes a link from a computer, and offers no button that opens nothing", async () => {
    const own = Object.getOwnPropertyDescriptor(navigator, "userAgent");
    const value = "Mozilla/5.0 (Linux; Android 15; Pixel 9) Chrome/143.0.0.0 Mobile Safari/537.36";
    const before = <CalendarFeedCard status={none} />;
    const after = <CalendarFeedCard status={active} madePath={PATH} />;
    expect(await renderPage(before, () => {})).not.toContain("calendar-feed-android");
    Object.defineProperty(navigator, "userAgent", { value, configurable: true });
    try {
      const html = await renderPage(before, () => {});
      expect(html).toContain('data-testid="calendar-feed-make"');
      expect(words(html)).toContain(
        "Google Calendar solo deja añadir un enlace desde un computador.",
      );
      const made = await renderPage(after, () => {});
      expect(made).toContain('data-testid="calendar-feed-copy"');
      expect(made).not.toMatch(/calendar-feed-open|webcal:/);
    } finally {
      if (own) Object.defineProperty(navigator, "userAgent", own);
      else delete (navigator as { userAgent?: string }).userAgent;
    }
  });

  test("the secret is kept nowhere: not in the query cache, the address or the browser's storage", async () => {
    const code = readFileSync(new URL("./CalendarFeed.tsx", import.meta.url), "utf8").replace(
      /\/\*[\s\S]*?\*\//g,
      "",
    );
    expect(code).not.toMatch(/localStorage|sessionStorage|document\.cookie|navigate\(|console\./);
    expect(code).toContain("client.setQueryData(live.calendarFeed.queryKey, made.status)");
    expect(code.match(/made\.path/g)).toEqual(["made.path"]);
  });
});
