/// <reference types="bun" />
/** UX-350: what contract C-09 adds to a club's profile (lámina 11) - coach, foundation, absences, leagues won - and its squad today. */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { TeamDetail } from "@/lib/api/v1/types";
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { renderPage } from "@/product/match/phaseFixtures";
import { clubExtras, type ClubAbsence, type ClubProfileAnswer } from "./clubProfile";
import { TeamPage } from "./TeamPage";

setLocale("es");

const missing = (missing_reason: string) => ({ missing_reason }) as never;
const hoursAgo = (h: number) => new Date(Date.now() - h * 36e5).toISOString();

const absence = (over: Partial<ClubAbsence>): ClubAbsence => ({
  player_id: 14,
  name: "B. Restrepo",
  status: "baja",
  basis: "proveedor",
  source: "API-Football (parte de bajas)",
  known_at: hoursAgo(900),
  ...over,
});

const answer = (over: Partial<NonNullable<ClubProfileAnswer["team"]>> = {}): ClubProfileAnswer => ({
  team: {
    header: { founded: 1947, coach: { name: "G. Moreno" } },
    availability: {
      report_checked_at: hoursAgo(10),
      unavailable: {
        items: [
          absence({ status: "sancionado" }),
          absence({
            player_id: missing("sin_datos"),
            name: "K. Pardo",
            status: "duda",
            basis: "un_medio",
            source: "Diario Ejemplo",
            known_at: hoursAgo(20),
          }),
        ],
      },
    },
    squad: { players: { items: [{ player_id: 14, position: "midfielder" }] } },
    honours: {
      computed: {
        items: [
          { competition: { id: 1, name: "Liga Andina" }, season: 2022 },
          { competition: { id: 1, name: "Liga Andina" }, season: 2025 },
        ],
      },
      since_season: 2018,
    },
    ...over,
  },
});

const detail = {
  team: { id: 5, provider_team_id: 5, name: "Cordillera", country: "Colombia", logo_url: null },
  venue: { name: "El Mirador", city: "Ciudad Ejemplo", capacity: 25000 },
  record: { status: "empty", data: null, reason: null },
  recent: [],
  upcoming: [],
} as unknown as TeamDetail;

const player = (id: number, over: Partial<PlayerSummary>) =>
  ({
    id,
    name: `Jugador ${id}`,
    position: "Attacker",
    apps: 10,
    minutes: 800,
    goals: 1,
    assists: 0,
    avg_rating: "7.05",
    club_source: "squad",
    ...over,
  }) as PlayerSummary;

const page = (
  profile: ClubProfileAnswer | null,
  { tab, players }: { tab?: string; players?: PlayerSummary[] } = {},
) =>
  renderPage(
    <TeamPage teamId="5" />,
    (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
      c.setQueryData(["v1", "team", "5"], { status: "ok", data: detail });
      if (profile) c.setQueryData(["v1", "team-profile", "5"], { status: "ok", data: profile });
      if (players) c.setQueryData(["v1", "players", "", 5], { status: "ok", data: players });
    },
    tab ? `/?tab=${tab}` : "/",
  );

describe("what C-09 says, as the page reads it", () => {
  test("a value that is missing is null, and a club's leagues go with the newest season first", () => {
    const got = clubExtras(answer());
    expect(got).toMatchObject({ coach: "G. Moreno", founded: 1947, since: 2018 });
    expect(got?.leagues).toEqual([{ id: 1, name: "Liga Andina", seasons: [2025, 2022] }]);
    expect(got?.report?.absences.map((a) => a.name)).toEqual(["B. Restrepo", "K. Pardo"]);
    const bare = clubExtras(
      answer({
        header: { founded: missing("sin_datos"), coach: missing("sin_datos") },
        availability: missing("sin_cobertura"),
      }),
    );
    expect(bare).toMatchObject({ coach: null, founded: null, report: null });
    expect(clubExtras(null)).toBeNull();
  });
});

describe("the club's page (lámina 11)", () => {
  test("the coach and the foundation among its facts, who may miss the next match and the leagues won", async () => {
    const html = await page(answer());
    expect(html).toContain("Técnico");
    expect(html).toContain("G. Moreno");
    expect(html).toContain("1947");
    const block = html.slice(html.indexOf('data-testid="profile-absences"'));
    expect(block).toContain("Quién falta en el próximo partido");
    expect(block).toContain('href="/players/14"');
    expect(block).toContain("Sancionado");
    expect(block).toContain("Mediocampista");
    expect(block).toContain("Un medio · Diario Ejemplo · hace 20 h");
    expect(block).toContain("Revisado hace 10 h.");
    expect(html).toContain("Ligas ganadas");
    expect(html).toContain("desde 2018");
    expect(html).toContain("2025, 2022");
  });

  test("a report that names nobody is not nobody missing (UX-558); without a report there is no block", async () => {
    const report = {
      report_checked_at: hoursAgo(10),
      unavailable: { items: [], missing_reason: "sin_resultados" },
    };
    const empty = await page(answer({ availability: report }));
    expect(empty).toContain(
      "No hay reporte de bajas para este partido (no significa que no falte nadie).",
    );
    expect(empty).not.toContain("Por ahora no falta nadie");
    const without = await page(answer({ availability: missing("sin_cobertura") }));
    expect(without).not.toContain("Quién falta en el próximo partido");
  });

  test("while C-09 answers, its facts keep their place", async () => {
    const html = await page(null);
    expect(html).toContain("Técnico");
    expect(html).toContain("Fundación");
    expect(html).not.toContain("Quién falta en el próximo partido");
  });
});

describe("the tab «Nómina»", () => {
  const squad = [
    player(14, { name: "B. Restrepo", position: "Midfielder", shirt_number: 14 }),
    player(9, { name: "J. Ramírez", shirt_number: 9, minutes: 1512, goals: 9 }),
    player(7, { name: "A. Torres", shirt_number: 7, minutes: 1388, goals: 12 }),
    player(1, { name: "D. Mejía", position: "G", shirt_number: 1, avg_rating: null }),
  ];

  test("by position, most minutes first, each with his number and whether he may miss the next match", async () => {
    const html = await page(answer(), { tab: "squad", players: squad });
    const at = (text: string) => html.indexOf(text);
    expect(at("Arqueros")).toBeLessThan(at("Mediocampistas"));
    expect(at("Mediocampistas")).toBeLessThan(at("Delanteros"));
    expect(at("J. Ramírez")).toBeLessThan(at("A. Torres"));
    expect(html).toContain("Número 9");
    const row = html.slice(at("B. Restrepo"), at("Delanteros"));
    expect(row).toContain("Sancionado");
    expect(html).toContain("Nómina actual. Las cifras son de esta temporada");
    expect(html).toContain("Ordenar por goles");
  });

  test("a league without figures per player shows who they are, never a column of zeros", async () => {
    const names = squad.map((p) => ({ ...p, apps: 0, minutes: null, goals: null, assists: null }));
    const html = await page(answer(), { tab: "squad", players: names });
    expect(html).not.toContain("squad-sort-minutes");
    expect(html).toContain("Cobertura limitada: no hay cifras por jugador de esta competición.");
  });

  test("a side whose squad the provider does not give says who has played", async () => {
    const played = squad.map((p) => ({ ...p, club_source: "appearances" }));
    const html = await page(answer(), { tab: "squad", players: played });
    expect(html).toContain("Quienes han jugado con el equipo en los últimos 400 días");
  });
});
