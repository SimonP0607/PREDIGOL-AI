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
  backtesting: ["Backtesting", "Backtesting"],
  analytics: ["Analítica", "Analytics"],
  operation: ["Operación", "Operation"],
  learning: ["Aprendizaje", "Learning"],
  parlays: ["Parlays", "Parlays"],
  competitions: ["Competiciones", "Competitions"],
  teams: ["Equipos", "Teams"],
  players: ["Jugadores", "Players"],
  referees: ["Árbitros", "Referees"],
  rankings: ["Rankings", "Rankings"],
  dataTruth: ["Verdad de datos", "Data truth"],
  dataQuality: ["Calidad de datos", "Data quality"],
  system: ["Sistema", "System"],
  migration: ["Migración", "Migration"],
  users: ["Usuarios", "Users"],
  messages: ["Mensajes", "Messages"],
  product: ["Producto", "Product"],
  audit: ["Auditoría", "Audit"],
  settings: ["Ajustes", "Settings"],
  support: ["Soporte", "Support"],
  storage: ["Almacenamiento", "Storage"],
  announcements: ["Comunicados", "Communiqués"],
  payments: ["Avisos de pago", "Payment notices"],
} as const satisfies Record<string, readonly [string, string]>;

/** The head of a console route: «Aprendizaje · PrediGol Admin». */
export function consoleTitled(page: keyof typeof CONSOLE_TITLES) {
  return ({ matches }: { matches: ReadonlyArray<{ loaderData?: unknown }> }) => {
    const [es, en] = CONSOLE_TITLES[page];
    return {
      meta: [{ title: `${localeOfMatches(matches) === "en" ? en : es} · PrediGol Admin` }],
    };
  };
}
