/**
 * What the server answers at «/» (UX-624): the public page, whole and on its own, to whoever has no account; to a reader, the way to Inicio.
 * No part of the product goes with it - no programs, no 60 KB of styles, no question to the API -, so it opens with what the first answer brings.
 * What the page that follows is made of comes later, while they read (program.js, UX-647).
 *
 * A reader is known by two signs. The session's cookie, when it comes: it does not when they arrive from another site, because it is
 * SameSite=strict. Then the browser's own mark («somebody has been signed in here», early.ts), which the page reads before anything else.
 * With `?ver` it is shown to anybody: it is how a reader, or the owner, comes to look at it.
 */
import plexSans from "@fontsource-variable/ibm-plex-sans/files/ibm-plex-sans-latin-wght-normal.woff2?url";
import archivo from "@fontsource-variable/archivo/files/archivo-latin-wght-normal.woff2?url";
import archivoWide from "@/assets/fonts/archivo-latin-wide-800.woff2?url";
import { hasSession, landingDocument, landingLocale } from "./document";
import program from "./program.js?raw";
import sheet from "./landing.css?inline";

/** The product's own faces, at the addresses the product asks for them: whoever goes on to sign in has them already. */
const FACES = [
  ["Archivo", "100 900", "100%", archivo],
  ["Archivo", "800", "118%", archivoWide],
  ["IBM Plex Sans", "100 700", "100%", plexSans],
] as const;
const faces = FACES.map(
  ([family, weight, stretch, url]) =>
    `@font-face{font-family:"${family}";font-style:normal;font-display:swap;font-weight:${weight};font-stretch:${stretch};src:url("${url}") format("woff2")}`,
).join("");

export function landingAnswer(request: Request, nonce: string): Response {
  const shown = new URL(request.url).searchParams.has("ver");
  if (!shown && hasSession(request.headers.get("cookie")))
    return new Response(null, { status: 307, headers: { location: "/home" } });
  const page = landingDocument(landingLocale(request), nonce, {
    sheet: faces + sheet,
    program,
    titles: archivoWide,
  });
  return new Response(page, {
    headers: {
      "content-type": "text/html; charset=utf-8",
      // it is another page for a reader, and in another language
      vary: "Cookie, Accept-Language",
      "cache-control": "private, no-cache",
    },
  });
}
