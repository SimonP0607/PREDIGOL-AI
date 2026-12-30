/**
 * What has the keyboard's focus is always in sight (WCAG 2.2, 2.4.11; UX-497): never behind a bar - the header, the one that stays
 * under it (a match's tabs, the days of Partidos) and, on a phone, the bar at the bottom -, nor half out of a strip that slides. The
 * browser takes such a control for one in view and leaves the page where it was: with the Tab key the reader went through prices,
 * matches and links without seeing which one. It comes with the first Tab (lib/onTab.ts): who never presses it downloads nothing.
 */
import { restingTop } from "./alongside";

const EDGE = 2;

/** What stays in place over a point of the control while the page scrolls; null when the point shows the control. */
function barOver(el: Element, x: number, y: number): Element | null {
  let at = document.elementFromPoint(x, y);
  if (!at || el.contains(at) || at.contains(el)) return null;
  for (; at; at = at.parentElement) {
    const { position } = getComputedStyle(at);
    // a dialog stays in place too, but the control is inside it
    if (position === "fixed" || position === "sticky") return at.contains(el) ? null : at;
  }
  return null;
}

/** Whether a bar is over the top, the middle or the foot of the control. */
export function behindABar(el: Element): boolean {
  const box = el.getBoundingClientRect();
  const x = Math.min(Math.max(box.left + box.width / 2, 0), window.innerWidth - 1);
  return [box.top + EDGE, box.top + box.height / 2, box.bottom - EDGE].some(
    (y) => y >= 0 && y < window.innerHeight && barOver(el, x, y) !== null,
  );
}

/** Brings what has the focus into sight, when it is not. */
export function show(el: Element | null): void {
  if (!el?.matches(":focus-visible")) return;
  const { width, height } = el.getBoundingClientRect();
  // not what is only heard, nor a whole panel: some of it is seen wherever the page is, and its middle says nothing
  if (width < 2 || height < 2 || height > window.innerHeight / 2) return;
  el.scrollIntoView({ block: "nearest", inline: "nearest" });
  // in a column that goes along with the page the control moves with it, and the browser falls short
  const { top, bottom } = el.getBoundingClientRect();
  if (top < -EDGE || bottom > window.innerHeight + EDGE)
    window.scrollBy({ top: restingTop(el) - window.innerHeight / 3 });
  if (behindABar(el)) el.scrollIntoView({ block: "center", inline: "nearest" });
}

/** From now on, whenever the focus moves: once the browser has done its own scroll. */
export function watchFocus(): void {
  const look = () => requestAnimationFrame(() => show(document.activeElement));
  document.addEventListener("focusin", look);
  look();
}
