/// <reference types="bun" />
/** The list of competitions past the API's 200 a page (UX-351): on 21-dic there were exactly 200 followed ones. */
import { afterEach, expect, test } from "bun:test";
import { v1 } from "./client";

const realFetch = globalThis.fetch;
const scope = globalThis as { window?: unknown };
afterEach(() => {
  globalThis.fetch = realFetch;
  delete scope.window;
});

/** A server with `tracked` followed competitions first and `rest` more after them. */
function serve(tracked: number, rest: number): string[] {
  const asked: string[] = [];
  const all = Array.from({ length: tracked + rest }, (_, i) => ({
    id: i + 1,
    is_tracked: i < tracked,
  }));
  scope.window = { location: { origin: "https://predigol.test" }, dispatchEvent: () => true };
  globalThis.fetch = (async (url: URL | string) => {
    const q = new URL(String(url)).searchParams;
    const offset = Number(q.get("offset") ?? 0);
    asked.push(q.toString());
    const data = all.slice(offset, offset + Number(q.get("limit")));
    const body = { status: "ok", data, reason: null, meta: { total: all.length } };
    return new Response(JSON.stringify(body), { status: 200 });
  }) as unknown as typeof fetch;
  return asked;
}

test("one page when the followed ones end in it", async () => {
  const asked = serve(150, 90);
  expect((await v1.competitions()).data).toHaveLength(200);
  expect(asked).toEqual(["limit=200"]);
});

test("the next pages while there may be more followed ones", async () => {
  const asked = serve(415, 20);
  const { data } = await v1.competitions();
  expect(data.filter((c) => c.is_tracked)).toHaveLength(415);
  expect(new Set(data.map((c) => c.id)).size).toBe(data.length);
  expect(asked).toEqual(["limit=200", "limit=200&offset=200", "limit=200&offset=400"]);
});
