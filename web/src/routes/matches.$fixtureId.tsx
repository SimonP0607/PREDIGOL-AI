import { createFileRoute } from "@tanstack/react-router";
import { MatchPage } from "@/product/match/MatchPage";
import { matchHead, matchShare } from "@/lib/share/matchShare";

export const Route = createFileRoute("/matches/$fixtureId")({
  // The section (`?s=noticias`), the pick a link comes from (`?pick=45`, «Más sobre este pick») and the market «Mercados»
  // opens on (`?m=goals_over_under.FT.match`, from Cuotas): all read from the address by the match itself, named here so a
  // link can write them.
  validateSearch: (
    s: Record<string, unknown>,
  ): { s?: string | undefined; pick?: number | undefined; m?: string | undefined } => {
    const pick = Number(s["pick"]);
    return {
      s: typeof s["s"] === "string" ? s["s"] : undefined,
      pick: Number.isInteger(pick) && pick > 0 ? pick : undefined,
      m: typeof s["m"] === "string" && s["m"].length <= 80 ? s["m"] : undefined,
    };
  },
  // The preview of its link in a chat, for whoever asks without a session (FE-013); null for a reader, and in the browser.
  loader: ({ params }) => matchShare(params.fixtureId),
  head: matchHead,
  component: MatchRoute,
});

function MatchRoute() {
  const { fixtureId } = Route.useParams();
  return <MatchPage fixtureId={fixtureId} />;
}
