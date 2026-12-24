// SEG-022: a script written inside a page runs only with the number of that page.
import { describe, expect, test } from "bun:test";
import { newNonce, pagePolicy } from "./contentPolicy";

describe("the policy of a page", () => {
  test("its number is 128 random bits, another one every time", () => {
    const seen = new Set(Array.from({ length: 200 }, newNonce));
    expect(seen.size).toBe(200);
    for (const nonce of seen) expect(atob(nonce)).toHaveLength(16);
  });

  test("scripts: our own files and what carries the number, nothing else", () => {
    const rules = new Map(
      pagePolicy("bnVtYmVy")
        .split("; ")
        .map((rule) => {
          const [name, ...values] = rule.split(" ");
          return [name, values.join(" ")] as const;
        }),
    );
    expect(rules.get("script-src")).toBe("'self' 'nonce-bnVtYmVy'");
    expect(rules.get("default-src")).toBe("'self'");
    expect(rules.get("img-src")).toBe("'self' data: blob:"); // the pictures are ours (UX-429)
    expect(rules.get("object-src")).toBe("'none'");
    expect(rules.get("base-uri")).toBe("'self'");
    expect(rules.get("frame-ancestors")).toBe("'none'");
    expect(pagePolicy("x")).not.toContain("unsafe-eval");
    expect(pagePolicy("x").match(/unsafe-inline/g)).toHaveLength(1); // styles
  });
});
