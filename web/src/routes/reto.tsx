import { createFileRoute } from "@tanstack/react-router";
import { ChallengePage } from "@/product/challenge/ChallengePage";
import { titled } from "@/lib/i18n/head";

/** «El reto del día» (UX-526): the hidden player of the day. Its address is the one that is shared, so it is short. */
export const Route = createFileRoute("/reto")({
  head: titled("nav.challenge"),
  component: ChallengePage,
});
