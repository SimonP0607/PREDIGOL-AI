import { createFileRoute } from "@tanstack/react-router";
import { MessagesPage } from "@/admin/MessagesPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/messages")({
  head: consoleTitled("messages"),
  component: MessagesPage,
});
