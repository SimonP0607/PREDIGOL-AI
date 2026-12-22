// UX-372: the files a page starts with are asked for again; the script runs alone in the document's head.
import { describe, expect, test } from "bun:test";
import { FIRST_FILES_AGAIN } from "./firstFiles";

type Kind = "LINK" | "SCRIPT";

class FakeFile {
  rel: string;
  type: string;
  src: string;
  async = false;
  attributes = new Map<string, string>();
  constructor(
    public tagName: Kind,
    public sheet: { cssRules: unknown[] } | null = null,
  ) {
    this.rel = tagName === "LINK" ? "stylesheet" : "";
    this.type = tagName === "SCRIPT" ? "module" : "";
    this.src = tagName === "SCRIPT" ? "/assets/index-x.js" : "";
  }
  getAttribute = (name: string) => this.attributes.get(name) ?? null;
  setAttribute = (name: string, value: string) => void this.attributes.set(name, value);
  removeAttribute = (name: string) => void this.attributes.delete(name);
  after = (next: FakeFile) => void page.push(next);
  cloneNode() {
    const next = new FakeFile(this.tagName);
    next.attributes = new Map(this.attributes);
    return next;
  }
}

let page: FakeFile[] = [];

/** Runs the script on a page with these files, with a server that answers `up`; `waits` are the pauses it asked for. */
function run(files: FakeFile[], up: () => boolean = () => true, store = new Map<string, string>()) {
  page = files;
  const waits: number[] = [];
  const seen = { reloads: 0 };
  let failed: (event: { target: unknown }) => void = () => undefined;
  const pending: Array<() => void> = [];
  new Function(
    "document",
    "addEventListener",
    "setTimeout",
    "sessionStorage",
    "fetch",
    "location",
    FIRST_FILES_AGAIN,
  )(
    {
      querySelectorAll: () => files.filter((f) => f.rel === "stylesheet"),
      createElement: () => new FakeFile("SCRIPT"),
    },
    (_: string, fn: typeof failed) => (failed = fn),
    (fn: () => void, wait: number) => {
      waits.push(wait);
      pending.push(fn);
    },
    {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
    },
    async () => ({ ok: up() }),
    { href: "https://predigolai.com/login", reload: () => void (seen.reloads += 1) },
  );
  const settle = () => new Promise((done) => setTimeout(done, 0));
  return {
    waits,
    seen,
    fail: (target: unknown) => failed({ target }),
    next: async () => {
      pending.shift()?.();
      await settle();
    },
    settle,
  };
}

const arrived = () => new FakeFile("LINK", { cssRules: [{}] });

describe("the page's style sheet", () => {
  test("one that arrived is left alone", () => {
    const { waits } = run([arrived()]);
    expect([waits, page.length]).toEqual([[], 1]);
  });

  test("one that failed before the script ran is asked for again, and again if it fails, four times in all", async () => {
    const lost = new FakeFile("LINK", { cssRules: [] }); // Chrome gives a failed sheet an empty one; others, none
    lost.setAttribute("data-precedence", "default");
    const { waits, fail, next, seen } = run([lost]);
    fail(lost); // the browser may also say so afterwards: it is one failure, not two
    for (let i = 0; i < 5; i++) {
      await next();
      fail(page.at(-1));
    }
    expect(waits).toEqual([400, 1500, 4000]);
    expect(page.slice(1).map((l) => l.getAttribute("data-asked"))).toEqual(["1", "2", "3"]);
    // React keeps its own sheet by this mark: the copies are not its business
    expect(page.slice(1).every((l) => l.getAttribute("data-precedence") === null)).toBe(true);
    expect(seen.reloads).toBe(0);
  });
});

describe("the script the app starts with", () => {
  test("is asked for again on the same page", async () => {
    const { waits, fail, next, seen } = run([arrived(), new FakeFile("SCRIPT")]);
    fail(page[1]);
    await next();
    const again = page[2]!;
    expect([again.tagName, again.type, again.async, again.src]).toEqual([
      "SCRIPT",
      "module",
      true,
      "/assets/index-x.js",
    ]);
    expect([waits, seen.reloads]).toEqual([[400], 0]);
  });

  test("a browser that remembers the failure gets a new page, once the server answers", async () => {
    let up = false;
    const { waits, fail, next, seen, settle } = run([new FakeFile("SCRIPT")], () => up);
    fail(page[0]);
    await next();
    fail(page[1]);
    await settle();
    expect([seen.reloads, waits]).toEqual([0, [400, 2000]]); // the page would be the server's error: it waits
    up = true;
    await next();
    expect(seen.reloads).toBe(1);
  });

  test("never in a loop: two new pages a minute at most", async () => {
    const store = new Map<string, string>();
    let reloads = 0;
    for (let i = 0; i < 4; i++) {
      const { fail, next, seen, settle } = run([new FakeFile("SCRIPT")], () => true, store);
      fail(page[0]);
      await next();
      fail(page[1]);
      await settle();
      reloads += seen.reloads;
    }
    expect(reloads).toBe(2);
  });
});

test("an image, a preload or a script of someone else's is not its business", () => {
  const { waits, fail } = run([]);
  fail({ tagName: "IMG" });
  fail({ tagName: "LINK", rel: "modulepreload" });
  fail({ tagName: "SCRIPT", type: "", src: "/x.js" });
  fail(null);
  expect(waits).toEqual([]);
});
