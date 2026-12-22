/// <reference types="bun" />
/**
 * UX-362: what failed because the API was not there (a deploy restarts it for some seconds) is asked for again until it answers. An
 * answer of the API's own - a 404, a 500, a sign-in that is over - is not.
 */
import { afterEach, beforeEach, describe, expect, jest, test } from "bun:test";
import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { apiAway, askAgainWhenAway, EVERY_MS, SLOW_TICKS, SOON_TIMES } from "./comeBack";
import { LiveApiError } from "./v1/client";

const failure = (status: number) => new LiveApiError("x", status, "error", null);
const flush = async () => {
  for (let i = 0; i < 20; i++) await Promise.resolve();
};
async function after(ms: number): Promise<void> {
  jest.advanceTimersByTime(ms);
  await flush();
}

let client: QueryClient;
let stops: Array<() => void> = [];

/** A question on the screen whose answers come from `answers`, one each time; the last one repeats. */
async function screen(
  key: string,
  answers: Array<number | "ok">,
): Promise<{ asked: () => number }> {
  let asked = 0;
  const observer = new QueryObserver(client, {
    queryKey: [key],
    retry: false,
    queryFn: async () => {
      const answer = answers[Math.min(asked, answers.length - 1)] as number | "ok";
      asked += 1;
      if (answer !== "ok") throw failure(answer);
      return "ok";
    },
  });
  stops.push(observer.subscribe(() => undefined));
  await flush();
  return { asked: () => asked };
}

beforeEach(() => {
  jest.useFakeTimers();
  client = new QueryClient();
  stops = [];
});
afterEach(() => {
  for (const stop of stops) stop();
  client.clear();
  jest.useRealTimers();
});

describe("the API was not there", () => {
  test("no network, or a proxy that found nobody; not the API's own answers", () => {
    expect([0, 502, 503].map((s) => apiAway(failure(s)))).toEqual([true, true, true]);
    expect([400, 401, 403, 404, 429, 500, 504].filter((s) => apiAway(failure(s)))).toEqual([]);
    expect(apiAway(new Error("x"))).toBe(false);
    expect(apiAway(null)).toBe(false);
  });

  test("it is asked again until it answers, and no more", async () => {
    stops.push(askAgainWhenAway(client, () => true));
    const me = await screen("me", [502, 0, "ok"]);
    expect(me.asked()).toBe(1);
    await after(EVERY_MS - 1);
    expect(me.asked()).toBe(1);
    await after(1);
    expect(me.asked()).toBe(2);
    await after(EVERY_MS);
    expect(me.asked()).toBe(3);
    expect(client.getQueryData<string>(["me"])).toBe("ok");
    await after(EVERY_MS * 10);
    expect(me.asked()).toBe(3);
  });

  test("an answer of its own is not asked again", async () => {
    stops.push(askAgainWhenAway(client, () => true));
    const missing = await screen("missing", [404]);
    const broken = await screen("broken", [500]);
    const back = await screen("back", [502, "ok"]);
    await after(EVERY_MS * 5);
    expect([missing.asked(), broken.asked(), back.asked()]).toEqual([1, 1, 2]);
  });

  test("a page nobody is looking at waits", async () => {
    let looking = false;
    stops.push(askAgainWhenAway(client, () => looking));
    const me = await screen("me", [502, "ok"]);
    await after(EVERY_MS);
    await after(EVERY_MS);
    expect(me.asked()).toBe(1);
    looking = true;
    await after(EVERY_MS);
    expect(me.asked()).toBe(2);
  });

  test("when it is no restart, it is asked less", async () => {
    stops.push(askAgainWhenAway(client, () => true));
    const me = await screen("me", [502]);
    for (let i = 0; i < SOON_TIMES; i++) await after(EVERY_MS);
    expect(me.asked()).toBe(1 + SOON_TIMES);
    for (let i = 0; i < SLOW_TICKS * 2; i++) await after(EVERY_MS);
    expect(me.asked()).toBe(1 + SOON_TIMES + 2);
  });

  test("a screen that was left is not asked for", async () => {
    stops.push(askAgainWhenAway(client, () => true));
    const gone = await screen("gone", [502]);
    stops.pop()?.();
    await after(EVERY_MS * 3);
    expect(gone.asked()).toBe(1);
  });
});
