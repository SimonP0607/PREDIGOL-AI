/**
 * The public page as a document (UX-624): its head, what search engines and chats read of it, the page and its program. It says nothing of
 * where its style sheet, its program and its faces come from: the server gives them (answer.server.tsx), and a test, the files.
 */
import { renderToStaticMarkup } from "react-dom/server";
import { READER_KEY } from "@/lib/early";
import type { Locale } from "@/lib/i18n/catalogs";
import { LANG_KEY, localeFromAcceptLanguage } from "@/lib/i18n/negotiate";
import { LandingPage, PICTURES } from "./LandingPage";
import { WORDS } from "./words";

const SITE = "https://predigolai.com";

/** What travels inside the page. */
export interface Parts {
  /** The style sheet, with the faces first. */
  sheet: string;
  program: string;
  /** The face of the titles, asked for before the page is read. */
  titles: string;
}

/**
 * Before the page is drawn, and only with what this browser keeps: a reader who came from another site goes on to Inicio. For the rest, the
 * language they touch here («EN», `?lang=`) is the one the registration speaks next, and the one they chose there is this page's (UX-638).
 */
const BEFORE =
  `try{var s=localStorage,q=location.search,v=/[?&]ver\\b/.test(q),a=/[?&]lang=(es|en)\\b/.exec(q),k=${JSON.stringify(LANG_KEY)},l=s.getItem(k);` +
  `if(s.getItem(${JSON.stringify(READER_KEY)})&&!v)location.replace("/home");` +
  `else if(a)s.setItem(k,a[1]);` +
  `else if((l==="es"||l==="en")&&l!==document.documentElement.lang)location.replace("/?lang="+l+(v?"&ver":""))}catch(e){}`;

/** The language asked for in the address, else the browser's. */
export function landingLocale(request: Request): Locale {
  const asked = new URL(request.url).searchParams.get("lang");
  if (asked === "es" || asked === "en") return asked;
  return localeFromAcceptLanguage(request.headers.get("accept-language"));
}

/** The session's cookie, whatever its prefix (`__Host-` in production): only whether it is there, never what it says. */
export function hasSession(cookie: string | null): boolean {
  return /(?:^|;\s*)(?:__Host-|__Secure-)?predigol[\w-]*=/.test(cookie ?? "");
}

export function landingDocument(locale: Locale, nonce: string, parts: Parts): string {
  const w = WORDS[locale];
  const here = locale === "es" ? `${SITE}/` : `${SITE}/?lang=en`;
  const page = renderToStaticMarkup(
    <html lang={locale}>
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <script nonce={nonce} dangerouslySetInnerHTML={{ __html: BEFORE }} />
        <title>{w.meta.title}</title>
        <meta name="description" content={w.meta.description} />
        {/* the only page search engines may keep (the owner, 31-Dec-2026; crawlPolicy.test.ts) */}
        <meta name="robots" content="index, follow" />
        <link rel="canonical" href={here} />
        <link rel="alternate" hrefLang="es" href={`${SITE}/`} />
        <link rel="alternate" hrefLang="en" href={`${SITE}/?lang=en`} />
        <link rel="alternate" hrefLang="x-default" href={`${SITE}/`} />
        <meta name="theme-color" content="#060b09" />
        <meta property="og:type" content="website" />
        <meta property="og:site_name" content="PrediGol" />
        <meta property="og:title" content={w.meta.title} />
        <meta property="og:description" content={w.meta.description} />
        <meta property="og:url" content={here} />
        <meta property="og:locale" content={locale === "es" ? "es_CO" : "en"} />
        <meta property="og:image" content={`${SITE}${PICTURES}/compartir.jpg`} />
        <meta property="og:image:width" content="1200" />
        <meta property="og:image:height" content="630" />
        <meta property="og:image:alt" content={w.meta.image} />
        <meta name="twitter:card" content="summary_large_image" />
        <link rel="icon" href="/favicon.ico" sizes="any" />
        <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
        <link
          rel="preload"
          as="font"
          type="font/woff2"
          href={parts.titles}
          crossOrigin="anonymous"
        />
        <style dangerouslySetInnerHTML={{ __html: parts.sheet }} />
      </head>
      <body>
        <LandingPage locale={locale} />
        <script nonce={nonce} dangerouslySetInnerHTML={{ __html: parts.program }} />
      </body>
    </html>,
  );
  return `<!DOCTYPE html>${page}`;
}
