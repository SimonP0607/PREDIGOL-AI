/**
 * The index of «Cómo le va a PrediGol» on a phone and a tablet (UX-253; decision C-05 of the canvas ↔ production matrix;
 * canvas sheet T08). The page stays one page. Below 1024 px, where it reads as one long column, a strip that stays under
 * the top bar names its parts in the order they are read: a tap jumps to that part, and the part being read is the one
 * marked. At a desk, where the page is two columns and half as long, nothing is drawn.
 *
 * Links only: it shows no figure, asks the API nothing and changes nothing about who sees the page.
 */
import { useEffect, useRef, useState } from "react";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { cn } from "@/lib/utils";
import { activePart, type IndexItem } from "./indexParts";
import { t } from "./indexText";

/**
 * How far under the strip a part's top may be and still be the one being read: more than the room a jump leaves
 * (`ANCHOR` in parts.tsx stops a part 12 px under the strip), so the part a tap leads to is the one marked.
 */
const READING_ROOM = 32;

export function SectionIndex({ items, testId }: { items: readonly IndexItem[]; testId: string }) {
  const nav = useRef<HTMLElement | null>(null);
  const [active, setActive] = useState<string | null>(items[0]?.id ?? null);
  const ids = items.map((item) => item.id).join(" ");

  useEffect(() => {
    const list = ids.split(" ").filter(Boolean);
    let frame = 0;
    const read = () => {
      frame = 0;
      const el = nav.current;
      // Not drawn at a desk (lg:hidden): nothing to mark, nothing to measure.
      if (!el || el.offsetParent === null) return;
      // Sideways on a phone the strip scrolls away with the page (short:static): the line is then the screen's top.
      const line = Math.max(el.getBoundingClientRect().bottom, 0) + READING_ROOM;
      const tops = list.flatMap((id) => {
        const part = document.getElementById(id);
        return part ? [[id, part.getBoundingClientRect().top] as const] : [];
      });
      setActive(activePart(tops, line));
    };
    const ask = () => {
      if (frame === 0) frame = requestAnimationFrame(read);
    };
    read();
    window.addEventListener("scroll", ask, { passive: true });
    window.addEventListener("resize", ask);
    return () => {
      window.removeEventListener("scroll", ask);
      window.removeEventListener("resize", ask);
      if (frame !== 0) cancelAnimationFrame(frame);
    };
  }, [ids]);

  // One part needs no index.
  if (items.length < 2) return null;
  return (
    <nav
      ref={nav}
      aria-label={t("transparencyindex.label")}
      data-testid={testId}
      className="top-sticky sticky z-20 -mx-4 bg-background/95 px-4 py-1 backdrop-blur short:static lg:hidden"
    >
      {/* py-1: the chips' 44 px reach (tap-y) stays inside the strip. ScrollStrip keeps the marked chip in view. */}
      <ScrollStrip className="flex gap-2 py-1">
        {items.map((item) => {
          const on = item.id === active;
          return (
            <a
              key={item.id}
              href={`#${item.id}`}
              aria-current={on ? "true" : undefined}
              className={cn(
                "tap-y relative inline-flex h-9 shrink-0 items-center whitespace-nowrap rounded-full border px-3.5 text-[0.8125rem] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                on
                  ? "border-primary/50 bg-primary/12 text-primary"
                  : "border-border bg-card text-muted-foreground hover:border-border-strong hover:text-foreground",
              )}
            >
              {item.label}
            </a>
          );
        })}
      </ScrollStrip>
    </nav>
  );
}
