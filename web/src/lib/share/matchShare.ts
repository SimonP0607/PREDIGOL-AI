/**
 * What a chat shows under the link of a match (PM-14-09, OP-49; FE-013). Whoever draws the preview of a link asks for the page without a session,
 * and gets the closed product's: a title that says nothing. For that visitor alone the server asks the API what may be said of the match - the two
 * teams, the competition, the hour or the final score, and the address of its picture (`GET /share/matches/{id}`, public) - and writes it in
 * the head. A reader with a session needs no preview and waits for nothing; in the browser this answers null at once. While
 * FBI_SHARE_CARD is off the API answers 404 and the head stays as it was.
 */
import { createIsomorphicFn } from "@tanstack/react-start";
import { getRequestHeader } from "@tanstack/react-start/server";
import { localeOfMatches, pageTitle } from "@/lib/i18n/head";

export interface MatchShare {
  title: string;
  description: string;
  /** The picture's path on PrediGol's own origin. */
  image: string;
}

/** The API as the web's container reaches it; the development server's own when it says where. */
const API: string =
  (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env?.[
    "FBI_API_PROXY"
  ] ?? "http://api:8000";
/** The page does not wait for the preview: past this it is served without it. */
const WAIT_MS = 600;

/** The API's answer, or null for anything that is not one: the head never carries half a preview. */
export function shareOf(body: unknown): MatchShare | null {
  const b = body as Partial<Record<keyof MatchShare, unknown>> | null;
  return typeof b?.title === "string" &&
    typeof b.description === "string" &&
    typeof b.image === "string" &&
    b.image.startsWith("/api/v1/share/")
    ? { title: b.title, description: b.description, image: b.image }
    : null;
}

/** Does this visitor need the preview? A number for a match, and no session. */
export function needsPreview(fixtureId: string, cookie: string | null | undefined): boolean {
  return /^[1-9]\d{0,9}$/.test(fixtureId) && !/predigol_session=/.test(cookie ?? "");
}

export const matchShare = createIsomorphicFn()
  .server(async (fixtureId: string): Promise<MatchShare | null> => {
    if (!needsPreview(fixtureId, getRequestHeader("cookie"))) return null;
    try {
      const from = getRequestHeader("x-forwarded-for"); // the visitor's address, for the API's own limit
      const answer = await fetch(`${API}/api/v1/share/matches/${fixtureId}`, {
        headers: from ? { "x-forwarded-for": from } : {},
        signal: AbortSignal.timeout(WAIT_MS),
      });
      return answer.ok ? shareOf(await answer.json()) : null;
    } catch {
      return null;
    }
  })
  .client((_fixtureId: string): Promise<MatchShare | null> | null => null);

/** The head of a match's page: its title and, for whoever draws a preview, what it may say. */
export function matchHead({
  matches,
  params,
  loaderData,
}: {
  matches: ReadonlyArray<{ loaderData?: unknown }>;
  params: { fixtureId: string };
  loaderData?: MatchShare | null | undefined;
}) {
  const title = { title: pageTitle(localeOfMatches(matches), "nav.matches") };
  if (!loaderData) return { meta: [title] };
  const origin = String(import.meta.env["VITE_API_BASE_URL"] ?? "").replace(/\/$/, "");
  const said = (property: string, content: string) => ({ property, content });
  return {
    meta: [
      title,
      said("og:type", "website"),
      said("og:site_name", "PrediGol"),
      said("og:locale", "es_CO"),
      said("og:url", `${origin}/matches/${params.fixtureId}`),
      said("og:title", loaderData.title),
      said("og:description", loaderData.description),
      said("og:image", `${origin}${loaderData.image}`),
      said("og:image:type", "image/png"),
      said("og:image:width", "1200"),
      said("og:image:height", "630"),
      said("og:image:alt", `${loaderData.title}. ${loaderData.description}`),
      { name: "twitter:card", content: "summary_large_image" },
    ],
  };
}
