import { createFileRoute } from "@tanstack/react-router";
import { NewPoolPage } from "@/product/pools/NewPoolPage";
import { titled } from "@/lib/i18n/head";

/** «La polla» (UX-563): a new group. */
export const Route = createFileRoute("/polla/crear")({
  head: titled("nav.pool"),
  component: NewPoolPage,
});
