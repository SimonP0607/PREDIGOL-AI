/// <reference types="bun" />
/** The search is asked with the reader's time zone, so that the team of their country leads among those of the same name (IA-638, UX-571). */
import { afterEach, expect, test } from "bun:test";
import { getTimeZone, setTimeZone } from "@/lib/time";
import { searchQuery } from "./useReaderSearch";

const realFetch = globalThis.fetch;
const realZone = getTimeZone();
const scope = globalThis as { window?: unknown };
afterEach(() => {
  globalThis.fetch = realFetch;
  setTimeZone(realZone);
  delete scope.window;
});

test("the time zone travels with the question, and each one keeps its own answer", async () => {
  const asked: string[] = [];
  scope.window = { location: { origin: "https://predigol.test" }, dispatchEvent: () => true };
  globalThis.fetch = (async (url: URL | string) => {
    asked.push(new URL(String(url)).searchParams.toString());
    const body = { status: "ok", data: { groups: [] }, reason: null };
    return new Response(JSON.stringify(body), { status: 200 });
  }) as unknown as typeof fetch;

  setTimeZone("America/Bogota");
  const home = searchQuery("nacional");
  await home.queryFn();
  setTimeZone("America/Montevideo");
  const away = searchQuery("nacional");
  await away.queryFn();

  expect(asked).toEqual([
    "q=nacional&country=America%2FBogota",
    "q=nacional&country=America%2FMontevideo",
  ]);
  expect(home.queryKey).not.toEqual(away.queryKey);
});
