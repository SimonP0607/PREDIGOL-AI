/**
 * Lámina 11 (perfil de club), D3 del dueño (5-dic-2026, UX-307): the header with «Club · país», the name and the facts as
 * label and value; the tabs as underlined text; each section's title above its card; the next match on the pitch-green card
 * with the hour in its circle; the form's five results beside its title.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { MatchSummary, TeamDetail } from "@/lib/api/v1/types";
import { renderPage } from "@/product/match/phaseFixtures";
import type {
  CompetitionTable,
  RowZone,
  StandingsTable,
  TableRow,
} from "@/lib/api/v1/types_center";
import { club, told, x } from "@/product/competitions/outlookFixture";
import { TableExcerpt, TeamPage } from "./TeamPage";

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
    const strip = html.indexOf('data-testid="profile-form"', form);
    expect(strip).toBeGreaterThan(form);
    // UX-438: the squares are a drawing; the way to each match is its row, a finger tall
    expect(html.slice(strip, html.indexOf("</ol>", strip))).not.toContain("<a ");
    const rows = html.indexOf('data-testid="profile-form-rows"');
    expect(html.slice(rows, html.indexOf("</ol>", rows))).toContain('href="/matches/');
    // at a desk its season by competition closes the narrow column, under where it stands and what comes next (UX-590)
    const blocks = (part: string) => [...part.matchAll(/data-block="(\w+)"/g)].map((m) => m[1]);
    const side = html.indexOf("<aside");
    expect(blocks(html.slice(0, side))).toEqual(["next", "serves", "absences", "form", "outlook"]);
    expect(blocks(html.slice(side))).toEqual(["table", "calendar", "season", "honours"]);
    // nothing is said of how its season ends until there is something to say
    expect(html).not.toContain('data-testid="profile-outlook"');
  });

  test("how its season ends, with what its next match changes and the way to the whole league (UX-635)", async () => {
    const it = club(5, "Bucaramanga", [x(0.04), x(0.39), x(0.11), x(0.001)], {
      place: 3,
      places: [0.04, 0.1, 0.15, 0.3, 0.2, 0.11, 0.06, 0.04],
      ends_with: { low: 28, mid: 32, high: 36 },
    });
    const draw = (d: TeamDetail, id = "5") =>
      renderPage(<TeamPage teamId={id} />, (c) => {
        c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
        c.setQueryData(["v1", "team", id], { status: "ok", data: d });
        c.setQueryData(["v1", "season-outlook", "49"], { status: "ok", data: told([it]) });
      });
    const html = await draw(detail);
    const block = html.slice(html.indexOf('data-testid="profile-outlook"'));
    expect(block).toContain("Cómo termina su temporada");
    expect(block).toContain('href="/competitions/49?tab=outlook"');
    expect(block).toContain("Bucaramanga entra a la Champions League en 39 de cada 100");
    expect(block).toContain(
      "8 de cada 10 veces acaba entre el 2.º y el 6.º. En puntos, entre 28 y 36.",
    );
    // a club that is not in that league's figures has no block
    const other = { ...detail, team: { ...detail.team, id: 6, name: "Otro" } } as TeamDetail;
    expect(await draw(other, "6")).not.toContain('data-testid="profile-outlook"');
  });
});

describe("the phase table's marks (UX-325)", () => {
  const row = (rank: number, description: string | null): TableRow => ({
    rank,
    team_id: 100 + rank,
    team: `Equipo ${rank}`,
    played: 20,
    wins: 5,
    draws: 5,
    losses: 10,
    goals_for: 20,
    goals_against: 30,
    points: 60 - rank * 2,
    form: null,
    group: null,
    description,
  });
  // League Two as production had it on 15-dic: the two last rows «Relegation - National League», under a green mark
  const rows = Array.from({ length: 24 }, (_, i) => {
    const rank = i + 1;
    if (rank <= 3) return row(rank, "Promotion - League One");
    if (rank <= 7) return row(rank, "Promotion - League One (Play Offs: Semi-finals)");
    if (rank === 22) return row(rank, "Relegation Play-offs");
    if (rank >= 23) return row(rank, "Relegation - National League");
    return row(rank, null);
  });
  const table: CompetitionTable = {
    competition_id: 104,
    season: 2026,
    snapshot_at: new Date().toISOString(),
    rows,
    tables: [
      {
        key: "regular",
        label: "League Two",
        stage: null,
        stages: [],
        phase: null,
        kind: "full",
        method: "single",
        agreement: "",
        note: "",
        is_current: true,
        rows,
      } as StandingsTable,
    ],
  };

  test("a row that goes down is red, a play-off blue, the legend names them and says whose marks they are", async () => {
    const html = await renderPage(
      <TableExcerpt competitionId={104} teamId={123} teamName="Equipo 23" matches={[]} />,
      (c) => c.setQueryData(["v1", "standings", "104", "newest"], { status: "ok", data: table }),
    );
    expect(html).toContain('data-mark="down"');
    expect(html).toContain('aria-label="Desciende"');
    expect(html).toContain('title="Relegation - National League"');
    expect(html).toContain("bg-negative");
    expect(html).toContain('data-mark="playoff"');
    expect(html).toContain("Promoción o playoff de permanencia");
    expect(html).toContain("Según la tabla de la competición");
    expect(html).not.toContain("según el reglamento");
  });

  test("won, drawn and lost go by the card's own width, and no team's name is cut (UX-346)", async () => {
    const html = await renderPage(
      <TableExcerpt competitionId={104} teamId={123} teamName="Equipo 23" matches={[]} />,
      (c) => c.setQueryData(["v1", "standings", "104", "newest"], { status: "ok", data: table }),
    );
    // in the header and in every row
    const cells = html.match(/hidden @\[22rem\]:table-cell/g)?.length ?? 0;
    expect(cells).toBe(3 * (html.match(/<tr/g)?.length ?? 0));
    expect(html).toContain("@container");
    expect(html).not.toContain("sm:table-cell");
    expect(html).not.toContain("truncate");
  });

  // UX-326 (IA-391): a table whose zones were read with the season's rules paints them, never the provider's words
  const reviewedRow = (
    rank: number,
    zone: RowZone | null,
    place: string | null,
    description: string | null,
  ): TableRow => ({
    ...row(rank, description),
    zone,
    place,
  });
  const premier = Array.from({ length: 20 }, (_, i) => {
    const rank = i + 1;
    if (rank === 1)
      return reviewedRow(rank, "title", "title", "Promotion - Champions League (League phase: )");
    if (rank <= 4)
      return reviewedRow(rank, "europe", "ucl", "Promotion - Champions League (League phase: )");
    if (rank === 5)
      return reviewedRow(rank, "europe", "uel", "Promotion - Europa League (League phase: )");
    if (rank === 16) return reviewedRow(rank, "relegation", "relegation_playoff", null);
    // the provider's words still say relegation, but the season's rules do not: no mark
    if (rank === 17) return reviewedRow(rank, null, null, "Relegation - Championship");
    if (rank >= 18)
      return reviewedRow(rank, "relegation", "relegation", "Relegation - Championship");
    return reviewedRow(rank, null, null, null);
  });
  const reviewed = (rows: TableRow[]): CompetitionTable => ({
    ...table,
    competition_id: 39,
    rows,
    tables: [
      {
        ...(table.tables?.[0] as StandingsTable),
        label: "Premier League",
        rows,
        zones_reviewed: true,
      },
    ],
  });

  test("by the season's rules: the place on hover and for a screen reader, the legend says so (UX-326)", async () => {
    const bottom = await renderPage(
      <TableExcerpt competitionId={39} teamId={118} teamName="Equipo 18" matches={[]} />,
      (c) =>
        c.setQueryData(["v1", "standings", "39", "newest"], {
          status: "ok",
          data: reviewed(premier),
        }),
    );
    expect(bottom).toContain('data-reviewed="true"');
    expect(bottom).toContain("Según el reglamento de la temporada");
    expect(bottom).not.toContain("Según el proveedor de datos");
    expect(bottom.match(/data-mark="down"/g)?.length).toBe(3);
    expect(bottom.match(/data-mark="playoff"/g)?.length).toBe(1);
    expect(bottom).toContain('aria-label="Desciende: Descenso directo"');
    expect(bottom).toContain(
      'aria-label="Promoción o playoff de permanencia: Playoff de permanencia"',
    );
    expect(bottom).not.toContain('title="Relegation - Championship"');
    const top = await renderPage(
      <TableExcerpt competitionId={39} teamId={103} teamName="Equipo 3" matches={[]} />,
      (c) =>
        c.setQueryData(["v1", "standings", "39", "newest"], {
          status: "ok",
          data: reviewed(premier),
        }),
    );
    expect(top).toContain('aria-label="Clasifica o asciende: Champions League"');
    expect(top).toContain('aria-label="Clasifica o asciende: Título"');
    expect(top).toContain('title="Europa League"');
    expect(top).not.toContain('data-mark="down"');
  });
});
