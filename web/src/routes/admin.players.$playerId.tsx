import { createFileRoute } from "@tanstack/react-router";
import { PageHeader } from "@/components/layout/PageHeader";
import { DATA_MODE } from "@/lib/api/mode";
import { PlayerLive } from "@/live/PlayersLive";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/players/$playerId")({
  head: consoleTitled("players"),
  component: Page,
});

function Page() {
  const { playerId } = Route.useParams();
  if (DATA_MODE !== "mock") return <PlayerLive playerId={playerId} />;
  return <PageHeader title="Player" description="Player profiles are read from the API only." />;
}
