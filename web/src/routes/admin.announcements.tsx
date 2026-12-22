import { createFileRoute } from "@tanstack/react-router";
import { AnnouncementsPage } from "@/admin/AnnouncementsPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/announcements")({
  head: consoleTitled("announcements"),
  component: AnnouncementsPage,
});
