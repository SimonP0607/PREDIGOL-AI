// UX-613: what the parts of a page will ask for leaves with the page, and is asked for once.
import { describe, expect, test } from "bun:test";
import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { askAhead, type Question } from "./ahead";

/** A question answered when `answer` is called, and how many times it was asked. */
function question(name: string, more: Partial<Question> = {}) {
  const waiting: Array<(ok: boolean) => void> = [];
  const q: Question = {
    queryKey: ["v1", name],
    queryFn: () =>
      new Promise((give, fail) =>
        waiting.push((ok) => (ok ? give({ name }) : fail(new Error(name)))),
      ),
    ...more,
  };
  return { q, asked: () => waiting.length, answer: (ok = true) => waiting.at(-1)!(ok) };
}
const soon = () => new Promise((r) => setTimeout(r, 5));
const app = (retry: boolean | number = false) =>
  new QueryClient({ defaultOptions: { queries: { retry, retryDelay: 0, staleTime: 15_000 } } });

describe("asked for with the page", () => {
  test("the part that draws it finds it on its way, and nothing is asked twice", async () => {
    const client = app();
    const { q, asked, answer } = question("forecast");
    askAhead(client, [q]);
    const part = new QueryObserver(client, q);
    const off = part.subscribe(() => undefined);
    expect(asked()).toBe(1);
    expect(part.getCurrentResult().isPending).toBe(true);
    answer();
    await soon();
    expect(part.getCurrentResult().data).toEqual({ name: "forecast" });
    expect(asked()).toBe(1);
    off();
  });

  test("or already here", async () => {
    const client = app();
    const { q, asked, answer } = question("reading");
    askAhead(client, [q]);
    answer();
    await soon();
    const part = new QueryObserver(client, q);
    const off = part.subscribe(() => undefined);
    expect(part.getCurrentResult().data).toEqual({ name: "reading" });
    expect(asked()).toBe(1);
    off();
  });

  test("one that fails is tried again as its part would: as the app does, or not at all when the part says so", async () => {
    const client = app(1);
    const as = question("matches");
    const not = question("profile", { retry: false });
    askAhead(client, [as.q, not.q]);
    as.answer(false);
    not.answer(false);
    await soon();
    expect([as.asked(), not.asked()]).toEqual([2, 1]);
    // and the part that comes after a failure asks for it itself, waiting and not failing
    const part = new QueryObserver(client, not.q);
    const off = part.subscribe(() => undefined);
    expect(part.getCurrentResult().isPending).toBe(true);
    expect(not.asked()).toBe(2);
    not.answer();
    await soon();
    expect(part.getCurrentResult().data).toEqual({ name: "profile" });
    off();
  });

  test("one kept from a moment ago is not asked for again", () => {
    const client = app();
    const { q, asked } = question("center", { staleTime: 60_000 });
    client.setQueryData(q.queryKey, { name: "kept" });
    askAhead(client, [q]);
    expect(asked()).toBe(0);
  });
});
