import { createFileRoute } from "@tanstack/react-router";
import { PageHeader } from "@/components/layout/PageHeader";
import { DATA_MODE } from "@/lib/api/mode";
import { RefereeLive } from "@/live/RefereesLive";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/referees/$refereeId")({
  head: consoleTitled("referees"),
  component: Page,
});

function Page() {
  const { refereeId } = Route.useParams();
  if (DATA_MODE !== "mock") return <RefereeLive refereeId={refereeId} />;
  return <PageHeader title="Referee" description="Referee identity is read from the API only." />;
}
