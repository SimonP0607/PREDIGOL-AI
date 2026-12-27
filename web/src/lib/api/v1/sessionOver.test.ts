/// <reference types="bun" />
/**
 * UX-545: a wrong code of the second factor answers 401, as a session that ended does, and the session is still alive. Until now the
 * page took one for the other: whoever mistyped the code when asking for a copy of their data went to the sign-in page and came back
 * to a closed form, with nothing said.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { LiveApiError, UNAUTHENTICATED_EVENT, v1 } from "./client";

const real = { fetch: globalThis.fetch, window: (globalThis as { window?: unknown }).window };

afterEach(() => {
  globalThis.fetch = real.fetch;
  if (real.window === undefined) delete (globalThis as { window?: unknown }).window;
  else (globalThis as { window?: unknown }).window = real.window;
});

/** The answer of the API to one request, and whether the page was told that the session is over. */
async function refused(code: string, status: number, ask: () => Promise<unknown>) {
  const page = Object.assign(new EventTarget(), {
    location: { origin: "https://predigol.test" },
  });
  let over = false;
  page.addEventListener(UNAUTHENTICATED_EVENT, () => (over = true));
  (globalThis as { window?: unknown }).window = page;
  globalThis.fetch = (() =>
    Promise.resolve(
      new Response(JSON.stringify({ status: "error", error: { code, message: code } }), {
        status,
      }),
    )) as unknown as typeof fetch;
  const error = await ask().then(
    () => null,
    (e: unknown) => e,
  );
  expect(error).toBeInstanceOf(LiveApiError);
  return { over, code: (error as LiveApiError).code };
}

const copy = () => v1.exportMyData({ password: "x", code: "000000" });

describe("what the page takes for a session that is over", () => {
  test("a wrong code is not one: the form keeps what was written and says it", async () => {
    expect(await refused("invalid_code", 401, copy)).toEqual({ over: false, code: "invalid_code" });
    const reader = () => v1.exportCustomer(7, { password: "x", code: "000000" });
    expect((await refused("invalid_code", 401, reader)).over).toBe(false);
  });

  test("a session that ended still is, and a wrong password never was", async () => {
    expect((await refused("unauthenticated", 401, copy)).over).toBe(true);
    expect((await refused("wrong_password", 403, copy)).over).toBe(false);
  });
});
