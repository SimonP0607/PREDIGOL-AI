import { createFileRoute } from "@tanstack/react-router";
import { AuditPage } from "@/admin/AuditPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/audit")({
  head: consoleTitled("audit"),
  component: AuditPage,
});
