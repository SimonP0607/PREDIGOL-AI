import { createFileRoute } from "@tanstack/react-router";
import { GamePage } from "@/product/pools/GamePage";
import { titled } from "@/lib/i18n/head";

/** «La polla» (UX-563): a match that started, one by one. */
export const Route = createFileRoute("/polla/$id/$fixtureId")({
  head: titled("nav.pool"),
  component: GamePage,
});
