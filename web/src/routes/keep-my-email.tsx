import { createFileRoute } from "@tanstack/react-router";
import { KeepEmailPage } from "@/product/auth/KeepEmailPage";
import { titled } from "@/lib/i18n/head";

/** UX-544: public, for whoever has the address in use; the link's token travels in the fragment, never to the server. */
export const Route = createFileRoute("/keep-my-email")({
  head: titled("auth.account.keepEmailTitle"),
  component: KeepEmailPage,
});
