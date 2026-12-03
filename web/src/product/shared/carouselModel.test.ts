/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import { moveOfKey, targetSlide, visibleSlides } from "./carouselModel";

describe("which slides are in view", () => {
  test("at the start, the first ones that fit", () => {
    expect(visibleSlides(0, 300, 300, 5)).toEqual({ first: 0, last: 0 });
    expect(visibleSlides(0, 640, 320, 5)).toEqual({ first: 0, last: 1 });
  });
  test("follows the scroll, never past the last slide", () => {
    expect(visibleSlides(640, 640, 320, 5)).toEqual({ first: 2, last: 3 });
    expect(visibleSlides(5000, 640, 320, 5)).toEqual({ first: 4, last: 4 });
  });
  test("nothing to show without slides or without a width", () => {
    expect(visibleSlides(0, 300, 300, 0)).toEqual({ first: 0, last: 0 });
    expect(visibleSlides(0, 300, 0, 3)).toEqual({ first: 0, last: 0 });
  });
});

describe("where an arrow or a key leads", () => {
  test("one step either way, clamped at both ends", () => {
    expect(targetSlide(1, "next", 4)).toBe(2);
    expect(targetSlide(1, "prev", 4)).toBe(0);
    expect(targetSlide(0, "prev", 4)).toBeNull();
    expect(targetSlide(3, "next", 4)).toBeNull();
  });
  test("first and last", () => {
    expect(targetSlide(2, "first", 4)).toBe(0);
    expect(targetSlide(1, "last", 4)).toBe(3);
    expect(targetSlide(0, "first", 4)).toBeNull();
  });
  test("a single slide does not move", () => {
    expect(targetSlide(0, "next", 1)).toBeNull();
  });
  test("the keys: arrows, Home and End; no other key", () => {
    expect(moveOfKey("ArrowLeft")).toBe("prev");
    expect(moveOfKey("ArrowRight")).toBe("next");
    expect(moveOfKey("Home")).toBe("first");
    expect(moveOfKey("End")).toBe("last");
    expect(moveOfKey("Tab")).toBeNull();
    expect(moveOfKey("Enter")).toBeNull();
  });
});
