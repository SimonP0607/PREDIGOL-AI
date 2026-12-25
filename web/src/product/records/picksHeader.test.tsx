/**
 * The head of Picks (láminas K01 y K08, auditoría correctiva 6-dic-2026): the strip of days with the chosen one pressed and the
 * arrows to the day before and after, the set titled by its day («Picks de hoy», «Picks de ayer», «Picks del 3 de diciembre») with no trophy,
 * and the day's date and what it came to under that title.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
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

  test("the facts: the day's word and date, without a summary when the set is empty", () => {
    const html = renderToStaticMarkup(<DayFacts day={TODAY} today={TODAY} items={[]} />);
    expect(html).toContain("Hoy · ");
    expect(html).toContain("6 de diciembre");
    expect(html).not.toContain("daily-summary");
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
    expect(today).toContain("Hoy no hay picks de PrediGol");
    for (const day of [yesterday, before]) {
      expect(day).toContain("Ese día no hubo picks de PrediGol");
      expect(day).not.toContain("Hoy no hay picks");
    }
  });
});
