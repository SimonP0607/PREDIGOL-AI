/**
 * The head of Picks (láminas K01 y K08, auditoría correctiva 6-dic-2026): the strip of days with the chosen one pressed and the
 * arrows to the day before and after, the set titled by its day («Picks de hoy», «Picks de ayer», «Picks del 3 de diciembre») with no trophy,
 * and under that title, on one line, its date and what it came to (UX-510). A day gone by is read by how it ended: each match with its
 * score and its pick on one line.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import { DailySetBlock } from "./DailySetBlock";
import { DayFacts, DayStrip } from "./DayNav";

setLocale("es");

const TODAY = "2026-12-06";

const query = (day: string) =>
  ({
    isPending: false,
    isError: false,
    data: {
      data: {
        day,
        timezone: "America/Bogota",
        evaluation_mode: false,
        reason: "no_qualified_picks",
        set: { items: [] },
      },
    },
  }) as never;

describe("the head of Picks", () => {
  test("the strip: seven days, today last and pressed, no day after today", () => {
    const html = renderToStaticMarkup(<DayStrip day={TODAY} today={TODAY} onDay={() => {}} />);
    expect(html.match(/data-testid="daily-day"/g)).toHaveLength(7);
    expect(html).toContain('aria-pressed="true"');
    expect(html).toMatch(
      /data-testid="daily-next"[^>]*disabled|disabled=""[^>]*data-testid="daily-next"/,
    );
    expect(html).not.toContain("daily-summary");
  });

  test("with days to come: today in the middle, tomorrow by its name, and nowhere to go after the last one (UX-617)", () => {
    const strip = (day: string) =>
      renderToStaticMarkup(<DayStrip day={day} today={TODAY} onDay={() => {}} ahead={3} />);
    const html = strip(TODAY);
    expect(html.match(/data-testid="daily-day"/g)).toHaveLength(7);
    expect(html).toContain(">Mañana<");
    const next = /<button[^>]*data-testid="daily-next"[^>]*>/;
    expect(next.exec(html)?.[0]).not.toContain("disabled=");
    expect(next.exec(strip("2026-12-09"))?.[0]).toContain("disabled=");
  });

  test("whose day it is, to a reader whose clock is not on Bogotá's, whatever the day holds (UX-630)", () => {
    const strip = () =>
      renderToStaticMarkup(<DayStrip day={TODAY} today={TODAY} onDay={() => {}} ahead={3} />);
    setTimeZone("America/Bogota"); // and not the one the file before this one left: run alone, there was none (IA-702)
    expect(strip()).not.toContain("daily-zone");
    setTimeZone("Europe/Madrid");
    try {
      expect(strip()).toContain("Días de picks en hora estándar de Colombia (GMT-5)");
    } finally {
      setTimeZone("America/Bogota");
    }
  });

  test("the facts: the date under «Picks de hoy», only the weekday when the title says the date; no summary of an empty set", () => {
    const html = renderToStaticMarkup(<DayFacts day={TODAY} today={TODAY} items={[]} />);
    expect(html).toContain("domingo, 6 de diciembre");
    expect(html).not.toContain("Hoy");
    expect(html).not.toContain("daily-summary");
    const before = renderToStaticMarkup(<DayFacts day="2026-12-03" today={TODAY} items={[]} />);
    expect(before).toContain(">jueves<");
    expect(before).not.toContain("diciembre");
  });

  test("a day gone by: its matches with their score, each pick on one line with its result, and no order to choose", async () => {
    const item = (rank: number, status: string, over = {}) => ({
      rank,
      pick_id: rank,
      match: {
        fixture_id: rank,
        kickoff_at: "2026-12-05T18:00:00Z",
        status_group: "finished",
        status_short: "FT",
        phase: "finished",
        competition: { id: 1, name: "Liga", country: null, logo_url: null, flag_url: null },
        home: { id: 1, name: `Local ${rank}`, logo_url: null },
        away: { id: 2, name: `Visita ${rank}`, logo_url: null },
        score_home: 2,
        score_away: 1,
      },
      market_key: "1X2",
      selection: "Home",
      line: "0",
      selected_at: "2026-12-05T12:00:00Z",
      odds: "2.10",
      p_model: "0.55",
      p_market: "0.46",
      ev: "0.15",
      status,
      profit_units: status === "WIN" ? "1.10" : "-1.00",
      user_status: "RECOMMENDED",
      ...over,
    });
    const of = (evaluation: boolean) =>
      renderPage(
        <DailySetBlock
          query={
            {
              isPending: false,
              isError: false,
              data: {
                data: {
                  day: "2026-12-05",
                  timezone: "America/Bogota",
                  evaluation_mode: evaluation,
                  reason: null,
                  set: { items: [item(1, "WIN"), item(2, "LOSS"), item(3, "WIN")] },
                },
              },
            } as never
          }
          nav={{ day: "2026-12-05", today: TODAY }}
        />,
      );
    const html = await of(false);
    expect(html).toContain("Picks de ayer");
    expect(html).toContain("3 picks · 2 ganados · 1 perdido");
    expect(html).toContain("+1,20 u");
    expect(html.match(/data-testid="started-match"/g)).toHaveLength(3);
    expect(html.match(/data-testid="result-badge"/g)).toHaveLength(3);
    expect(html).not.toContain('data-testid="daily-item"');
    expect(html).not.toContain('data-testid="daily-order"');
    expect(html).not.toContain('data-testid="daily-partial"');
    // the owner's evaluation records keep the whole card, with its audit
    expect(await of(true)).toContain('data-testid="daily-item"');
  });

  test("the set is titled by its day, with no trophy", async () => {
    const today = await renderPage(
      <DailySetBlock query={query(TODAY)} nav={{ day: TODAY, today: TODAY }} />,
    );
    expect(today).toContain("Picks de hoy");
    expect(today).toContain('data-testid="daily-facts"');
    expect(today).not.toContain("text-gold");
    const yesterday = await renderPage(
      <DailySetBlock query={query("2026-12-05")} nav={{ day: "2026-12-05", today: TODAY }} />,
    );
    expect(yesterday).toContain("Picks de ayer");
    const before = await renderPage(
      <DailySetBlock query={query("2026-12-03")} nav={{ day: "2026-12-03", today: TODAY }} />,
    );
    expect(before).toContain("Picks del 3 de diciembre");
    // a day gone by is not told as today (UX-424)
    expect(today).toContain("Hoy no hay picks");
    for (const day of [yesterday, before]) {
      expect(day).toContain("Ese día no hubo picks");
      expect(day).not.toContain("Hoy no hay picks");
    }
  });
});
