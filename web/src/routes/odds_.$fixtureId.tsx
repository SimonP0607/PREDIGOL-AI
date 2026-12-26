import { createFileRoute } from "@tanstack/react-router";
import { MatchOddsPage } from "@/product/odds/board/MatchOddsPage";
import { titled } from "@/lib/i18n/head";

/** Every price of one match (láminas C02 and C04), as its own page: `v=movement` opens on how they have moved, `m` on a market. */
export const Route = createFileRoute("/odds_/$fixtureId")({
  head: titled("nav.odds"),
  validateSearch: (s: Record<string, unknown>): { v?: "movement"; m?: string } => ({
    ...(s["v"] === "movement" ? { v: "movement" as const } : {}),
    ...(typeof s["m"] === "string" && /^[a-z0-9_.]{1,80}$/.test(s["m"]) ? { m: s["m"] } : {}),
  }),
  component: function Page() {
    const { fixtureId } = Route.useParams();
    return <MatchOddsPage fixtureId={Number(fixtureId)} />;
  },
});
