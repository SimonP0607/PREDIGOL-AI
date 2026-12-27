import { createFileRoute } from "@tanstack/react-router";
import { ServesPage } from "@/product/serves/ServesPage";
import { titled } from "@/lib/i18n/head";

/** «Qué le sirve a tu equipo» (UX-532): what each result does to the place of the clubs the reader follows. */
export const Route = createFileRoute("/que-le-sirve")({
  head: titled("nav.serves"),
  component: ServesPage,
});
