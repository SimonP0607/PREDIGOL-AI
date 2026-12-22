import { createFileRoute } from "@tanstack/react-router";
import { PlayerPage } from "@/product/teams/PlayerPage";
import { parsePlayerTab, type PlayerTab } from "@/product/teams/playerTabs";
import { titled } from "@/lib/i18n/head";

/**
 * The profile of a player (plan maestro unificado, UX-156; maqueta 13; in tabs since UX-327, láminas J02 a J04): shown
 * only while FBI_PROFILES is on. `?tab=` opens Partidos, Estadísticas or Trayectoria; Resumen carries none.
 */
export const Route = createFileRoute("/players/$playerId")({
  head: titled("profiles.playerTitle"),
  validateSearch: (s: Record<string, unknown>): { tab?: PlayerTab } => {
    const tab = parsePlayerTab(s["tab"]);
    return tab === "summary" ? {} : { tab };
  },
  component: Player,
});

function Player() {
  const { playerId } = Route.useParams();
  return <PlayerPage playerId={playerId} />;
}
