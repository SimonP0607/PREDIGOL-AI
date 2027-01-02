/// <reference types="bun" />
// UX-632: who opens an account on the way to something gets to it. The walk, from a friend's link to inside, is e2e/signup.spec.ts.
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { keepWay, registerPath, takeWay, wayOf } from "./wayBack";

const HOUR = 3_600_000;
const real = (globalThis as { localStorage?: unknown }).localStorage;
let kept: Map<string, string>;

beforeEach(() => {
  kept = new Map();
  (globalThis as { localStorage?: unknown }).localStorage = {
    getItem: (k: string) => kept.get(k) ?? null,
    setItem: (k: string, v: string) => void kept.set(k, v),
    removeItem: (k: string) => void kept.delete(k),
  };
});
afterEach(() => {
  if (real === undefined) delete (globalThis as { localStorage?: unknown }).localStorage;
  else (globalThis as { localStorage?: unknown }).localStorage = real;
});

describe("where a person was going when they had no account", () => {
  test("a page of this site, whole; never another site, the sign-in, the account's pages or Inicio itself", () => {
    for (const way of ["/polla/i/abc", "/matches/29778#analysis", "/picks?day=2027-01-02"])
      expect(wayOf(way)).toBe(way);
    for (const no of [
      null,
      undefined,
      "",
      "https://otro.sitio/x",
      "//otro.sitio",
      "/\\otro.sitio",
      "javascript:alert(1)",
      "/",
      "/home",
      "/login?next=/picks",
      "/register",
      "/verify-email#t=x",
    ])
      expect([no, wayOf(no)]).toEqual([no, null]);
  });

  test("the registration's address remembers it", () => {
    expect(registerPath("/polla/i/abc")).toBe("/register?next=%2Fpolla%2Fi%2Fabc");
    expect(registerPath("//otro.sitio")).toBe("/register");
    expect(registerPath(undefined)).toBe("/register");
  });

  test("kept for a day and a half, and taken once", () => {
    keepWay("/polla/i/abc", 0);
    expect(takeWay(35 * HOUR)).toBe("/polla/i/abc");
    expect(takeWay(35 * HOUR)).toBeNull();
    keepWay("/polla/i/abc", 0);
    expect(takeWay(37 * HOUR)).toBeNull();
  });

  test("an account opened from nowhere in particular forgets the one before; what is not ours is nothing", () => {
    keepWay("/polla/i/abc");
    keepWay(undefined);
    expect(takeWay()).toBeNull();
    for (const odd of ["{", "null", "7", '{"way":"//otro.sitio","at":9e15}', '{"way":"/picks"}']) {
      kept.set("predigol.wayBack", odd);
      expect([odd, takeWay()]).toEqual([odd, null]);
    }
  });
});
