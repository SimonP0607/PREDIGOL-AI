/// <reference types="bun" />
/**
 * The installable app: the service worker is registered in production only, and what it caches is decided by
 * routeFor() in public/sw.js - never the API, never a page, never another origin.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import {
  installOrder,
  installPlatform,
  isStandalone,
  markInstalledOnce,
  registerServiceWorker,
  reloadOnStaleChunks,
  SERVICE_WORKER_URL,
  watchForUpdates,
} from "@/lib/pwa";

const ORIGIN = "https://predigol.example";
type Route = "bypass" | "navigate" | "static";
type RouteFor = (url: URL, request: { method: string; mode: string }) => Route;

/** routeFor() out of the real public/sw.js, evaluated against a stand-in for the worker's global scope. */
function loadRouteFor(): RouteFor {
  const source = readFileSync(join(import.meta.dir, "..", "..", "public", "sw.js"), "utf8");
  const self = { location: new URL(ORIGIN), addEventListener: () => undefined };
  const factory = new Function("self", "caches", "fetch", `${source}\nreturn routeFor;`) as (
    self: unknown,
    caches: unknown,
    fetch: unknown,
  ) => RouteFor;
  return factory(self, {}, () => undefined);
}

const routeFor = loadRouteFor();
const at = (path: string, mode = "cors", method = "GET", origin = ORIGIN): Route =>
  routeFor(new URL(path, origin), { method, mode });

describe("what the service worker caches", () => {
  test("the API and health are never intercepted, whatever the request", () => {
    expect(at("/api/v1/home")).toBe("bypass");
    expect(at("/api/v1/matches/12/center")).toBe("bypass");
    expect(at("/api/v1/auth/login", "cors", "POST")).toBe("bypass");
    expect(at("/api/v1/live", "navigate")).toBe("bypass");
    expect(at("/health")).toBe("bypass");
  });

  test("a page goes to the network, with the offline page only when the network fails", () => {
    expect(at("/home", "navigate")).toBe("navigate");
    expect(at("/matches/123", "navigate")).toBe("navigate");
    expect(at("/admin/system", "navigate")).toBe("navigate");
  });

  test("the app's own static files are cached; its own worker script is not", () => {
    expect(at("/assets/index-jUWoWssh.js")).toBe("static");
    expect(at("/assets/styles-DNqR4TiC.css")).toBe("static");
    expect(at("/brand/icon-512.png")).toBe("static");
    expect(at("/manifest.webmanifest")).toBe("static");
    expect(at("/offline.html")).toBe("static");
    expect(at("/sw.js")).toBe("bypass");
  });

  test("another origin, the pictures of teams and players and anything that is not a GET are left to the browser", () => {
    // The fonts are ours since plan UX, A4 (/assets/*.woff2, cached like any static file); another origin stays
    // the browser's.
    expect(at("/assets/ibm-plex-sans-latin-400-normal.woff2")).toBe("static");
    expect(at("/widget.css", "cors", "GET", "https://cdn.example.org")).toBe("bypass");
    // ours since UX-429, but some 250,000: the browser's own cache keeps the ones it sees
    expect(at("/media/football/teams/33.png", "no-cors")).toBe("bypass");
    expect(at("/media/flags/es.svg", "no-cors")).toBe("bypass");
    expect(at("/assets/index.js", "cors", "POST")).toBe("bypass");
  });

  test("anything else of ours is left to the network", () => {
    expect(at("/robots.txt")).toBe("bypass");
    expect(at("/unknown/thing.json")).toBe("bypass");
  });
});

describe("registration", () => {
  test("production registers the worker for the whole site", async () => {
    const calls: Array<[string, unknown]> = [];
    const host = {
      serviceWorker: {
        register: (url: string, options?: unknown) => {
          calls.push([url, options]);
          return Promise.resolve({});
        },
      },
    };
    expect(await registerServiceWorker(host, true)).toBe(true);
    expect(calls).toEqual([[SERVICE_WORKER_URL, { scope: "/" }]]);
  });

  test("development never registers it, and a browser without service workers is fine", async () => {
    let called = false;
    const host = {
      serviceWorker: {
        register: () => {
          called = true;
          return Promise.resolve({});
        },
      },
    };
    expect(await registerServiceWorker(host, false)).toBe(false);
    expect(called).toBe(false);
    expect(await registerServiceWorker({}, true)).toBe(false);
  });

  test("with a service worker or without one, the page mends itself after a deploy (UX-386)", async () => {
    const scope = globalThis as { window?: unknown };
    const before = scope.window;
    const warn = console.warn;
    console.warn = () => undefined;
    try {
      for (const host of [
        { serviceWorker: { register: () => Promise.resolve({}) } },
        { serviceWorker: { register: () => Promise.reject(new Error("blocked")) } },
        {}, // the browser inside another app
      ]) {
        const heard: string[] = [];
        scope.window = { addEventListener: (type: string) => void heard.push(type) };
        await registerServiceWorker(host, true);
        expect(heard).toContain("vite:preloadError");
      }
    } finally {
      scope.window = before;
      console.warn = warn;
    }
  });

  test("a failed registration is reported and nothing else changes", async () => {
    const host = { serviceWorker: { register: () => Promise.reject(new Error("blocked")) } };
    const warn = console.warn;
    console.warn = () => undefined;
    try {
      expect(await registerServiceWorker(host, true)).toBe(false);
    } finally {
      console.warn = warn;
    }
  });
});

describe("controlled updates", () => {
  type Listener = (event?: unknown) => void;
  function loadWorker() {
    const listeners: Record<string, Listener> = {};
    let skipped = 0;
    const self = {
      location: new URL(ORIGIN),
      addEventListener: (type: string, fn: Listener) => {
        listeners[type] = fn;
      },
      skipWaiting: () => {
        skipped += 1;
      },
      clients: { claim: () => Promise.resolve() },
    };
    const source = readFileSync(join(import.meta.dir, "..", "..", "public", "sw.js"), "utf8");
    const caches = { open: () => Promise.resolve({ addAll: () => Promise.resolve() }) };
    new Function("self", "caches", "fetch", source)(self, caches, () => undefined);
    return { listeners, skipped: () => skipped };
  }

  test("a new worker installs and WAITS; it takes over only when the page asks", async () => {
    const w = loadWorker();
    let pending: Promise<unknown> = Promise.resolve();
    w.listeners["install"]?.({ waitUntil: (p: Promise<unknown>) => (pending = p) });
    await pending;
    expect(w.skipped()).toBe(0);
    w.listeners["message"]?.({ data: { type: "something-else" } });
    expect(w.skipped()).toBe(0);
    w.listeners["message"]?.({ data: { type: "SKIP_WAITING" } });
    expect(w.skipped()).toBe(1);
  });

  test("the page is told about a waiting version only when an older one controls it", () => {
    const ready: unknown[] = [];
    const waiting = { postMessage: () => undefined };
    watchForUpdates(
      { waiting },
      { serviceWorker: { register: () => Promise.resolve(), controller: {} } },
      (w) => ready.push(w),
    );
    expect(ready).toEqual([waiting]);
    watchForUpdates({ waiting }, { serviceWorker: { register: () => Promise.resolve() } }, (w) =>
      ready.push(w),
    );
    expect(ready).toHaveLength(1);
    // found later: announced when the new worker reaches "installed"
    let found: (() => void) | undefined;
    let changed: (() => void) | undefined;
    const installing = {
      state: "installing",
      postMessage: () => undefined,
      addEventListener: (_: "statechange", fn: () => void) => {
        changed = fn;
      },
    };
    watchForUpdates(
      {
        installing,
        addEventListener: (_: "updatefound", fn: () => void) => {
          found = fn;
        },
      },
      { serviceWorker: { register: () => Promise.resolve(), controller: {} } },
      (w) => ready.push(w),
    );
    found?.();
    changed?.();
    expect(ready).toHaveLength(1);
    installing.state = "installed";
    changed?.();
    expect(ready).toEqual([waiting, installing]);
  });
});

describe("the manifest", () => {
  const manifest = JSON.parse(
    readFileSync(join(import.meta.dir, "..", "..", "public", "manifest.webmanifest"), "utf8"),
  ) as {
    name: string;
    start_url: string;
    scope: string;
    display: string;
    icons: Array<{ src: string; sizes: string; purpose: string }>;
  };

  test("installable: name, start, scope, standalone, and 192/512 icons of both purposes", () => {
    expect(manifest.name).toBe("PrediGol");
    expect(manifest.start_url).toBe("/home");
    expect(manifest.scope).toBe("/");
    expect(manifest.display).toBe("standalone");
    for (const purpose of ["any", "maskable"]) {
      const sizes = manifest.icons.filter((i) => i.purpose === purpose).map((i) => i.sizes);
      expect(sizes).toEqual(["192x192", "512x512"]);
    }
  });

  test("every icon it names is in public/", () => {
    for (const icon of manifest.icons) {
      expect(() =>
        readFileSync(join(import.meta.dir, "..", "..", "public", icon.src)),
      ).not.toThrow();
    }
  });
});

describe("a new version never leaves anyone on a broken one (plan UX, A15)", () => {
  type Listener = (event?: unknown) => void;
  /** public/sw.js with a cache store that remembers what was deleted. */
  function loadWorker(keys: string[]) {
    const listeners: Record<string, Listener> = {};
    const deleted: string[] = [];
    let claimed = 0;
    const self = {
      location: new URL(ORIGIN),
      addEventListener: (type: string, fn: Listener) => {
        listeners[type] = fn;
      },
      skipWaiting: () => undefined,
      clients: {
        claim: () => {
          claimed += 1;
          return Promise.resolve();
        },
      },
    };
    const caches = {
      keys: () => Promise.resolve([...keys]),
      delete: (key: string) => {
        deleted.push(key);
        return Promise.resolve(true);
      },
      open: () => Promise.resolve({ addAll: () => Promise.resolve() }),
    };
    const source = readFileSync(join(import.meta.dir, "..", "..", "public", "sw.js"), "utf8");
    const version = /const VERSION = "([^"]+)"/.exec(source)?.[1] ?? "";
    new Function("self", "caches", "fetch", source)(self, caches, () => undefined);
    return { listeners, deleted, claimed: () => claimed, version };
  }

  test("taking over, it retires every cache of an older version (and anything not its own) and claims the tabs", async () => {
    const w = loadWorker(["predigol-v1-static", "predigol-v2-static", "something-else"]);
    const current = `${w.version}-static`;
    const all = loadWorker(["predigol-v1-static", current, "predigol-v2-static", "something-else"]);
    let pending: Promise<unknown> = Promise.resolve();
    all.listeners["activate"]?.({ waitUntil: (p: Promise<unknown>) => (pending = p) });
    await pending;
    expect(all.deleted.sort()).toEqual([
      "predigol-v1-static",
      "predigol-v2-static",
      "something-else",
    ]);
    expect(all.deleted).not.toContain(current);
    expect(all.claimed()).toBe(1);
    expect(w.version).toMatch(/^predigol-v\d+$/);
  });

  test("the offline page is cached at install, so a new version can show it without the network", () => {
    const source = readFileSync(join(import.meta.dir, "..", "..", "public", "sw.js"), "utf8");
    expect(source).toMatch(/const PRECACHE = \[OFFLINE_URL/);
  });
});

describe("the worker's cache never gets in the reader's way (UX-365)", () => {
  type Handler = (event: unknown) => void;
  interface Options {
    broken?: boolean;
    offline?: boolean;
    /** What the network answers, one status after another, the last one for good; -1 is no answer. 200 when not given. */
    statuses?: number[];
    put?: () => Promise<void>;
  }
  /** public/sw.js over a cache that keeps its files in the order they came, as the browser's does. */
  function worker(options: Options = {}) {
    const files = new Map<string, Response>();
    const listeners: Record<string, Handler> = {};
    const asked: string[] = [];
    const waited: number[] = [];
    let rounds = 0;
    let preload = 0;
    const path = (key: Request | URL | string) =>
      new URL(typeof key === "string" ? key : "url" in key ? key.url : key.href, ORIGIN).pathname;
    const cache = {
      addAll: (all: Array<Request | string>) => {
        for (const one of all) files.set(path(one), new Response(`install ${path(one)}`));
        return Promise.resolve();
      },
      match: (request: Request) => Promise.resolve(files.get(path(request))?.clone()),
      put: async (request: Request, response: Response) => {
        await options.put?.();
        files.set(path(request), response);
      },
      keys: () => {
        rounds += 1;
        return Promise.resolve([...files.keys()].map((key) => ({ url: `${ORIGIN}${key}` })));
      },
      delete: (key: Request) => Promise.resolve(files.delete(path(key))),
    };
    const caches = {
      open: () =>
        options.broken ? Promise.reject(new Error("no storage")) : Promise.resolve(cache),
      keys: () => Promise.resolve([]),
      match: (key: string) => Promise.resolve(files.get(path(key))?.clone()),
    };
    const self = {
      location: new URL(ORIGIN),
      addEventListener: (type: string, fn: Handler) => (listeners[type] = fn),
      clients: { claim: () => Promise.resolve() },
      registration: {
        navigationPreload: {
          enable: () => {
            preload += 1;
            return Promise.resolve();
          },
        },
      },
    };
    const network = (request: Request) => {
      asked.push(path(request));
      const all = options.statuses ?? [200];
      const status = all[Math.min(asked.length, all.length) - 1] ?? 200;
      if (options.offline || status < 0) return Promise.reject(new TypeError("Failed to fetch"));
      const response = new Response(`network ${path(request)}`, { status });
      Object.defineProperty(response, "type", { value: "basic" });
      return Promise.resolve(response);
    };
    // the round of making room does not wait two seconds here
    const soon = (fn: () => void, ms: number) => {
      waited.push(ms);
      return setTimeout(fn, 0);
    };
    const source = readFileSync(join(import.meta.dir, "..", "..", "public", "sw.js"), "utf8");
    new Function("self", "caches", "fetch", "setTimeout", source)(self, caches, network, soon);
    const run = async (type: string, more: Record<string, unknown> = {}) => {
      const behind: Array<Promise<unknown>> = [];
      let answer: Promise<Response> | undefined;
      listeners[type]?.({
        ...more,
        waitUntil: (p: Promise<unknown>) => void behind.push(p),
        respondWith: (p: Promise<Response>) => (answer = p),
      });
      return { answer: await answer, behind: () => Promise.all(behind) };
    };
    const get = (url: string, mode = "cors", more: Record<string, unknown> = {}) =>
      run("fetch", { request: { url: `${ORIGIN}${url}`, method: "GET", mode }, ...more });
    return { files, asked, waited, rounds: () => rounds, preload: () => preload, run, get };
  }

  test("the offline page stays however many files go through the cache", async () => {
    const w = worker();
    await (await w.run("install")).behind();
    for (let i = 0; i < 1200; i++) await (await w.get(`/assets/old-${i}.js`)).behind();
    expect([...w.files.keys()].slice(0, 3)).toEqual([
      "/offline.html",
      "/brand/predigol-mark-128.png",
      "/manifest.webmanifest",
    ]);
  });

  test("the oldest files leave first, and never one this visit is using", async () => {
    const w = worker();
    await (await w.run("install")).behind();
    for (let i = 0; i < 700; i++) w.files.set(`/assets/before-${i}.js`, new Response("before"));
    expect(await (await w.get("/assets/before-0.js")).answer?.text()).toBe("before");
    await (await w.get("/assets/new.js")).behind();
    expect(w.files.size).toBe(500);
    expect(w.files.has("/assets/before-0.js")).toBe(true);
    expect(w.files.has("/assets/before-1.js")).toBe(false);
    expect(w.files.has("/assets/before-699.js")).toBe(true);
    expect(w.files.has("/assets/new.js")).toBe(true);
  });

  test("the files of a screen make room once, not once each", async () => {
    const w = worker();
    const all = await Promise.all([1, 2, 3, 4, 5].map((i) => w.get(`/assets/screen-${i}.js`)));
    await Promise.all(all.map((one) => one.behind()));
    expect(w.rounds()).toBe(1);
    await (await w.get("/assets/later.js")).behind();
    expect(w.rounds()).toBe(2);
  });

  test("a file goes to the page before its copy is kept, and with a cache that is full or refused", async () => {
    let keep: () => void = () => undefined;
    const slow = worker({ put: () => new Promise<void>((done) => (keep = done)) });
    const { answer, behind } = await slow.get("/assets/slow.js");
    expect(await answer?.text()).toBe("network /assets/slow.js");
    expect(slow.files.size).toBe(0);
    keep();
    await behind();
    expect(slow.files.has("/assets/slow.js")).toBe(true);
    const full = worker({ put: () => Promise.reject(new Error("QuotaExceededError")) });
    const one = await full.get("/assets/full.js");
    expect(await one.answer?.text()).toBe("network /assets/full.js");
    await one.behind();
    const refused = await worker({ broken: true }).get("/assets/refused.js");
    expect(await refused.answer?.text()).toBe("network /assets/refused.js");
  });

  test("a page is asked for while the worker wakes up, once; without a connection, the offline page", async () => {
    const w = worker();
    await (await w.run("activate")).behind();
    expect(w.preload()).toBe(1);
    const early = await w.get("/home", "navigate", {
      preloadResponse: Promise.resolve(new Response("early")),
    });
    expect(await early.answer?.text()).toBe("early");
    expect(w.asked).toEqual([]);
    // a browser without it: the worker asks
    expect(await (await w.get("/picks", "navigate")).answer?.text()).toBe("network /picks");
    expect(w.asked).toEqual(["/picks"]);
    const cut = worker({ offline: true });
    await (await cut.run("install")).behind();
    const gone = Promise.reject(new TypeError("Failed to fetch"));
    const offline = await cut.get("/home", "navigate", { preloadResponse: gone });
    expect(await offline.answer?.text()).toBe("install /offline.html");
    expect(await (await cut.get("/home", "navigate")).answer?.text()).toBe("install /offline.html");
  });

  test("a page waits for a server that is changing version, and opens when it is back (UX-380)", async () => {
    const back = worker({ statuses: [502, 502, 504, 200] });
    const opened = await (await back.get("/matches/12", "navigate")).answer;
    expect([opened?.status, await opened?.text()]).toEqual([200, "network /matches/12"]);
    expect(back.waited).toEqual([500, 1000, 1500]);
    const early = worker();
    const preloadResponse = Promise.resolve(new Response("door", { status: 502 }));
    const after = await (await early.get("/home", "navigate", { preloadResponse })).answer;
    expect([after?.status, early.asked.length]).toEqual([200, 1]);
    const down = worker({ statuses: [502] });
    expect((await (await down.get("/home", "navigate")).answer)?.status).toBe(502);
    expect(down.waited.reduce((a, b) => a + b, 0)).toBe(20_000);
    const cut = worker({ statuses: [502, -1] });
    await (await cut.run("install")).behind();
    expect(await (await cut.get("/home", "navigate")).answer?.text()).toBe("install /offline.html");
  });

  test("an answer of the web itself, a page that is not there or an error, is given at once", async () => {
    for (const status of [200, 404, 500]) {
      const w = worker({ statuses: [status, 200] });
      expect((await (await w.get("/home", "navigate")).answer)?.status).toBe(status);
      expect([w.asked.length, w.waited.length]).toEqual([1, 0]);
    }
  });
});

describe("installing PrediGol (plan UX, A15)", () => {
  test("the installed app is told apart from a browser tab - Safari's own flag or the display mode", () => {
    expect(isStandalone({ navigator: { standalone: true } })).toBe(true);
    expect(
      isStandalone({
        matchMedia: (q: string) => ({ matches: q === "(display-mode: standalone)" }),
      }),
    ).toBe(true);
    expect(isStandalone({ matchMedia: () => ({ matches: false }), navigator: {} })).toBe(false);
    expect(isStandalone({})).toBe(false);
    expect(isStandalone(undefined)).toBe(false);
  });

  test("the steps of this device come first: an iPhone or iPad (also one asking for the desktop site), an Android, the rest", () => {
    const iphone =
      "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1";
    const ipadDesktop =
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15";
    const android =
      "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36";
    expect(installPlatform({ userAgent: iphone })).toBe("ios");
    expect(installPlatform({ userAgent: ipadDesktop, maxTouchPoints: 5 })).toBe("ios");
    expect(installPlatform({ userAgent: ipadDesktop, maxTouchPoints: 0 })).toBe("other");
    expect(installPlatform({ userAgent: android })).toBe("android");
    expect(installPlatform({ userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64)" })).toBe(
      "other",
    );
    expect(installPlatform(undefined)).toBe("other");
    expect(installOrder("android")).toEqual(["android", "ios", "other"]);
    expect(installOrder("ios")).toEqual(["ios", "android", "other"]);
    expect(installOrder("other")).toEqual(["other", "ios", "android"]);
  });

  test("pwa_installed is owed once per device: the first opening of the installed app, never again", () => {
    const store = new Map<string, string>();
    const storage = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
    };
    expect(markInstalledOnce(storage)).toBe(true);
    expect(markInstalledOnce(storage)).toBe(false);
    expect([...store.keys()]).toEqual(["predigol.pwa_installed"]);
    expect(store.get("predigol.pwa_installed")).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  test("without storage it never says yes, so a reader who refuses storage is not counted at every opening", () => {
    const refusing = {
      getItem: () => {
        throw new Error("SecurityError");
      },
      setItem: () => {
        throw new Error("SecurityError");
      },
    };
    expect(markInstalledOnce(refusing)).toBe(false);
    const forgetting = { getItem: () => null, setItem: () => undefined };
    expect(markInstalledOnce(forgetting)).toBe(false);
  });
});

describe("a page open across a deploy (plan UX, A15)", () => {
  test("a script chunk the server no longer has reloads the page once - not in a loop", () => {
    const listeners: Array<(e: { preventDefault: () => void }) => void> = [];
    const store = new Map<string, string>();
    let reloads = 0;
    let prevented = 0;
    const raised: string[] = [];
    const scope = globalThis as { window?: unknown };
    const before = scope.window;
    scope.window = {
      dispatchEvent: (e: Event) => void raised.push(e.type),
      addEventListener: (_: string, fn: (e: { preventDefault: () => void }) => void) =>
        listeners.push(fn),
      sessionStorage: {
        getItem: (k: string) => store.get(k) ?? null,
        setItem: (k: string, v: string) => void store.set(k, v),
      },
      location: {
        reload: () => {
          reloads += 1;
        },
      },
    };
    try {
      reloadOnStaleChunks();
      const event = { preventDefault: () => void (prevented += 1) };
      listeners.forEach((fn) => fn(event));
      expect([reloads, prevented]).toEqual([1, 1]);
      // the reloaded page meets the same missing chunk at once: no second reload within 30 s
      listeners.forEach((fn) => fn(event));
      expect([reloads, prevented]).toEqual([1, 1]);
      // ... and the page is told, so that it offers «Recargar» instead of staying broken in silence (closing plan 5.3)
      expect(raised).toEqual(["predigol:stale-module"]);
    } finally {
      scope.window = before;
    }
  });
});
