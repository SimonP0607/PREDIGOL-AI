/// <reference types="bun" />
/**
 * The guard of the news of football (plan de correcciones UX, AP-N05 and AP-N06; contrato C-06; UX-552): no screen of the stories reads the
 * author of a source - it stays a `Missing` until the lawyer answers - or draws a picture of its own: the faces are the photo and the crest the
 * rest of the site shows, through its own components. And no address from the API is made a link without going through `safeUrl`.
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const dir = import.meta.dir;
const screens = readdirSync(dir).filter(
  (n) => /^Story\w*\.tsx$/.test(n) && !n.endsWith(".test.tsx"),
);
const read = (n: string) => readFileSync(join(dir, n), "utf8");

describe("the stories' screens", () => {
  test("there are screens to guard", () => {
    expect(screens.sort()).toEqual(["StoryPage.tsx", "StoryParts.tsx"]);
  });
  test("none reads a source's author or draws an image of a third party", () => {
    for (const n of screens) {
      const code = read(n);
      expect({ n, author: /\.author\b/.test(code) }).toEqual({ n, author: false });
      expect({ n, img: /<img\b|background-image|\.picture\b/.test(code) }).toEqual({
        n,
        img: false,
      });
    }
  });
  test("a link to a source goes through safeUrl: the screens take their outlets from `outletsOf` alone", () => {
    for (const n of screens)
      expect({ n, raw: /\b(?:story|card|line)\.sources\b/.test(read(n)) }).toEqual({
        n,
        raw: false,
      });
    expect(read("stories.ts")).toContain("url: safeUrl(s.url)");
  });
  test("a link out opens in a new tab without the opener", () => {
    for (const n of screens) {
      const code = read(n);
      if (/target="_blank"/.test(code))
        expect({ n, rel: code.includes('rel="noopener noreferrer"') }).toEqual({ n, rel: true });
    }
  });
});
