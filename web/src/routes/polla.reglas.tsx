import { createFileRoute } from "@tanstack/react-router";
import { RulesPage } from "@/product/pools/RulesPage";
import { titled } from "@/lib/i18n/head";

/** «La polla» (UX-563): its rules. */
export const Route = createFileRoute("/polla/reglas")({
  head: titled("nav.pool"),
  component: RulesPage,
});
