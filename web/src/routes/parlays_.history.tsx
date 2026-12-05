import { createFileRoute } from "@tanstack/react-router";
import { ParlaysHistoryPage } from "@/product/parlays/ParlaysHistoryPage";
import { titled } from "@/lib/i18n/head";

/** «Historial de parlays» (lámina L05): the reader's own and PrediGol's, apart from the Parlays page. */
export const Route = createFileRoute("/parlays_/history")({
  head: titled("nav.parlays"),
  component: ParlaysHistoryPage,
});
