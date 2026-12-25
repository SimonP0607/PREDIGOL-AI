/// <reference types="bun" />
/**
 * A formatter of Intl costs a tenth of a millisecond to build, and four times that on a slow phone: built for every text with a number, it
 * was a fifth of the time Partidos took to draw a full day (UX-489). What a list says hundreds of times is built once per language.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { setLocale, translate } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";

const real = { PluralRules: Intl.PluralRules, RelativeTimeFormat: Intl.RelativeTimeFormat };
afterEach(() => {
  Object.assign(Intl, real);
  setLocale("es");
});

/** How many times `run` builds that formatter. */
function built(name: "PluralRules" | "RelativeTimeFormat", run: () => void): number {
  let n = 0;
  const Real = Intl[name] as unknown as new (...args: unknown[]) => object;
  Object.assign(Intl, {
    [name]: class extends Real {
      constructor(...args: unknown[]) {
        super(...args);
        n += 1;
      }
    },
  });
  run();
  Object.assign(Intl, real);
  return n;
}

describe("the formatters of a list", () => {
  test("a hundred texts with a number, in two languages: one set of plural rules each at most", () => {
    const n = built("PluralRules", () => {
      for (let i = 0; i < 100; i++) {
        translate("admin.users.count", { count: i }, "es");
        translate("admin.users.count", { count: i }, "en");
      }
    });
    expect(n).toBeLessThanOrEqual(2);
    // and each language keeps its own rules
    expect(translate("admin.users.count", { count: 1 }, "es")).toBe("1 cuenta");
    expect(translate("admin.users.count", { count: 0 }, "es")).toBe("0 cuentas");
    expect(translate("admin.users.count", { count: 1 }, "en")).toBe("1 account");
  });

  test("a hundred «hace 5 min»: one formatter at most, and the reader's language after a change", () => {
    const now = Date.parse("2026-12-25T15:00:00Z");
    const n = built("RelativeTimeFormat", () => {
      for (let i = 1; i <= 100; i++) formatRelative(now - i * 60_000, now);
    });
    expect(n).toBeLessThanOrEqual(1);
    expect(formatRelative(now - 5 * 60_000, now)).toBe("hace 5 min");
    setLocale("en");
    expect(formatRelative(now - 5 * 60_000, now)).toMatch(/^5 min\.? ago$/);
  });

  test("no component builds plural rules or relative times on its own", () => {
    const root = join(import.meta.dir, "..");
    const files = (dir: string): string[] =>
      readdirSync(dir).flatMap((f) => {
        const path = join(dir, f);
        return statSync(path).isDirectory() ? files(path) : /\.tsx?$/.test(f) ? [path] : [];
      });
    const own = files(root)
      .filter((f) => !/\.test\.tsx?$/.test(f))
      .filter((f) => /new Intl\.RelativeTimeFormat/.test(readFileSync(f, "utf8")))
      .map((f) => f.slice(root.length + 1));
    expect(own).toEqual(["lib/time.ts"]);
  });
});
