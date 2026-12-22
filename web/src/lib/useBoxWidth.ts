/**
 * How wide a box is drawn, so a chart is made at that width and keeps its height and its 12 px words: scaled up from a phone's
 * width with a fixed viewBox, a chart grows with its box and its text with it. `fallback` until the box is measured (on the
 * server and in the first paint); never narrower than `min`.
 */
import { useEffect, useRef, useState } from "react";

export function useBoxWidth<T extends Element = HTMLDivElement>(fallback: number, min = 240) {
  const ref = useRef<T | null>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => {
      const w = Math.round(entry?.contentRect.width ?? 0);
      if (w > 0) setWidth(Math.max(min, w));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [min]);
  return [ref, width] as const;
}
