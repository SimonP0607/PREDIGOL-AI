import { createFileRoute } from "@tanstack/react-router";
import { PoolPage } from "@/product/pools/PoolPage";
import { titled } from "@/lib/i18n/head";

/** «La polla» (UX-563): one group, with its round, its table and its people. */
export const Route = createFileRoute("/polla/$id/")({
  head: titled("nav.pool"),
  component: PoolPage,
});
