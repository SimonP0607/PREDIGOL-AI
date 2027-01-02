/**
 * What a chat shows under the link of a «polla» (UX-632). The message that carries the link already says the group's name; under it the chat drew
 * the closed product's own words, of picks and prices. It says the invitation's words and one picture, the same for every group: neither its
 * name nor whether the link still leads to one.
 */
import { createIsomorphicFn } from "@tanstack/react-start";
import { getRequestHeader } from "@tanstack/react-start/server";
import { localeOfMatches, pageTitle } from "@/lib/i18n/head";
import { previewMeta, signedOut, type Preview } from "./preview";

/**
 * A chat asks in no language, and whoever invites writes in Spanish. The words are read here, by the server: imported at the top, the whole
 * catalog of «La polla» travelled in everybody's first visit.
 */
export async function invitation(): Promise<Preview> {
  const { invited } = (await import("@/locales/es/pools.json")).default;
  return {
    title: invited.title,
    description: `${invited.first}. ${invited.adults}`,
    image: "/share-1/polla.jpg",
  };
}

export const poolShare = createIsomorphicFn()
  .server(async (): Promise<Preview | null> =>
    signedOut(getRequestHeader("cookie")) ? invitation() : null,
  )
  .client((): Promise<Preview | null> | null => null);

/** The head of an invitation: its page's title and, for whoever draws a preview, what it may say. */
export function poolHead({
  matches,
  params,
  loaderData,
}: {
  matches: ReadonlyArray<{ loaderData?: unknown }>;
  params: { code: string };
  loaderData?: Preview | null | undefined;
}) {
  const title = { title: pageTitle(localeOfMatches(matches), "nav.pool") };
  return {
    meta: loaderData ? [title, ...previewMeta(`/polla/i/${params.code}`, loaderData)] : [title],
  };
}
