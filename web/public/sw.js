/*
 * PrediGol service worker: makes the web app installable (PWA), shows a page of its own when there is no
 * connection, and keeps the app's own static files (scripts, styles, icons) in a cache.
 *
 * What it NEVER caches, by design:
 *   - the API (/api/*) and /health: odds, picks, scores and the account are always read live, and a cached
 *     answer could show yesterday's price as today's or one account's data to another;
 *   - pages (HTML): a navigation always goes to the network; only when the network fails is the offline page
 *     shown - never a stale copy of a page. While a deploy restarts the web, the page waits for it;
 *   - anything from another origin (team logos): the browser's own HTTP cache handles those.
 *
 * Updates are CONTROLLED: a new version of this file installs in the background and then WAITS. The page shows
 * "a new version is ready" and only when the reader accepts does it send SKIP_WAITING; the page reloads once the new
 * worker takes over. An open tab never has its scripts swapped under it in the middle of a match.
 *
 * Notices on the reader's devices (plan UX, B7; section 34): PrediGol's messenger sends each one encrypted for this
 * browser alone (backend fbi.messaging.push_jobs) - a title, a line, the page it opens, its tag and its category, under
 * 4 KB. Every push shows a notification (Safari withdraws the permission otherwise), the same tag replaces the older one
 * on the screen, and a tap opens its page of PrediGol - only PrediGol's: another site's address, a page written as
 * //host, or a message that cannot be read opens Inicio. The page opened carries ?notice=<category> so that the app
 * counts the opening (notification_opened) and then takes the mark away.
 *
 * Since UX-594 a match has one notice, that changes as the match does: the next one takes its place and sounds again, unless
 * it only adds who scored (`silent`). Its two buttons, where the browser draws them, open the match or ask the server for
 * silence, with the reader's own session; if that cannot be, the match opens, where the bell is. An installed app wears on
 * its icon how many notices are unread.
 *
 * Bump VERSION to retire every cache at the next visit (v3: the offline page clears the iPhone notch and its
 * retry button is 44 px tall - mobile UX audit, Oct 2026; v4: the notices of B7). UX-365 changed this file without
 * retiring them: what a reader already has keeps its use, and the install puts the offline page back.
 */
const VERSION = "predigol-v4";
const STATIC_CACHE = `${VERSION}-static`;
const OFFLINE_URL = "/offline.html";
const PRECACHE = [OFFLINE_URL, "/brand/predigol-mark-128.png", "/manifest.webmanifest"];
/** One whole version of the app (some 320 files) and part of the one before. */
const STATIC_LIMIT = 500;

/** What to do with a request: "bypass" (the browser, untouched), "navigate" (network, offline page on
 *  failure) or "static" (cache first, then network). */
function routeFor(url, request) {
  if (request.method !== "GET") return "bypass";
  if (url.origin !== self.location.origin) return "bypass";
  const path = url.pathname;
  if (
    path.startsWith("/api/") ||
    path === "/api" ||
    path === "/health" ||
    path.startsWith("/health/")
  ) {
    return "bypass";
  }
  if (path === "/sw.js") return "bypass";
  if (request.mode === "navigate") return "navigate";
  if (
    path.startsWith("/assets/") ||
    path.startsWith("/brand/") ||
    path === "/manifest.webmanifest" ||
    path === "/favicon.ico" ||
    path === "/apple-touch-icon.png" ||
    path === OFFLINE_URL
  ) {
    return "static";
  }
  return "bypass";
}

/**
 * What never leaves the cache to make room: the offline page and what goes with it - they were the first in, so they were
 * the first out, and a reader without a connection got the browser's error (UX-365) -, and what this visit is using.
 */
const kept = new Set(PRECACHE);

/** The oldest files leave, down to the limit. */
async function trim(cache) {
  const keys = await cache.keys();
  const spare = keys.filter((key) => !kept.has(new URL(key.url).pathname));
  for (const key of spare.slice(0, Math.max(0, keys.length - STATIC_LIMIT)))
    await cache.delete(key);
}

let room = null;

/** Keeps a copy of a file, and makes room once for all the files of a screen, not once for each. */
async function keep(cache, request, copy) {
  await cache.put(request, copy);
  room ??= new Promise((done) => setTimeout(done, 2000)).then(() => {
    room = null;
    return trim(cache);
  });
  await room;
}

/** The page never waits for the cache, nor fails with it: a file goes to the page as it arrives, and its copy is kept behind. */
async function cacheFirst(event) {
  const { request } = event;
  kept.add(new URL(request.url).pathname);
  const cache = await caches.open(STATIC_CACHE).catch(() => null);
  const hit = cache && (await cache.match(request).catch(() => undefined));
  if (hit) return hit;
  const response = await fetch(request);
  if (cache && response.ok && response.type === "basic")
    event.waitUntil(keep(cache, request, response.clone()).catch(() => undefined));
  return response;
}

/** What the door of the server answers while the web behind it changes version, some seconds in each deploy. The web itself never does. */
const RESTARTING = new Set([502, 503, 504]);
/** The pauses before asking again for a page, 20 s in all: it opens when the web is back, with no error on the way (UX-380). */
const PAUSES = [500, 1000, 1500, 2000, 3000, 4000, 4000, 4000];

/** A page from the network: the answer the browser asked for while this worker woke up, where it can (navigation preload). */
async function networkOrOffline(event) {
  try {
    let response = (await event.preloadResponse) || (await fetch(event.request));
    for (const pause of PAUSES) {
      if (!RESTARTING.has(response.status)) break;
      await new Promise((done) => setTimeout(done, pause));
      response = await fetch(event.request);
    }
    return response;
  } catch (error) {
    const offline = await caches.match(OFFLINE_URL);
    if (offline) return offline;
    throw error;
  }
}

self.addEventListener("install", (event) => {
  // from the server, not from the browser's own cache: the offline page of this version
  const fresh = PRECACHE.map(
    (path) => new Request(new URL(path, self.location.origin), { cache: "reload" }),
  );
  event.waitUntil(caches.open(STATIC_CACHE).then((cache) => cache.addAll(fresh)));
});

// The page asks for the switch when the reader accepts the update (src/lib/pwa.ts).
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys.filter((key) => !key.startsWith(`${VERSION}-`)).map((key) => caches.delete(key)),
        ),
      )
      // the page is asked for while the worker wakes up, not after it
      .then(() => self.registration?.navigationPreload?.enable().catch(() => undefined))
      .then(() => self.clients.claim()),
  );
});

const NOTICE_ICON = "/brand/icon-192.png";
const NOTICE_BADGE = "/brand/predigol-mark-64.png";
const HOME = "/home";

/** The page a notice opens: a path of PrediGol (never another site, not even //host), marked with its category. */
function pageOf(url, category) {
  let target = null;
  if (typeof url === "string" && /^\/(?![/\\])/.test(url)) {
    try {
      target = new URL(url, self.location.origin);
    } catch {
      target = null;
    }
  }
  if (!target || target.origin !== self.location.origin)
    target = new URL(HOME, self.location.origin);
  if (typeof category === "string" && /^[a-z_]{1,20}$/.test(category)) {
    target.searchParams.set("notice", category);
  }
  return `${target.pathname}${target.search}${target.hash}`;
}

/** What a push carries, read defensively: whatever arrives, the reader sees a notification of PrediGol. */
function noticeOf(data) {
  const notice = {
    title: "PrediGol",
    body: "",
    tag: "predigol",
    url: pageOf(HOME, null),
    silent: false,
    match: null,
    actions: [],
    unread: null,
  };
  if (!data || typeof data !== "object") return notice;
  if (typeof data.title === "string" && data.title.trim()) notice.title = data.title.slice(0, 120);
  if (typeof data.body === "string") notice.body = data.body.slice(0, 300);
  if (typeof data.tag === "string" && data.tag) notice.tag = data.tag.slice(0, 120);
  notice.url = pageOf(data.url, data.category);
  notice.silent = data.silent === true;
  if (Number.isSafeInteger(data.match) && data.match > 0) notice.match = data.match;
  if (Number.isSafeInteger(data.badge) && data.badge >= 0) notice.unread = data.badge;
  if (notice.match !== null && Array.isArray(data.actions)) {
    notice.actions = data.actions
      .filter(
        (a) => a && (a.action === "open" || a.action === "mute") && typeof a.title === "string",
      )
      .map(({ action, title }) => ({ action, title: title.slice(0, 40) }));
  }
  return notice;
}

/** Whether this browser puts a notice in the place of the one with its tag. Safari keeps every one: the one before is taken away first. */
function knowsTags() {
  return typeof Notification === "undefined" || "renotify" in Notification.prototype;
}

async function show(notice) {
  if (!knowsTags()) {
    const there = await self.registration.getNotifications().catch(() => []);
    for (const old of there) if (old.data?.tag === notice.tag) old.close();
  }
  await self.registration.showNotification(notice.title, {
    body: notice.body,
    tag: notice.tag,
    // the next goal of a match sounds as the first one did; who scored it, added to it, does not
    renotify: !notice.silent,
    silent: notice.silent,
    icon: NOTICE_ICON,
    badge: NOTICE_BADGE,
    actions: notice.actions,
    data: { url: notice.url, tag: notice.tag, match: notice.match },
  });
  if (notice.unread !== null)
    await self.navigator?.setAppBadge?.(notice.unread).catch(() => undefined);
}

self.addEventListener("push", (event) => {
  let data = null;
  try {
    data = event.data ? event.data.json() : null;
  } catch {
    data = null;
  }
  event.waitUntil(show(noticeOf(data)));
});

/** «Silenciar este partido»: nothing more of it. False when the server could not be told (no connection, the session over). */
async function mute(match) {
  try {
    const answer = await fetch(`/api/v1/me/match-alerts/${match}`, {
      method: "PUT",
      credentials: "same-origin",
      // as every write of the page (src/lib/api/v1/client.ts): without it the server answers 403
      headers: { "Content-Type": "application/json", "X-Requested-With": "predigol" },
      body: JSON.stringify({ minutes_before: null, goals: false, more: false, muted: true }),
    });
    return answer.ok;
  } catch {
    return false;
  }
}

/** A window of PrediGol already open goes to the page and comes to the front; otherwise a new one opens. */
async function openPage(url) {
  const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
  for (const client of windows) {
    if (new URL(client.url).origin !== self.location.origin) continue;
    if (typeof client.navigate === "function") {
      try {
        const moved = await client.navigate(url);
        if (moved) return moved.focus();
      } catch {
        // a window this worker does not control cannot be moved: a new one opens below
      }
    }
  }
  return self.clients.openWindow(url);
}

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const data = event.notification.data;
  const url = data && typeof data.url === "string" ? pageOf(data.url, null) : pageOf(HOME, null);
  if (event.action === "mute" && Number.isSafeInteger(data?.match)) {
    event.waitUntil(mute(data.match).then((done) => (done ? undefined : openPage(url))));
    return;
  }
  event.waitUntil(openPage(url));
});

self.addEventListener("fetch", (event) => {
  const route = routeFor(new URL(event.request.url), event.request);
  if (route === "navigate") event.respondWith(networkOrOffline(event));
  else if (route === "static") event.respondWith(cacheFirst(event));
});
