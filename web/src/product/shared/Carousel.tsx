/**
 * A horizontal carousel of cards in a box of controlled height (UX-275, Match Center): one row of slides that scroll and
 * snap, never the page. Arrows at a desk, the finger on a tablet or a phone; the keyboard (← → Home End) when the strip has
 * the focus; «2 de 5» and a dot for each slide say where the reader is. It never advances by itself.
 *
 * How many slides are in view follows the width of the CONTAINER, not the screen's: one under 40 rem, two from there, three
 * from 64 rem - and never more places than slides: two share the row and one does not leave two thirds of it empty (UX-584). With all of
 * them in view there is nothing to slide, and the counter, the dots and the arrows are not drawn. The slides are the caller's cards; the
 * carousel adds nothing to them.
 *
 * The strip is `relative` (UX-278): an `overflow` box clips only the descendants it is the containing block of, so without
 * it the cards' absolutely placed parts (the probability bars, `sr-only` text) of the slides still to scroll to stuck out of
 * the strip and made the whole page scroll sideways on a phone (1403 px of document at 390).
 */
import { Children, useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { moveOfKey, targetSlide, visibleSlides, type CarouselMove } from "./carouselModel";

const DOTS_UP_TO = 8;

const HALF = "@[40rem]:basis-[calc((100%-0.75rem)/2)]";
/** A slide's width where several fit, by how many there are. */
const basisOf = (count: number): string =>
  count === 1
    ? "@[64rem]:max-w-[40rem]"
    : count === 2
      ? HALF
      : cn(HALF, "@[64rem]:basis-[calc((100%-1.5rem)/3)]");
/** Where every slide is in view. */
const allInView = (count: number): string | null =>
  count === 2 ? "@[40rem]:hidden" : count === 3 ? "@[64rem]:hidden" : null;

export function Carousel({
  label,
  slideLabel,
  children,
  className,
  single = false,
  stretch = false,
  onView,
}: {
  /** What the strip holds, for assistive technology and the counter: «Picks del partido». */
  label: string;
  /** «Pick 2 de 5»: each slide's name from its place and the total. */
  slideLabel: (place: number, total: number) => string;
  children: ReactNode;
  className?: string | undefined;
  /** One slide at a time whatever the width (second audit, the match's picks): arrows and dots move one by one. */
  single?: boolean;
  /** Every slide as tall as the tallest one (the Match Center's pick band, lámina P13): no card hangs short of its row. */
  stretch?: boolean;
  /** Told, from the real measure, which slides are in view: the first and the last (UX-431: the text under the band follows the card). */
  onView?: ((first: number, last: number) => void) | undefined;
}) {
  const slides = Children.toArray(children);
  const count = slides.length;
  const id = useId();
  const strip = useRef<HTMLDivElement>(null);
  const [view, setView] = useState({ first: 0, last: Math.min(count, 1) - 1 });
  const seen = useRef(onView);
  useEffect(() => {
    seen.current = onView;
  }, [onView]);

  const measure = useCallback(() => {
    const el = strip.current;
    const slide = el?.firstElementChild as HTMLElement | null;
    if (!el || !slide) return;
    const step = slide.offsetWidth + gapOf(el);
    const next = visibleSlides(el.scrollLeft, el.clientWidth, step, count);
    setView((v) => (v.first === next.first && v.last === next.last ? v : next));
    seen.current?.(next.first, next.last);
  }, [count]);

  useEffect(() => {
    measure();
    const el = strip.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [measure]);

  const goTo = (index: number) => {
    const el = strip.current;
    const slide = el?.children[index] as HTMLElement | undefined;
    if (!el || !slide) return;
    const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollTo({ left: slide.offsetLeft - el.offsetLeft, behavior: smooth ? "smooth" : "auto" });
  };
  const move = (m: CarouselMove) => {
    const to = targetSlide(view.first, m, count);
    if (to !== null) goTo(to);
  };

  if (count === 0) return null;
  const several = count > 1;
  const shown =
    view.last > view.first
      ? t("match.carousel.range", { from: view.first + 1, to: view.last + 1, total: count })
      : t("match.carousel.at", { place: view.first + 1, total: count });
  const canPrev = view.first > 0;
  const canNext = view.last < count - 1;
  const arrow = cn(
    single ? "inline-flex" : "hidden md:inline-flex",
    "h-9 w-9 shrink-0 pointer-coarse:h-11 pointer-coarse:w-11 items-center justify-center rounded-full border border-border-strong text-foreground transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-40",
  );

  return (
    <div className={cn("@container min-w-0 space-y-2", className)} data-testid="carousel">
      {several ? (
        <div
          className={cn(
            "flex items-center justify-between gap-3",
            single ? null : allInView(count),
          )}
        >
          <p
            className="numeric text-caption font-medium text-muted-foreground"
            aria-live="polite"
            data-testid="carousel-position"
          >
            {shown}
          </p>
          <div className="flex items-center gap-2">
            {count <= DOTS_UP_TO ? (
              <div className="flex items-center" data-testid="carousel-dots">
                {slides.map((_, i) => {
                  const inView = i >= view.first && i <= view.last;
                  return (
                    <button
                      key={i}
                      type="button"
                      onClick={() => goTo(i)}
                      aria-label={t("match.carousel.goTo", { place: i + 1 })}
                      aria-current={inView ? "true" : undefined}
                      className="tap-y relative flex h-6 w-6 items-center justify-center focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                    >
                      <span
                        aria-hidden
                        className={cn(
                          "h-1.5 rounded-full transition-all",
                          inView ? "w-3 bg-primary" : "w-1.5 bg-foreground/25",
                        )}
                      />
                    </button>
                  );
                })}
              </div>
            ) : null}
            <button
              type="button"
              className={arrow}
              disabled={!canPrev}
              onClick={() => move("prev")}
              aria-label={t("match.carousel.prev")}
              aria-controls={`${id}-strip`}
              data-testid="carousel-prev"
            >
              <ChevronLeft aria-hidden className="h-4 w-4" />
            </button>
            <button
              type="button"
              className={arrow}
              disabled={!canNext}
              onClick={() => move("next")}
              aria-label={t("match.carousel.next")}
              aria-controls={`${id}-strip`}
              data-testid="carousel-next"
            >
              <ChevronRight aria-hidden className="h-4 w-4" />
            </button>
          </div>
        </div>
      ) : null}
      <div
        ref={strip}
        id={`${id}-strip`}
        role="region"
        aria-roledescription={t("match.carousel.role")}
        aria-label={label}
        tabIndex={several ? 0 : -1}
        onScroll={measure}
        onKeyDown={(e) => {
          const m = moveOfKey(e.key);
          if (!m || !several) return;
          e.preventDefault();
          move(m);
        }}
        data-testid="carousel-strip"
        className={cn(
          "scroll-strip relative flex snap-x snap-mandatory gap-3 overflow-x-auto overscroll-x-contain rounded-xl pb-1 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
          stretch ? "items-stretch" : "items-start",
        )}
      >
        {slides.map((slide, i) => (
          <div
            key={i}
            role="group"
            aria-roledescription={t("match.carousel.slide")}
            aria-label={slideLabel(i + 1, count)}
            data-testid="carousel-slide"
            className={cn("min-w-0 shrink-0 basis-full snap-start", single ? null : basisOf(count))}
          >
            {slide}
          </div>
        ))}
      </div>
    </div>
  );
}

/** The gap between slides, as the browser computed it (the strip's `gap-3`). */
function gapOf(el: HTMLElement): number {
  const gap = parseFloat(getComputedStyle(el).columnGap);
  return Number.isFinite(gap) ? gap : 0;
}
