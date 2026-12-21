/** The search of «Equipos» (UX-339): «?tab=players&c=…&team=…» opens «Jugadores» (FBI_PLAYERS_HUB); off, it is ignored. */
import type { HubSearch } from "@/product/players/PlayersHub";

/** What «Equipos» keeps in its address: the tab and, in «Jugadores», the competition and the team chosen (UX-339). */
export interface TeamsSearch extends HubSearch {
  tab?: "players";
}

/** The address's search, read without trusting it: anything else falls back to «Equipos». */
export function parseTeamsSearch(s: Record<string, unknown>): TeamsSearch {
  const out: TeamsSearch = {};
  if (s["tab"] === "players") out.tab = "players";
  const c = Number(s["c"]);
  if (Number.isInteger(c) && c > 0) out.c = c;
  const team = Number(s["team"]);
  if (Number.isInteger(team) && team > 0) out.team = team;
  return out;
}
