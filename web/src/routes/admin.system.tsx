import { createFileRoute } from "@tanstack/react-router";
import { ModulePlaceholder } from "@/components/layout/ModulePlaceholder";
import { DATA_MODE } from "@/lib/api/mode";
import { AdminLive } from "@/live/AdminLive";
import { consoleTitled } from "@/lib/i18n/consoleHead";

const DESCRIPTION =
  "Private operations view: worker, quota, migration, captures, errors, quality, backups, versions.";

export const Route = createFileRoute("/admin/system")({
  head: consoleTitled("system"),
  component: Page,
});

function Page() {
  if (DATA_MODE !== "mock") return <AdminLive />;
  return (
    <ModulePlaceholder
      breadcrumb={[{ label: "System" }, { label: "System / Admin" }]}
      title="System / Admin"
      description={DESCRIPTION}
      purpose="The admin view reads the running system and has no demo version."
      sections={[
        { title: "Operations", description: "From GET /admin/overview.", state: "blocked" },
      ]}
      dataNeeds={["GET /admin/overview"]}
    />
  );
}
