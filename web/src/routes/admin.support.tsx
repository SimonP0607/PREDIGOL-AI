import { createFileRoute } from "@tanstack/react-router";
import { SupportPage } from "@/admin/SupportPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/support")({
  head: consoleTitled("support"),
  component: SupportPage,
});
