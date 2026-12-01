import { createFileRoute } from "@tanstack/react-router";
import { ItemPage } from "@/product/news/ItemPage";
import { titled } from "@/lib/i18n/head";

/** One news item of a match (maqueta 09): from the match's news, shown while FBI_NEWS_FEED is on, with or without News v2. */
export const Route = createFileRoute("/news/item/$fixtureId/$itemId")({
  head: titled("nav.news"),
  component: Page,
});

function Page() {
  const { fixtureId, itemId } = Route.useParams();
  return <ItemPage fixtureId={fixtureId} itemId={itemId} />;
}
