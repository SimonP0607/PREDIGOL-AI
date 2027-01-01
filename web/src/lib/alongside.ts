/**
 * Two columns at a desk, one shorter than the other (UX-598): the short one goes along with the page until the long one ends, instead of
 * leaving half a window empty beside it. It stops under the page's bars when it fits in the window; when it does not, once its end is in
 * sight, so all of it is read on the way. Which of the two is the short one changes with the day: both carry it, and the long one never moves.
 *
 * A column tells its own height (`--column-h`); the rest is `position: sticky`. Before that, or without it, the column stands where it is.
 */
export const ALONGSIDE =
  "lg:sticky lg:top-[min(var(--column-top,5rem),calc(100dvh-var(--column-h,0px)-1.5rem))]";

/** The ref of a column with `ALONGSIDE`. */
export function tellsItsHeight(column: HTMLElement | null): (() => void) | undefined {
  if (!column || typeof ResizeObserver === "undefined") return undefined;
  const tell = () => column.style.setProperty("--column-h", `${Math.ceil(column.offsetHeight)}px`);
  column.setAttribute("data-alongside", "");
  const watch = new ResizeObserver(tell);
  watch.observe(column);
  tell();
  return () => watch.disconnect();
}

/**
 * Where something would be in the window if its column stood at its own place: what a jump to it has to count with. While the column goes
 * along, the page moves and the column does not, so the distance on the screen is not the one to travel.
 */
export function restingTop(el: Element): number {
  const { top } = el.getBoundingClientRect();
  const column = el.closest("[data-alongside]");
  const box = column?.getBoundingClientRect();
  // on a phone a column has no box of its own: its blocks are the page's
  if (!column?.parentElement || !box?.height) return top;
  return top - box.top + column.parentElement.getBoundingClientRect().top;
}
