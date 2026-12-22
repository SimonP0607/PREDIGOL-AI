import { createFileRoute } from "@tanstack/react-router";
import { ParlayLabPage } from "@/admin/parlaylab/ParlayLabPage";
import { consoleTitled } from "@/lib/i18n/consoleHead";

export const Route = createFileRoute("/admin/parlays")({
  head: consoleTitled("parlays"),
  component: ParlayLabPage,
});
