/**
 * Lámina 11 (perfil de club), D3 del dueño (5-dic-2026, UX-307): the header with «Club · país», the name and the facts as
 * label and value; the tabs as underlined text; each section's title above its card; the next match on the pitch-green card
 * with the hour in its circle; the form's five results beside its title.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { MatchSummary, TeamDetail } from "@/lib/api/v1/types";
import { renderPage } from "@/product/match/phaseFixtures";
import { TeamPage } from "./TeamPage";

setLocale("es");

const match = (id: number, days: number, home: number, away: number, score: boolean) =>
  ({
    id,
    provider_fixture_id: id,
    kickoff_at: new Date(Date.now() + days * 864e5).toISOString(),
    status_short: score ? "FT" : "NS",
    status_group: score ? "finished" : "scheduled",
    round: "Clausura - Quadrangular - " + (6 + days),
    competition: { id: 49, name: "Primera A", country: "Colombia", logo_url: null, flag_url: null },
    home: { id: home, name: home === 5 ? "Bucaramanga" : "Rival " + home, logo_url: null },
    away: { id: away, name: away === 5 ? "Bucaramanga" : "Rival " + away, logo_url: null },
    score: score ? { home: 2, away: 1, ht_home: 1, ht_away: 0 } : null,
    odds: { snapshots: 0, bookmakers: 0, markets: 0 },
    predictions: 0,
    awaiting_result: false,
  }) as unknown as MatchSummary;

const detail = {
  team: { id: 5, provider_team_id: 5, name: "Bucaramanga", country: "Colombia", logo_url: null },
  venue: { name: "Alfonso López", city: "Bucaramanga", capacity: 25000 },
  record: { status: "empty", data: null, reason: null },
  recent: [match(1, -3, 5, 7, true), match(2, -7, 8, 5, true)],
  upcoming: [match(3, 1, 5, 9, false)],
} as unknown as TeamDetail;

describe("lámina 11 · perfil de club (UX-307)", () => {
  test("header, tabs, sections and the next match as the sheet draws them", async () => {
    const html = await renderPage(<TeamPage teamId="5" />, (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
      c.setQueryData(["v1", "team", "5"], { status: "ok", data: detail });
    });
    expect(html).toContain("Club · Colombia");
    expect(html).toContain('data-testid="profile-facts"');
    expect(html).toContain("Estadio");
    expect(html).toContain("Alfonso López, Bucaramanga");
    expect(html).toContain('role="tablist"');
    expect(html).toContain('aria-selected="true"');
    expect(html).toContain("surface-pitch");
    expect(html).toContain("Cuadrangular");
    expect(html).toContain("fecha 7");
    expect(html).toContain("Estadio Alfonso López");
    const form = html.indexOf('data-testid="profile-form-block"');
    expect(form).toBeGreaterThan(-1);
    expect(html.indexOf('data-testid="profile-form"', form)).toBeGreaterThan(form);
  });
});
