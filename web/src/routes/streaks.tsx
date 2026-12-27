import { createFileRoute } from "@tanstack/react-router";
import { StreaksPage } from "@/product/streaks/StreaksPage";
import { titled } from "@/lib/i18n/head";

/** «Rachas» (UX-522): what the teams that play soon have been repeating. */
export const Route = createFileRoute("/streaks")({
  head: titled("nav.streaks"),
  component: StreaksPage,
});
