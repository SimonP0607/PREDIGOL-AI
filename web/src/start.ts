import { createStart, createCsrfMiddleware, createMiddleware } from "@tanstack/react-start";

import { newNonce, pagePolicy } from "./lib/contentPolicy";
import { EARLY_SCRIPT } from "./lib/earlyScript";
import { renderErrorPage } from "./lib/error-page";
import { firstInHead } from "./lib/firstInHead";
import { localeFromAcceptLanguage } from "./lib/i18n/negotiate";

// Every page leaves with a number of its own for its scripts (SEG-022): the router reads it from here (src/router.tsx). Not in development,
// where Vite writes scripts of its own into the page.
const policyMiddleware = createMiddleware().server(async ({ next, request }) => {
  const scriptNonce = newNonce();
  const result = await next({ context: { scriptNonce } });
  const { headers } = result.response;
  const page = (headers.get("content-type") ?? "").includes("text/html");
  if (import.meta.env.PROD && page) headers.set("content-security-policy", pagePolicy(scriptNonce));
  // what the page shows is asked for before anything else in it (UX-609); the public page asks for nothing (UX-624)
  if (page && result.response.status === 200 && new URL(request.url).pathname !== "/")
    return { ...result, response: firstInHead(result.response, EARLY_SCRIPT, scriptNonce) };
  return result;
});

const errorMiddleware = createMiddleware().server(async ({ next, request }) => {
  try {
    return await next();
  } catch (error) {
    if (error != null && typeof error === "object" && "statusCode" in error) {
      throw error;
    }
    console.error(error);
    // In the reader's language (plan UX, A1, F08).
    const locale = localeFromAcceptLanguage(request.headers.get("accept-language"));
    return new Response(renderErrorPage(locale), {
      status: 500,
      headers: { "content-type": "text/html; charset=utf-8" },
    });
  }
});

// Start installs this automatically when src/start.ts is absent; defining the
// file opts out, so re-add it explicitly to keep server functions protected
// from cross-site requests.
const csrfMiddleware = createCsrfMiddleware({
  filter: (ctx) => ctx.handlerType === "serverFn",
});

export const startInstance = createStart(() => ({
  requestMiddleware: [policyMiddleware, errorMiddleware, csrfMiddleware],
}));
