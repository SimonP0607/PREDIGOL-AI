/**
 * The title of each page of the console, in the language it is served in and with the menu's own words (UX-376). They are written here
 * because the console's catalog comes with its frame (src/admin/words.ts), after a route has named its page; consoleHead.test.ts
 * checks that both say the same. A title and nothing else: no one shares a page behind the owner's session.
 */
import { localeOfMatches } from "./head";

/** As the menu's keys (`admin.nav.*`): Spanish and English. */
export const CONSOLE_TITLES = {
  overview: ["Resumen", "Overview"],
  picks: ["Picks (investigación)", "Picks (research)"],
  performance: ["Rendimiento", "Performance"],
  odds: ["Explorador de cuotas", "Odds explorer"],
  models: ["Modelos", "Models"],
  backtesting: ["Pruebas", "Backtesting"],
  analytics: ["Analítica", "Analytics"],
  operation: ["Operación", "Operation"],
  learning: ["Aprendizaje", "Learning"],
  parlays: ["Parlays", "Parlays"],
  competitions: ["Competiciones", "Competitions"],
  teams: ["Equipos", "Teams"],
  players: ["Jugadores", "Players"],
  referees: ["Árbitros", "Referees"],
  rankings: ["Fuerza de los equipos", "Rankings"],
  dataTruth: ["Auditoría de los datos", "Data truth"],
  dataQuality: ["Calidad de los datos", "Data quality"],
  system: ["Estado del sistema", "System status"],
  migration: ["Carga del histórico", "History load"],
  users: ["Usuarios", "Users"],
  messages: ["Correos", "E-mails"],
  product: ["Uso", "Usage"],
  audit: ["Actividad", "Activity"],
  settings: ["Ajustes", "Settings"],
  support: ["Soporte", "Support"],
  storage: ["Espacio en disco", "Disk space"],
  announcements: ["Comunicados", "Announcements"],
  payments: ["Pagos", "Payments"],
} as const satisfies Record<string, readonly [string, string]>;

/** The head of a console route: «Aprendizaje · Consola de PrediGol». */
export function consoleTitled(page: keyof typeof CONSOLE_TITLES) {
  return ({ matches }: { matches: ReadonlyArray<{ loaderData?: unknown }> }) => {
    const [es, en] = CONSOLE_TITLES[page];
    const title =
      localeOfMatches(matches) === "en"
        ? `${en} · PrediGol console`
        : `${es} · Consola de PrediGol`;
    return { meta: [{ title }] };
  };
}
