import { createFileRoute } from "@tanstack/react-router";
import { TvPage } from "@/product/tv/TvPage";
import { titled } from "@/lib/i18n/head";

/** «Dónde verlo» (UX-534): the hour and the channel of each match, in Colombia. */
export const Route = createFileRoute("/donde-verlo")({
  head: titled("nav.tv"),
  component: TvPage,
});
