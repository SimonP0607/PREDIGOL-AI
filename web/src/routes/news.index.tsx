import { createFileRoute } from "@tanstack/react-router";
import { NewsFeedPage } from "@/product/news/NewsFeedPage";
import { titled } from "@/lib/i18n/head";

/**
 * The Noticias section (plan maestro UX/UI 2026, decision 2): shown only while FBI_NEWS_FEED is on; with the news of football over the
 * matches' own while FBI_NEWS_V2 is on too (UX-552).
 */
export const Route = createFileRoute("/news/")({
  head: titled("nav.news"),
  component: NewsFeedPage,
});
