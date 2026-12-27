/**
 * The height of a bar that sticks under the app bar, for what sticks under it - the headers of a list's groups (Partidos, Cuotas). It goes
 * to a CSS variable of the page, measured as it changes (a wrapped row, a rotated phone), and it is 0 where the bar does not stick (a phone
 * held sideways, where the app bar scrolls away too).
 */
import { useEffect, type RefObject } from "react";

export function useStickyHeight(
  name: `--${string}`,
  page: RefObject<HTMLDivElement | null>,
  bar: RefObject<HTMLDivElement | null>,
): void {
  useEffect(() => {
    const root = page.current;
    const el = bar.current;
    if (!root || !el || typeof ResizeObserver === "undefined") return;
    const measure = () => {
      const sticky = getComputedStyle(el).position === "sticky";
      root.style.setProperty(name, `${sticky ? el.offsetHeight : 0}px`);
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    window.addEventListener("resize", measure);
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [name, page, bar]);
}
