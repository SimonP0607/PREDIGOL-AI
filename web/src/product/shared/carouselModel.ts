/**
 * The arithmetic of a horizontal carousel of equal slides (UX-275): which slide is first in view from how far the strip
 * has scrolled, how many fit, and where an arrow or a key leads. No DOM here, so that it is tested without one.
 */

/** The first slide in view and how many are fully or mostly in view, from the strip's scroll offset. */
export function visibleSlides(
  scrollLeft: number,
  viewport: number,
  step: number,
  count: number,
): { first: number; last: number } {
  if (count <= 0 || step <= 0) return { first: 0, last: 0 };
  const first = Math.min(count - 1, Math.max(0, Math.round(scrollLeft / step)));
  // a slide counts as in view when at least half of it is
  const fit = Math.max(1, Math.floor((viewport + step * 0.5) / step));
  return { first, last: Math.min(count - 1, first + fit - 1) };
}

export type CarouselMove = "prev" | "next" | "first" | "last";

/** The slide a move leads to: never past either end, and none when it would not move. */
export function targetSlide(current: number, move: CarouselMove, count: number): number | null {
  if (count <= 1) return null;
  const next =
    move === "prev"
      ? current - 1
      : move === "next"
        ? current + 1
        : move === "first"
          ? 0
          : count - 1;
  const clamped = Math.min(count - 1, Math.max(0, next));
  return clamped === current ? null : clamped;
}

/** The move a key asks for, or null for any other key. */
export function moveOfKey(key: string): CarouselMove | null {
  switch (key) {
    case "ArrowLeft":
      return "prev";
    case "ArrowRight":
      return "next";
    case "Home":
      return "first";
    case "End":
      return "last";
    default:
      return null;
  }
}
