// UX-609: an answer given while another is made is shown at once and asked for once more; the rest is left alone.
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { getJson } from "@/lib/api/v1/client";
import { AGAIN_MS, askAgainForTheOld, isOld, noteRefreshing, REFRESHING } from "./freshen";

const real = { fetch: globalThis.fetch, window: (globalThis as { window?: unknown }).window };
beforeEach(() => {
  (globalThis as { window?: unknown }).window = Object.assign(new EventTarget(), {
    location: { origin: "https://predigolai.com" },
  });
});
afterEach(() => {
  globalThis.fetch = real.fetch;
  if (real.window === undefined) delete (globalThis as { window?: unknown }).window;
  else (globalThis as { window?: unknown }).window = real.window;
});

/** A page with these questions on the screen; `soon` runs what was left for a moment later. */
function page(answers: Record<string, Array<{ n: number; refreshing?: boolean }>>) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const left: Array<() => void> = [];
  const waits: number[] = [];
  askAgainForTheOld(client, (run, ms) => {
    left.push(run);
    waits.push(ms);
  });
  const asked: string[] = [];
  globalThis.fetch = ((to: URL) => {
    const path = String(to).replace(/^.*\/api\/v1/, "");
    asked.push(path);
    const next = answers[path]!.shift()!;
    return Promise.resolve(
      new Response(JSON.stringify({ n: next.n }), {
        headers: next.refreshing ? { [REFRESHING]: "1" } : {},
      }),
    );
  }) as unknown as typeof fetch;
  const show = (path: string) =>
    new QueryObserver(client, {
      queryKey: [path],
      queryFn: () => getJson<{ n: number }>(path),
    }).subscribe(() => undefined);
  const settle = async () => {
    for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 1));
  };
  const soon = async () => {
    for (const run of left.splice(0)) run();
    await settle();
  };
  return { client, asked, waits, show, settle, soon };
}

describe("an answer that is being made again", () => {
  test("is shown at once, asked for once more, and replaced", async () => {
    const p = page({ "/today": [{ n: 1, refreshing: true }, { n: 2 }], "/daily": [{ n: 7 }] });
    p.show("/today");
    p.show("/daily");
    await p.settle();
    expect(p.client.getQueryData(["/today"])).toEqual({ n: 1 });
    expect(p.waits).toEqual([AGAIN_MS]);
    await p.soon();
    expect(p.client.getQueryData(["/today"])).toEqual({ n: 2 });
    // only the one that came with the mark
    expect(p.asked).toEqual(["/today", "/daily", "/today"]);
    await p.soon();
    expect(p.asked).toHaveLength(3);
  });

  test("once: if the other one is not ready even then, the page goes on at its own rhythm", async () => {
    const p = page({
      "/today": [
        { n: 1, refreshing: true },
        { n: 1, refreshing: true },
        { n: 1, refreshing: true },
      ],
    });
    p.show("/today");
    await p.settle();
    await p.soon();
    await p.soon();
    expect(p.asked).toHaveLength(2);
  });

  test("several that came together are asked for together", async () => {
    const p = page({
      "/today": [{ n: 1, refreshing: true }, { n: 2 }],
      "/home": [{ n: 3, refreshing: true }, { n: 4 }],
    });
    p.show("/today");
    p.show("/home");
    await p.settle();
    expect(p.waits).toHaveLength(1);
    await p.soon();
    expect(p.client.getQueryData(["/home"])).toEqual({ n: 4 });
    expect(p.client.getQueryData(["/today"])).toEqual({ n: 2 });
  });

  test("a list read page by page carries the mark of its pages", () => {
    const first = {};
    noteRefreshing(first);
    expect(isOld({ pages: [{}, first] })).toBe(true);
    expect(isOld({ pages: [{}] })).toBe(false);
    expect(isOld(null)).toBe(false);
  });
});
