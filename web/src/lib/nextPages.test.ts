// UX-614: the first page of each kind asks while its code comes, and its code comes before it is opened when the reader takes a while.
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { READER_KEY } from "./early";
import { howMany, NEXT_PAGES, openFastTheFirst } from "./nextPages";

const real = {
  window: (globalThis as { window?: unknown }).window,
  navigator: Object.getOwnPropertyDescriptor(globalThis, "navigator"),
};
let reader: string | null = "1";
let network: { saveData?: boolean; effectiveType?: string } | undefined;
const asked: string[] = [];

beforeEach(() => {
  reader = "1";
  network = undefined;
  asked.length = 0;
  (globalThis as { window?: unknown }).window = {
    localStorage: { getItem: (key: string) => (key === READER_KEY ? reader : null) },
    setTimeout: (run: () => void) => run(),
    requestIdleCallback: (run: () => void) => void run(),
    cancelIdleCallback: () => undefined,
  };
  Object.defineProperty(globalThis, "navigator", {
    configurable: true,
    get: () => ({ connection: network }),
  });
  (globalThis as { __early?: unknown }).__early = {
    at: 0,
    asked: {},
    open: (address: string, inside: boolean) => asked.push(`${address} ${inside}`),
  };
});
afterEach(() => {
  delete (globalThis as { __early?: unknown }).__early;
  if (real.window === undefined) delete (globalThis as { window?: unknown }).window;
  else (globalThis as { window?: unknown }).window = real.window;
  if (real.navigator) Object.defineProperty(globalThis, "navigator", real.navigator);
});

const KINDS: Array<[RegExp, string]> = [
  [/^\/matches\/\d+$/, "/matches/$fixtureId"],
  [/^\/matches$/, "/matches/"],
  [/^\/news$/, "/news/"],
  [/^\/teams\/\d+$/, "/teams/$teamId"],
  [/^\/home$/, "/home"],
  [/^\/admin/, "/admin"],
];

/** A router that goes where it is told; `broken`, the pages whose code does not arrive. */
function app(broken: string[] = []) {
  const heard: Record<string, Array<(e: unknown) => void>> = {};
  const brought: string[] = [];
  const left: Array<() => void> = [];
  const router = {
    subscribe: (name: string, fn: (e: unknown) => void) => {
      (heard[name] ??= []).push(fn);
      return () => undefined;
    },
    getMatchedRoutes: (pathname: string) => {
      const id = KINDS.find(([re]) => re.test(pathname))?.[1];
      return [[], {}, id ? { id } : undefined];
    },
    routesById: Object.fromEntries(NEXT_PAGES.map((id) => [id, { id }])),
    loadRouteChunk: (route: { id: string }) => {
      brought.push(route.id);
      return broken.includes(route.id) ? Promise.reject(new Error("gone")) : Promise.resolve();
    },
  };
  openFastTheFirst(router as never, (run) => left.push(run));
  let at: string | undefined;
  const say = (name: string, to: string, pathChanged = true) =>
    heard[name]?.forEach((fn) =>
      fn({
        fromLocation: at === undefined ? undefined : { pathname: at },
        toLocation: {
          pathname: to.split("?")[0],
          searchStr: to.includes("?") ? `?${to.split("?")[1]}` : "",
        },
        pathChanged,
      }),
    );
  return {
    brought,
    left,
    async go(to: string, pathChanged = true, times = 1) {
      for (let i = 0; i < times; i++) say("onBeforeNavigate", to, pathChanged);
      say("onResolved", to, pathChanged);
      at = to.split("?")[0];
      for (let i = 0; i < 40; i++) await Promise.resolve();
    },
    async rest() {
      left.splice(0).forEach((run) => run());
      for (let i = 0; i < 80; i++) await Promise.resolve();
    },
  };
}

describe("the first page of each kind", () => {
  test("asks for its first answers while its code comes, once; the next ones ask by themselves", async () => {
    const it = app();
    await it.go("/home");
    expect(asked).toEqual([]); // the page that opens asked for its own (early.ts)
    await it.go("/matches/7");
    await it.go("/matches");
    await it.go("/matches/8?m=x");
    await it.go("/matches/8?m=y", false);
    await it.go("/nobody-knows");
    await it.go("/news", true, 2); // the same way said twice before it is there
    expect(asked).toEqual(["/matches/7 true", "/matches true", "/news true"]);
  });

  test("with the page read for a while, the code of the next ones comes, one at a time and in order", async () => {
    const it = app();
    await it.go("/matches");
    expect(it.brought).toEqual([]);
    await it.rest();
    expect(it.brought).toEqual(NEXT_PAGES.filter((id) => id !== "/matches/"));
    // and what came is here: nothing is asked ahead of it
    await it.go("/teams/3");
    expect(asked).toEqual([]);
  });

  test("one that does not come ends it, without a word", async () => {
    const it = app(["/matches/"]);
    await it.go("/home");
    await it.rest();
    expect(it.brought).toEqual(["/matches/$fixtureId", "/matches/"]);
    await it.go("/matches/7");
    await it.go("/matches");
    expect(asked).toEqual(["/matches true"]);
  });

  test("nothing where nobody has signed in, in the console, or where the reader asked for less data", async () => {
    reader = null;
    const out = app();
    await out.go("/home");
    expect(out.left).toHaveLength(0);
    // and it begins when they do
    reader = "1";
    await out.go("/matches");
    expect(out.left).toHaveLength(1);
    const console_ = app();
    await console_.go("/admin/overview");
    expect(console_.left).toHaveLength(0);
    network = { saveData: true, effectiveType: "4g" };
    const saving = app();
    await saving.go("/home");
    await saving.rest();
    expect(saving.brought).toEqual([]);
  });

  test("what each network can bring", () => {
    expect(howMany(undefined)).toBe(NEXT_PAGES.length); // Safari says nothing of its network
    expect(howMany({ effectiveType: "4g" })).toBe(NEXT_PAGES.length);
    expect(howMany({ effectiveType: "3g" })).toBe(1);
    expect(howMany({ effectiveType: "2g" })).toBe(0);
    expect(howMany({ effectiveType: "slow-2g" })).toBe(0);
  });

  test("they are pages of the app", async () => {
    const tree = await Bun.file(new URL("../routeTree.gen.ts", import.meta.url)).text();
    for (const id of NEXT_PAGES) expect(tree).toContain(`id: '${id}'`);
  });
});
