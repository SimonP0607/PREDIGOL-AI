import { createFileRoute } from "@tanstack/react-router";
import { ConfirmNewEmailPage } from "@/product/auth/ConfirmNewEmailPage";
import { titled } from "@/lib/i18n/head";

/** UX-544: public, for whoever has the new mailbox; the link's token travels in the fragment, never to the server. */
export const Route = createFileRoute("/confirm-new-email")({
  head: titled("auth.account.newEmailTitle"),
  component: ConfirmNewEmailPage,
});
