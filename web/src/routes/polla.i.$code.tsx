import { createFileRoute } from "@tanstack/react-router";
import { InvitePage } from "@/product/pools/InvitePage";
import { titled } from "@/lib/i18n/head";

/** «La polla» (UX-563): the link of a group, public (`isInvitePath`). */
export const Route = createFileRoute("/polla/i/$code")({
  head: titled("nav.pool"),
  component: InvitePage,
});
