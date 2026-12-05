import { createFileRoute } from "@tanstack/react-router";
import { MatchOddsPage } from "@/product/odds/match/MatchOddsPage";
import { titled } from "@/lib/i18n/head";

/** Láminas C02 «Comparar casas» and C04 «Movimiento» of one match, as their own page. */
export const Route = createFileRoute("/odds_/$fixtureId")({
  head: titled("nav.odds"),
  validateSearch: (s: Record<string, unknown>) => ({
    v: s["v"] === "movement" ? ("movement" as const) : ("compare" as const),
    m: typeof s["m"] === "string" ? s["m"] : undefined,
  }),
  component: function Page() {
    const { fixtureId } = Route.useParams();
    return <MatchOddsPage fixtureId={Number(fixtureId)} />;
  },
});
