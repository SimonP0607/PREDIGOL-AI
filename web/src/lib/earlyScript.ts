/**
 * The script that asks for the first answers of a page while the app is on its way (UX-609; why, in early.ts). Only the web server reads this
 * file: it writes the script first of all in the head (src/start.ts, firstInHead.ts), and the browser never downloads the list.
 */
import { ACCOUNT_PATHS } from "@/product/auth/accountPaths";
import { READER_KEY } from "./early";

/** The first answers of each page, by its address: what it asks for before it can draw anything, whatever its tab. What it draws first, first: on a slow network only those are asked for ahead. */
const DAY = "/matches?kickoff_after={from}&kickoff_before={to}&order=asc&limit=200&offset=0";
const ODDS = "/odds/board?day=today&market={market}&sort=competition&limit=200";
/** The national sides «Equipos» opens with (`NATION_SHORTCUTS`). */
const NATIONS =
  "/teams/nations?name=Colombia&name=Brazil&name=Spain&name=Germany&name=Netherlands&name=South%20Africa&name=Argentina&name=England";
export const FIRST_ASKED: ReadonlyArray<readonly [RegExp, readonly string[]]> = [
  [/^\/home\/?$/, ["/today", "/home", "/daily", "/today/news", "/me/today"]],
  [/^\/matches\/?$/, [DAY, "/me/favorites"]],
  [
    /^\/matches\/(\d+)\/?(?:\?|$)/,
    [
      "/matches/$1",
      "/matches/$1/center",
      "/matches/$1/forecast",
      "/matches/$1/availability",
      "/matches/$1/news",
      "/matches/$1/reading",
    ],
  ],
  [/^\/live\/?$/, ["/live", "/picks/started"]],
  [
    /^\/picks\/?$/,
    [
      DAY,
      "/daily",
      "/transparency",
      "/today/no-pick",
      "/picks?hours=24",
      "/picks/started",
      "/me/favorites",
    ],
  ],
  [/^\/news\/?$/, ["/news/v2", "/news?by=match&limit=10"]],
  [/^\/competitions\/?$/, ["/competitions?limit=200", "/me/favorites"]],
  [
    /^\/competitions\/(\d+)\/?(?:\?|$)/,
    [
      "/competitions/$1",
      "/competitions/$1/standings",
      "/competitions/$1/reference",
      "/competitions/$1/format",
      "/competitions/$1/round-recap",
      "/competitions/$1/champion",
    ],
  ],
  [/^\/teams\/?$/, ["/competitions?limit=200", "/me/favorites", NATIONS, "/today"]],
  [/^\/(?:teams|nations)\/(\d+)\/?(?:\?|$)/, ["/teams/$1", "/teams/$1/profile"]],
  [
    /^\/players\/(\d+)\/?$/,
    [
      "/players/$1",
      "/players/$1/matches",
      "/players/$1/matches?scope=all&limit=20",
      "/players/$1/profile",
    ],
  ],
  // on another tab, only who he is: each asks for its own
  [/^\/players\/(\d+)\/?\?.*$/, ["/players/$1"]],
  [
    /^\/my-picks\/?$/,
    [
      "/me/picks?status=open&limit=200",
      "/me/parlays?status=open&limit=100",
      "/me/picks?status=settled&limit=25",
      "/me/parlays?status=settled&limit=20",
      "/me/history?period=30d",
    ],
  ],
  [
    /^\/odds\/?$/,
    [
      "/odds/families?day=today",
      ODDS.replace("{market}", "result.1x2&period=FT&line=main"),
      ODDS.replace("{market}", "goals.total&period=FT&line=2.5"),
      ODDS.replace("{market}", "goals.btts&period=FT&line=main"),
      "/me/favorites",
    ],
  ],
  [/^\/streaks\/?$/, ["/streaks?window=today", "/me/favorites"]],
  [/^\/transparency\/?$/, ["/transparency"]],
  [/^\/polla\/?$/, ["/pools"]],
];
/** And what the frame of every page asks for: the bell and the notices of the team. */
export const FRAME_ASKED: readonly string[] = ["/me/inbox/unread", "/announcements/active"];
/** The addresses drawn without the product's bars whoever reads them: signing in, the pages of an account, the welcome and the console, which has its own. */
export const NOT_FRAMED: readonly string[] = ["/login", "/welcome", "/admin", ...ACCOUNT_PATHS];
/** The addresses anyone opens, with an account or without one (gate.ts): the sign-in, an account's pages, the legal texts and the link of a «polla». */
export const OPEN_TO_ALL = new RegExp(
  `^(?:${["/login", ...ACCOUNT_PATHS].join("|")})/?$|^/legal/|^/polla/i/[^/]+/?$`,
);
/** What the sign-in asks for: whether an account can be opened and a password recovered. */
export const SIGN_IN_ASKED = "/auth/options";
/** What opening an account asks for before it can draw its form, or say that none can be opened: the sentences to accept and the free days (UX-648). */
export const SIGN_UP_ASKED = "/auth/signup/consents?lang={lang}";
/** What the app has from the page before, whichever it was. */
const KNOWN_INSIDE = "/me/favorites";
/** Of a page's answers, those asked for ahead on a network that Chrome takes for slow, besides who is reading. */
export const FEW = 3;

/**
 * It runs in the document's head, before the style sheet and before the app: plain script, no dependency. The owner's evaluation view asks for
 * other addresses, so nothing of the page is asked for ahead there. A day is the browser's: a reader who chose another time zone asks again.
 *
 * On a network it takes for slow - 300 ms there and back are enough: a phone far from the server -, Chrome has eight things on their way at
 * most, and the app is eighty: an API that takes its time, asked for eight answers, held the whole of it back. There the script asks for the
 * first of them only (`FEW`), and as something that can wait (`low`, as the framework marks the app's files), which counts for one and not
 * for three (UX-621).
 *
 * What it leaves in the page (`__early`) can ask for another page too (`open`): the app does, when the reader goes to one whose code has not
 * come yet (UX-614, nextPages.ts). The bell and the teams they follow are already known by then.
 *
 * And before anything is painted it says on `<html>` whether the page is one of the product's for somebody who has been in (`data-frame`): they
 * see its bars while the app comes, and not the crest alone (UX-616, Splash.tsx). On the sign-in, for whoever has not been in.
 *
 * Where nobody has signed in, a page of the product is a longer way to the sign-in: its code came whole, only to be left. On an ordinary phone
 * who opened predigolai.com for the first time waited five seconds for the form, twice what the form itself takes. They go there at once, and
 * come back after it to what they opened (UX-619). A browser that does not say goes the way of always: the gate sends them.
 */
export const EARLY_SCRIPT = `(function () {
  var pages = ${JSON.stringify(FIRST_ASKED.map(([address, asked]) => [address.source, asked]))}, frame = ${JSON.stringify(FRAME_ASKED)};
  var api = location.origin + "/api/v1", early = { at: Date.now(), asked: {}, open: open }, few = /2g|3g/.test((navigator.connection || {}).effectiveType);
  function reader() {
    try { return localStorage.getItem("${READER_KEY}") === "1" && sessionStorage.getItem("predigol.shadowPreview") !== "1"; } catch (e) { return false; }
  }
  function nobody() {
    try { return localStorage.getItem("${READER_KEY}") === null; } catch (e) { return false; }
  }
  function ask(path) {
    early.asked[api + path] = fetch(api + path, { headers: { accept: "application/json", "x-requested-with": "predigol" }, credentials: "same-origin", priority: "low" }).then(whole).catch(function () { return null; });
  }
  // read to the end at once: one that nobody takes does not stay half way
  function whole(answer) {
    return answer.arrayBuffer().then(function (body) { return new Response(body, { status: answer.status, headers: answer.headers }); });
  }
  function midnight(days) {
    var at = new Date();
    at.setHours(0, 0, 0, 0);
    at.setDate(at.getDate() + days);
    return encodeURIComponent(at.toISOString());
  }
  // the language the page will speak: the one chosen in this browser, else the one the server wrote on it
  function language() {
    var kept = null;
    try { kept = localStorage.getItem("predigol.lang"); } catch (e) {}
    return kept === "es" || kept === "en" ? kept : document.documentElement.lang === "en" ? "en" : "es";
  }
  function open(address, inside) {
    if (inside) { early.at = Date.now(); early.asked = {}; }
    for (var i = 0; reader() && i < pages.length; i++) {
      var found = new RegExp(pages[i][0]).exec(address);
      if (!found) continue;
      pages[i][1].slice(0, few ? ${FEW} : 9).forEach(function (path) {
        if (!inside || path !== "${KNOWN_INSIDE}") ask(path.replace("$1", found[1]).replace("{from}", midnight(0)).replace("{to}", midnight(1)));
      });
      if (!inside && !few) frame.forEach(ask);
      return;
    }
  }
  var path = location.pathname, asked = path + location.search + location.hash, framed = reader(), signIn = /^\\/login\\/?$/.test(path);
  if (nobody() && !new RegExp(${JSON.stringify(OPEN_TO_ALL.source)}).test(path)) {
    location.replace("/login?next=" + encodeURIComponent(asked));
    return;
  }
  window.__early = early;
  ${JSON.stringify(NOT_FRAMED)}.forEach(function (other) { if (path === other || path.indexOf(other + "/") === 0) framed = false; });
  if (framed || (signIn && nobody())) document.documentElement.setAttribute("data-frame", "");
  ask("/auth/me");
  if (signIn) ask("${SIGN_IN_ASKED}");
  if (/^\\/register\\/?$/.test(path)) ask("${SIGN_UP_ASKED}".replace("{lang}", language()));
  open(location.pathname + location.search);
})()`;
