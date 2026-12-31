/**
 * The script that asks for the first answers of a page while the app is on its way (UX-609; why, in early.ts). Only the web server reads this
 * file: it writes the script first of all in the head (src/start.ts, firstInHead.ts), and the browser never downloads the list.
 */
import { READER_KEY } from "./early";

/** The first answers of each page, by its address: what it asks for before it can draw anything, whatever its tab. */
const DAY = "/matches?kickoff_after={from}&kickoff_before={to}&order=asc&limit=200&offset=0";
export const FIRST_ASKED: ReadonlyArray<readonly [RegExp, readonly string[]]> = [
  [/^\/home\/?$/, ["/home", "/today", "/today/news", "/me/today", "/daily"]],
  [/^\/matches\/?$/, [DAY, "/me/favorites"]],
  [
    /^\/matches\/(\d+)\/?(?:\?|$)/,
    [
      "/matches/$1",
      "/matches/$1/center",
      "/matches/$1/availability",
      "/matches/$1/news",
      "/matches/$1/forecast",
      "/matches/$1/reading",
    ],
  ],
  [/^\/live\/?$/, ["/live", "/picks/started"]],
  [
    /^\/picks\/?$/,
    ["/picks?hours=24", "/daily", "/today/no-pick", "/picks/started", "/me/favorites"],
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
    ],
  ],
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
  [/^\/streaks\/?$/, ["/streaks?window=today", "/me/favorites"]],
  [/^\/transparency\/?$/, ["/transparency"]],
  [/^\/polla\/?$/, ["/pools"]],
];
/** And what the frame of every page asks for: the bell and the notices of the team. */
export const FRAME_ASKED: readonly string[] = ["/me/inbox/unread", "/announcements/active"];

/**
 * It runs in the document's head, before the style sheet and before the app: plain script, no dependency. The owner's evaluation view asks for
 * other addresses, so nothing of the page is asked for ahead there. A day is the browser's: a reader who chose another time zone asks again.
 */
export const EARLY_SCRIPT = `(function () {
  var pages = ${JSON.stringify(FIRST_ASKED.map(([address, asked]) => [address.source, asked]))}, frame = ${JSON.stringify(FRAME_ASKED)};
  var asked = {}, api = location.origin + "/api/v1", reader = false;
  try { reader = localStorage.getItem("${READER_KEY}") === "1" && sessionStorage.getItem("predigol.shadowPreview") !== "1"; } catch (e) {}
  function ask(path) {
    asked[api + path] = fetch(api + path, { headers: { accept: "application/json", "x-requested-with": "predigol" }, credentials: "same-origin" }).then(whole).catch(function () { return null; });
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
  ask("/auth/me");
  for (var i = 0; reader && i < pages.length; i++) {
    var found = new RegExp(pages[i][0]).exec(location.pathname + location.search);
    if (!found) continue;
    pages[i][1].forEach(function (path) {
      ask(path.replace("$1", found[1]).replace("{from}", midnight(0)).replace("{to}", midnight(1)));
    });
    frame.forEach(ask);
    break;
  }
  window.__early = { at: Date.now(), asked: asked };
})()`;
