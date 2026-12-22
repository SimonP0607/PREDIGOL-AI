import { createFileRoute } from "@tanstack/react-router";
import { MigrationPage } from "@/admin/MigrationPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/migration")({
  head: consoleTitled("migration"),
  component: MigrationPage,
});
