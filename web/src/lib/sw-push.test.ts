/// <reference types="bun" />
/**
 * The notices in the real public/sw.js (plan UX, B7; section 34), against a stand-in for the worker's global scope: every
 * push shows a notification - with what the messenger sent, or PrediGol's own words when the message cannot be read
 * (Safari withdraws the permission from a push that shows nothing) -, the same tag replaces the older one, and a tap
 * opens its page of PrediGol marked with its category: an open window of PrediGol goes there and comes to the front,
 * otherwise a new one opens; another site's address, a page written as //host or /\host, opens Inicio.
 *
 * Since UX-594: a match's notice takes the place of the one before and sounds again, unless it only adds who scored; where the browser does not
 * know tags (Safari) the one before is taken away first; its button asks the server for silence, or opens the match when it cannot; and an
 * installed app wears the figure of what is unread.
 */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const ORIGIN = "https://predigol.example";

type Listener = (event: unknown) => void;

interface Shown {
  title: string;
  options: {
    body: string;
    tag: string;
    icon: string;
    badge: string;
    silent: boolean;
    renotify: boolean;
    actions: { action: string; title: string }[];
    data: { url: string; tag: string; match: number | null };
  };
}

interface Asked {
  url: string;
  init: { method: string; credentials: string; headers: Record<string, string>; body: string };
}

interface FakeWindow {
  url: string;
  navigated: string[];
  focused: number;
  controlled: boolean;
}

function loadWorker(
  windows: FakeWindow[] = [],
  {
    tags = true,
    there = [],
    answer = () => Promise.resolve({ ok: true }),
  }: {
    /** Whether the browser puts a notice in the place of the one with its tag (Safari does not). */
    tags?: boolean;
    /** The tags of the notices on the screen. */
    there?: string[];
    /** What the server says to a write. */
    answer?: () => Promise<{ ok: boolean }>;
  } = {},
) {
  const listeners: Record<string, Listener> = {};
  const shown: Shown[] = [];
  const opened: string[] = [];
  const closed: string[] = [];
  const badges: number[] = [];
  const asked: Asked[] = [];
  const self = {
    location: new URL(ORIGIN),
    addEventListener: (type: string, fn: Listener) => {
      listeners[type] = fn;
    },
    skipWaiting: () => undefined,
    registration: {
      showNotification: (title: string, options: Shown["options"]) => {
        shown.push({ title, options });
        return Promise.resolve();
      },
      getNotifications: () =>
        Promise.resolve(there.map((tag) => ({ data: { tag }, close: () => closed.push(tag) }))),
    },
    navigator: {
      setAppBadge: (unread: number) => {
        badges.push(unread);
        return Promise.resolve();
      },
    },
    clients: {
      claim: () => Promise.resolve(),
      matchAll: () =>
        Promise.resolve(
          windows.map((w) => ({
            url: w.url,
            focus: () => {
              w.focused += 1;
              return Promise.resolve(w);
            },
            navigate: (url: string) => {
              if (!w.controlled) return Promise.reject(new TypeError("not controlled"));
              w.navigated.push(url);
              return Promise.resolve({
                focus: () => {
                  w.focused += 1;
                  return Promise.resolve(w);
                },
              });
            },
          })),
        ),
      openWindow: (url: string) => {
        opened.push(url);
        return Promise.resolve(null);
      },
    },
  };
  const source = readFileSync(join(import.meta.dir, "..", "..", "public", "sw.js"), "utf8");
  const caches = { open: () => Promise.resolve({ addAll: () => Promise.resolve() }) };
  const ask = (url: string, init: Asked["init"]) => {
    asked.push({ url, init });
    return answer();
  };
  const Notification = { prototype: tags ? { renotify: false } : {} };
  new Function("self", "caches", "fetch", "Notification", source)(self, caches, ask, Notification);
  return { listeners, shown, opened, closed, badges, asked };
}

async function push(worker: ReturnType<typeof loadWorker>, data: unknown, raw = false) {
  let pending: Promise<unknown> = Promise.resolve();
  worker.listeners["push"]?.({
    data:
      data === undefined
        ? null
        : {
            json: () => {
              if (raw) throw new SyntaxError("not JSON");
              return data;
            },
          },
    waitUntil: (p: Promise<unknown>) => (pending = p),
  });
  await pending;
  return worker.shown.at(-1);
}

async function tap(worker: ReturnType<typeof loadWorker>, data: unknown, action = "") {
  let closed = 0;
  let pending: Promise<unknown> = Promise.resolve();
  worker.listeners["notificationclick"]?.({
    action,
    notification: {
      data,
      close: () => {
        closed += 1;
      },
    },
    waitUntil: (p: Promise<unknown>) => (pending = p),
  });
  await pending;
  return closed;
}

const NOTICE = {
  title: "Ganado: tu pick de Atlético Nacional–Millonarios",
  body: "Mira cómo se liquidó.",
  url: "/matches/42#postmatch",
  tag: "result:pick:7",
  category: "result",
};
/** Of a match being played, as the messenger sends it (backend fbi.messaging.push_jobs). */
const GOAL = {
  title: "Gol de Junior",
  body: "Junior 2\u20130 Nacional. José Enamorado, 61'.",
  url: "/matches/42",
  tag: "match:42",
  category: "goals",
  match: 42,
  badge: 3,
  actions: [
    { action: "open", title: "Ver el partido" },
    { action: "mute", title: "Silenciar" },
  ],
};
describe("a push shows a notification, always", () => {
  test("with the messenger's words, its tag and the page it opens marked with its category", async () => {
    const shown = await push(loadWorker(), NOTICE);
    expect(shown?.title).toBe(NOTICE.title);
    expect(shown?.options.body).toBe(NOTICE.body);
    expect(shown?.options.tag).toBe("result:pick:7");
    expect(shown?.options.icon).toMatch(/^\/brand\/.+\.png$/);
    expect(shown?.options.data.url).toBe("/matches/42?notice=result#postmatch");
  });

  test("a message that cannot be read, an empty one or one without a title: PrediGol's own words, Inicio", async () => {
    for (const [data, raw] of [
      [{}, true],
      [undefined, false],
      [{ title: "   " }, false],
      ["just a string", false],
    ] as const) {
      const shown = await push(loadWorker(), data, raw);
      expect(shown?.title).toBe("PrediGol");
      expect(shown?.options.data.url.startsWith("/home")).toBe(true);
    }
  });

  test("a title and a line longer than the queue allows are cut, never refused", async () => {
    const shown = await push(loadWorker(), {
      ...NOTICE,
      title: "t".repeat(500),
      body: "b".repeat(900),
    });
    expect(shown?.title.length).toBe(120);
    expect(shown?.options.body.length).toBe(300);
  });

  test.each([
    ["https://evil.example/x", "/home?notice=result"],
    ["//evil.example/x", "/home?notice=result"],
    ["/\\evil.example/x", "/home?notice=result"],
    ["javascript:alert(1)", "/home?notice=result"],
    ["/my-picks", "/my-picks?notice=result"],
    ["/profile#notifications", "/profile?notice=result#notifications"],
  ])("only PrediGol's own pages: %s opens %s", async (url, expected) => {
    const shown = await push(loadWorker(), { ...NOTICE, url });
    expect(shown?.options.data.url).toBe(expected);
  });

  test("a category that is not a word is not written into the address", async () => {
    const shown = await push(loadWorker(), { ...NOTICE, category: "x&y=1" });
    expect(shown?.options.data.url).toBe("/matches/42#postmatch");
  });
});

describe("the notice of a match (UX-594)", () => {
  test("it sounds again in the place of the one before, with its two buttons; and the app wears what is unread", async () => {
    const worker = loadWorker();
    const shown = await push(worker, GOAL);
    expect(shown?.options).toMatchObject({
      tag: "match:42",
      renotify: true,
      silent: false,
      actions: GOAL.actions,
      data: { url: "/matches/42?notice=goals", tag: "match:42", match: 42 },
    });
    expect(worker.badges).toEqual([3]);
    // who scored, added to the goal already told: no sound
    const later = await push(worker, { ...GOAL, silent: true });
    expect([later?.options.silent, later?.options.renotify]).toEqual([true, false]);
  });

  test("where tags are not known, the one of the same match is taken away first, and no other", async () => {
    const there = ["match:42", "match:7", "result:pick:7"];
    const safari = loadWorker([], { tags: false, there });
    await push(safari, GOAL);
    expect(safari.closed).toEqual(["match:42"]);
    const others = loadWorker([], { there });
    await push(others, GOAL);
    expect(others.closed).toEqual([]);
  });

  test("a category of two words marks its page too", async () => {
    const shown = await push(loadWorker(), { ...GOAL, category: "saved_goals" });
    expect(shown?.options.data.url).toBe("/matches/42?notice=saved_goals");
  });

  test("buttons only of a match, and only the two PrediGol knows; a figure that is not one is left out", async () => {
    const worker = loadWorker();
    expect((await push(worker, { ...GOAL, match: undefined }))?.options.actions).toEqual([]);
    const odd = [{ action: "delete", title: "x" }, null, { action: "mute" }, GOAL.actions[0]];
    expect((await push(worker, { ...GOAL, actions: odd }))?.options.actions).toEqual([
      GOAL.actions[0]!,
    ]);
    worker.badges.length = 0;
    await push(worker, { ...GOAL, badge: "3" });
    await push(worker, { ...GOAL, badge: -1 });
    expect(worker.badges).toEqual([]);
  });

  const data = { url: "/matches/42?notice=goals", tag: "match:42", match: 42 };

  test("«Silenciar» asks the server with the reader's own session, and opens nothing", async () => {
    const worker = loadWorker();
    expect(await tap(worker, data, "mute")).toBe(1);
    expect(worker.asked.map((a) => [a.url, a.init.method, a.init.credentials])).toEqual([
      ["/api/v1/me/match-alerts/42", "PUT", "same-origin"],
    ]);
    // as every write of the page: without it the server answers 403
    expect(worker.asked[0]?.init.headers["X-Requested-With"]).toBe("predigol");
    expect(JSON.parse(worker.asked[0]!.init.body)).toEqual({
      minutes_before: null,
      goals: false,
      more: false,
      muted: true,
    });
    expect(worker.opened).toEqual([]);
  });

  test("when it cannot be silenced the match opens, where its bell is", async () => {
    for (const answer of [
      () => Promise.resolve({ ok: false }),
      () => Promise.reject(new TypeError("no connection")),
    ]) {
      const worker = loadWorker([], { answer });
      await tap(worker, data, "mute");
      expect(worker.opened).toEqual([data.url]);
    }
  });

  test("the other button, and the notice itself, open the match", async () => {
    for (const action of ["open", ""]) {
      const worker = loadWorker();
      await tap(worker, data, action);
      expect([worker.opened, worker.asked]).toEqual([[data.url], []]);
    }
  });
});

describe("a tap opens the notice's page", () => {
  const url = "/matches/42?notice=result#postmatch";

  test("an open window of PrediGol goes to the page and comes to the front", async () => {
    const w: FakeWindow = { url: `${ORIGIN}/home`, navigated: [], focused: 0, controlled: true };
    const worker = loadWorker([w]);
    expect(await tap(worker, { url })).toBe(1);
    expect(w.navigated).toEqual([url]);
    expect(w.focused).toBe(1);
    expect(worker.opened).toEqual([]);
  });

  test("no window, another site's window or one this worker cannot move: a new window", async () => {
    const other: FakeWindow = {
      url: "https://elsewhere.example/",
      navigated: [],
      focused: 0,
      controlled: true,
    };
    const stuck: FakeWindow = {
      url: `${ORIGIN}/home`,
      navigated: [],
      focused: 0,
      controlled: false,
    };
    for (const windows of [[], [other], [stuck]]) {
      const worker = loadWorker(windows);
      await tap(worker, { url });
      expect(worker.opened).toEqual([url]);
    }
    expect(other.navigated).toEqual([]);
  });

  test("whatever a notification carries, a tap never leaves PrediGol", async () => {
    for (const data of [
      { url: "//evil.example" },
      { url: "https://evil.example" },
      null,
      { url: 7 },
    ]) {
      const worker = loadWorker();
      await tap(worker, data);
      expect(worker.opened).toEqual(["/home"]);
    }
  });
});
