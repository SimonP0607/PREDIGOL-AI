/// <reference types="bun" />
/**
 * What Inicio takes from the reader's own choice (closing plan 3.2; UX-506), rendered: the players they follow with the state of the next
 * match of his team - the state as the data has it, a reason only for an absence -, their bells and whether the line-ups can
 * reach them, and the line that asks for their teams while they chose nothing. A failure shows with its reference and a retry -
 * never an empty list.
 */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { LiveApiError } from "@/lib/api/v1/client";
import type { MatchBell, MeToday, PlayerState, WatchedPlayer } from "@/lib/api/v1/types_me_today";
import {
  ChoosePrompt,
  LayersHold,
  MineFailed,
  NoticesBlock,
  PlayersBlock,
  type MeQuery,
} from "./ParaTi";
import { EditFavorites } from "./EditFavorites";
import { stateText } from "./playerState";

setLocale("es");
beforeEach(() => setTimeZone("America/Bogota"));
afterEach(() => setTimeZone("UTC"));

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

function text(markup: string): string {
  return markup
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Thursday 5 November 2026, 10:00 in Bogotá. */
const NOW = Date.parse("2026-11-05T15:00:00Z");
const H = 3_600_000;

const badge = (id: number, name: string) => ({ id, name, logo_url: null });
const competition = {
  id: 1,
  name: "Liga BetPlay",
  country: "Colombia",
  logo_url: null,
  flag_url: null,
};

function player(state: PlayerState, over: Partial<WatchedPlayer> = {}): WatchedPlayer {
  const match = state !== "no_match";
  return {
    id: 7,
    name: "James Rodríguez",
    position: "Midfielder",
    team: match ? badge(10, "Millonarios") : null,
    state,
    reason: null,
    next: match
      ? {
          fixture_id: 900,
          kickoff_at: new Date(NOW + 3 * H).toISOString(),
          competition,
          home: badge(10, "Millonarios"),
          away: badge(11, "Nacional"),
        }
      : null,
    ...over,
  };
}

const me = (over: Partial<MeToday> = {}): MeToday => ({
  personalization: true,
  chosen: true,
  players: [],
  markets: [],
  picks: null,
  notices: null,
  ...over,
});

function loaded(value: MeToday): MeQuery {
  return {
    isPending: false,
    isError: false,
    data: value,
    error: null,
    refetch: () => Promise.resolve(),
  } as unknown as MeQuery;
}
const failed = {
  isPending: false,
  isError: true,
  data: undefined,
  error: new LiveApiError("down", 503, "unavailable", "req-777"),
  refetch: () => Promise.resolve(),
} as unknown as MeQuery;

describe("Tus jugadores", () => {
  test("each player says what the next match of his team has for him, as the data has it", async () => {
    const markup = await html(
      <PlayersBlock
        now={NOW}
        players={[
          player("starter"),
          player("absent", { id: 8, name: "Radamel Falcao", reason: "Knee Injury" }),
          player("doubtful", { id: 9, name: "Duván Zapata", reason: "Muscle Injury" }),
          player("waiting", { id: 10, name: "Luis Díaz" }),
          player("no_match", { id: 11, name: "Jugador Viejo" }),
        ]}
      />,
    );
    const page = text(markup);
    expect(page).toContain("Tus jugadores");
    expect(page).toContain("Titular");
    expect(page).toContain("Baja · Lesión");
    expect(page).toContain("Duda · Lesión");
    expect(page).toContain("Alineación por confirmar");
    expect(page).toContain("Sin partido próximo");
    expect(markup).toContain('data-state="starter"');
    expect(markup).toContain('data-state="no_match"');
    expect(page).toContain("Millonarios – Nacional · Hoy 13:00");
    expect(markup).toContain('href="/matches/900#lineups"');
  });

  test("a player with no match to come is not a link and says no match: nothing is made up", async () => {
    const markup = await html(
      <PlayersBlock now={NOW} players={[player("no_match", { id: 11, name: "Jugador Viejo" })]} />,
    );
    expect(markup).not.toContain("<a ");
    expect(markup).not.toContain('data-testid="player-next"');
    expect(text(markup)).toContain("Sin partido próximo");
  });

  test("none followed: the block stays out", async () => {
    expect(text(await html(<PlayersBlock now={NOW} players={[]} />))).toBe("");
  });

  test("the way to change the favourites sits here only when no block above has it", async () => {
    const own = [player("starter")];
    const alone = await html(
      <PlayersBlock now={NOW} players={own} action={<button type="button">Cambiar</button>} />,
    );
    expect(text(alone)).toContain("Tus jugadores Cambiar");
    expect(await html(<PlayersBlock now={NOW} players={own} />)).not.toContain("<button");
  });

  test("a phone keeps three and a button opens the rest", async () => {
    const five = [1, 2, 3, 4, 5].map((id) => player("bench", { id, name: `Jugador ${id}` }));
    expect(text(await html(<PlayersBlock now={NOW} players={five} />))).toContain("Ver 2 más");
  });

  test("the reason only tells for an absence", () => {
    expect(stateText({ state: "starter", reason: "Knee Injury" })).toBe("Titular");
    expect(stateText({ state: "absent", reason: null })).toBe("Baja");
    expect(stateText({ state: "absent", reason: "Red Card" })).toBe("Baja · Sanción");
  });
});

describe("Tus avisos", () => {
  const bell = (fixture: number, minutes: number | null, at: number, goals = false): MatchBell => ({
    fixture_id: fixture,
    kickoff_at: new Date(at).toISOString(),
    minutes_before: minutes,
    goals,
    competition,
    home: badge(10, "Millonarios"),
    away: badge(11, "Nacional"),
  });
  const notices = (over: Partial<NonNullable<MeToday["notices"]>> = {}) => ({
    available: true,
    devices: 1,
    teams: true,
    bells: [],
    ...over,
  });

  test("their bells, soonest first, with the match and when; what happens to their teams reaches their devices", async () => {
    const markup = await html(
      <NoticesBlock
        teams
        now={NOW}
        me={me({
          notices: notices({ bells: [bell(900, 30, NOW + 3 * H), bell(901, 60, NOW + 30 * H)] }),
        })}
      />,
    );
    const page = text(markup);
    expect(page).toContain("Tus avisos");
    expect(page).toContain("Millonarios – Nacional");
    expect(page).toContain("30 minutos antes · 13:00");
    expect(page).toContain("1 hora antes");
    expect(markup).toContain('data-status="teamsOn"');
    expect(page).toContain("Te avisamos de los partidos de tus equipos.");
    expect(markup).not.toContain('data-testid="notices-link"');
  });

  test("no device: the notices are off, with the way to turn them on", async () => {
    const markup = await html(
      <NoticesBlock teams now={NOW} me={me({ notices: notices({ devices: 0 }) })} />,
    );
    expect(markup).toContain('data-status="noDevice"');
    expect(text(markup)).toContain(
      "Los avisos están apagados en todos tus dispositivos. Activar avisos",
    );
    expect(markup).toContain('href="/profile#notifications"');
  });

  test("a bell that asked only for what happens in the match says so, not how long before (UX-594)", async () => {
    const page = text(
      await html(
        <NoticesBlock
          teams
          now={NOW}
          me={me({
            notices: notices({
              bells: [bell(900, null, NOW + 3 * H, true), bell(901, null, NOW + 4 * H)],
            }),
          })}
        />,
      ),
    );
    expect(page).toContain("Cada gol y el final · 13:00");
    expect(page).toContain("Cuándo arranca y cómo van al descanso · 14:00");
  });

  test("nothing of their teams is told: said, with the way to change it", async () => {
    const markup = await html(
      <NoticesBlock teams now={NOW} me={me({ notices: notices({ teams: false }) })} />,
    );
    expect(markup).toContain('data-status="teamsOff"');
    expect(text(markup)).toContain("Los avisos de tus equipos están apagados. Cambiar");
  });

  test("nothing to say stays out: no bells and no invitation (notices off, or no team followed)", async () => {
    expect(
      text(
        await html(
          <NoticesBlock teams now={NOW} me={me({ notices: notices({ available: false }) })} />,
        ),
      ),
    ).toBe("");
    expect(
      text(await html(<NoticesBlock teams={false} now={NOW} me={me({ notices: notices() })} />)),
    ).toBe("");
    expect(text(await html(<NoticesBlock teams now={NOW} me={me({ notices: null })} />))).toBe("");
  });

  test("a reader with no team still sees their bells", async () => {
    const markup = await html(
      <NoticesBlock
        teams={false}
        now={NOW}
        me={me({ notices: notices({ bells: [bell(900, 15, NOW + H)] }) })}
      />,
    );
    expect(markup).toContain('data-testid="notices-bell"');
    expect(markup).not.toContain('data-testid="notices-status"');
  });

  test("more bells than shown: how many more", async () => {
    const bells = [1, 2, 3, 4, 5].map((i) => bell(900 + i, 30, NOW + i * H));
    const markup = await html(
      <NoticesBlock teams now={NOW} me={me({ notices: notices({ bells }) })} />,
    );
    expect(markup.match(/data-testid="notices-bell"/g)?.length).toBe(3);
    expect(text(markup)).toContain("Y 2 avisos más, en tus partidos");
  });
});

describe("the reader's favourites", () => {
  test("«Editar favoritos» is a button that opens its sheet, not a way out of Inicio", async () => {
    const markup = await html(<EditFavorites />);
    expect(text(markup)).toBe("Editar favoritos");
    expect(markup).toContain('data-testid="layer-edit"');
    expect(markup).not.toContain('href="/profile#football"');
  });

  test("without favourites: one line that asks for their teams, says what for and can be closed", async () => {
    const markup = await html(<ChoosePrompt />);
    expect(text(markup)).toBe("Elige tus equipos y verás primero sus partidos y noticias. Elegir");
    expect(markup).toContain('href="/profile#football"');
    expect(markup).toContain('data-testid="choose-prompt-close"');
    expect(markup).toContain('aria-label="Cerrar"');
  });
});

describe("LayersHold", () => {
  test("while the page learns its layers: one busy block as tall as the screen, so nothing below it is pushed", async () => {
    const markup = await html(<LayersHold />);
    expect(markup).toContain('data-testid="home-layers-hold"');
    expect(markup).toContain('aria-busy="true"');
    expect(markup).toContain('aria-label="Cargando…"');
    expect(markup).toContain("min-h-svh");
    // placeholders only: no text and no prompt - nothing that would be painted twice
    expect(text(markup)).toBe("");
    expect(markup).not.toContain("choose-prompt");
  });
});

describe("when the reader's part cannot be read", () => {
  test("its reference and a retry, once - never an empty list", async () => {
    const markup = await html(<MineFailed query={failed} />);
    expect(markup).toContain('data-testid="for-you-failed"');
    expect(text(markup)).toContain("req-777");
    expect(text(markup)).toContain("Reintentar");
  });

  test("nothing while it is fine, and nothing over what is already read", async () => {
    expect(await html(<MineFailed query={loaded(me())} />)).toBe("");
    const stale = { ...loaded(me()), isError: true } as unknown as MeQuery;
    expect(await html(<MineFailed query={stale} />)).toBe("");
  });
});
