/// <reference types="bun" />
/**
 * IA-350: a name the provider stored with an HTML entity reaches the reader as plain text («A. N'Diaye», never «A. N&apos;Diaye»);
 * a name without one is returned untouched, and what is not an entity of a name is never guessed.
 */
import { describe, expect, test } from "bun:test";
import { plainName } from "./plainName";

describe("plainName", () => {
  test("the entities a name carries, named or numbered", () => {
    expect(plainName("A. N&apos;Diaye")).toBe("A. N'Diaye");
    expect(plainName("O&#39;Brien")).toBe("O'Brien");
    expect(plainName("D&#x27;Ambrosio")).toBe("D'Ambrosio");
    expect(plainName("Brighton &amp; Hove")).toBe("Brighton & Hove");
    expect(plainName("Jo&#227;o Pedro")).toBe("João Pedro");
  });

  test("a name without an entity, or nothing, comes back as it was", () => {
    expect(plainName("David Larrubia")).toBe("David Larrubia");
    expect(plainName("Tom & Jerry")).toBe("Tom & Jerry");
    expect(plainName(null)).toBeNull();
    expect(plainName(undefined)).toBeUndefined();
    expect(plainName("")).toBe("");
  });

  test("an unknown entity or a control character stays as written", () => {
    expect(plainName("A&bogus;B")).toBe("A&bogus;B");
    expect(plainName("A&#7;B")).toBe("A&#7;B");
    expect(plainName("A&#xD800;B")).toBe("A&#xD800;B");
  });
});
