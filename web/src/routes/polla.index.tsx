import { createFileRoute } from "@tanstack/react-router";
import { PoolsPage } from "@/product/pools/PoolsPage";
import { titled } from "@/lib/i18n/head";

/** «La polla» (UX-563): the reader's groups. */
export const Route = createFileRoute("/polla/")({
  head: titled("nav.pool"),
  component: PoolsPage,
});
