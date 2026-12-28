/**
 * The frame of the reader's charts, drawn by hand (UX-573): its axes, its grid, and what it says of the point under the finger, the mouse or
 * the arrows. The library that drew them was 98 KB, the largest piece a reader downloaded, for a few lines and bars; the console keeps it.
 *
 * It fills the box it is in and is measured there, so a letter is always 12 px. What it draws is said again in a table for a screen reader by
 * whoever uses it: the drawing itself is hidden from one.
 */
import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
  type RefObject,
} from "react";
import { cn } from "@/lib/utils";
import { besidePoint, type XTick } from "./geometry";

export interface Size {
  width: number;
  height: number;
}

/** The size of the box, followed while it is on the page; 0 until it is measured. */
export function useSize<T extends HTMLElement>(): [RefObject<T | null>, Size] {
  const ref = useRef<T>(null);
  const [size, setSize] = useState<Size>({ width: 0, height: 0 });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => {
      const next = { width: el.clientWidth, height: el.clientHeight };
      setSize((was) => (was.width === next.width && was.height === next.height ? was : next));
    };
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    return () => watch.disconnect();
  }, []);
  return [ref, size];
}

/** How far from a point of a cloud a finger still touches it. */
const REACH = 24;

export const GRID = "var(--color-border)";
export const AXIS = "var(--color-border-strong)";
const TICK = "var(--color-subtle-foreground)";
const LETTERS = { fontSize: 12, fill: TICK } as const;

export interface YAxis {
  domain: readonly [number, number];
  ticks: readonly number[];
  format: (v: number) => string;
  /** The room its numbers take. */
  width: number;
}

export interface Scale {
  x: (at: number) => number;
  y: (v: number) => number;
  left: number;
  right: number;
  top: number;
  bottom: number;
}

export interface Margin {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

/** The scale of a box, once it has a size. */
export function scaleOf(size: Size, y: YAxis, margin: Margin): Scale {
  const left = margin.left + y.width;
  const right = Math.max(left, size.width - margin.right);
  const bottom = Math.max(margin.top, size.height - margin.bottom);
  const [low, high] = y.domain;
  return {
    left,
    right,
    top: margin.top,
    bottom,
    x: (at) => left + at * (right - left),
    y: (v) => bottom - ((v - low) / (high - low || 1)) * (bottom - margin.top),
  };
}

export function Plot({
  y,
  xTicks,
  margin,
  verticals = false,
  spots,
  heights,
  tip,
  label,
  cursor = "line",
  className,
  children,
}: {
  y: YAxis;
  /** The names under it, for the width it has. */
  xTicks: (width: number) => readonly XTick[];
  /** `bottom` holds the names under it. */
  margin: Margin;
  /** Lines up from its names as well (a cloud of points). */
  verticals?: boolean;
  /** Where there is something to say, from 0 to 1, from left to right. */
  spots: readonly number[];
  /** The height of each, when two may share a place (a cloud of points): the finger finds the one it touches, and none far from all. */
  heights?: readonly number[] | undefined;
  /** What it says of the spot under the finger; none, nothing answers to it. */
  tip?: ((spot: number) => ReactNode) | undefined;
  /** Its name for the keyboard, which goes over it with the arrows; none, the keyboard does not stop here. */
  label?: string | undefined;
  /** What marks the spot: a line, the whole width of a bar, or nothing. */
  cursor?: "line" | "band" | "none";
  className?: string | undefined;
  children: (scale: Scale, spot: number | null) => ReactNode;
}) {
  const [box, size] = useSize<HTMLDivElement>();
  const [spot, setSpot] = useState<number | null>(null);
  const scale = scaleOf(size, y, margin);
  const drawn = size.width > 0 && size.height > 0;
  const said = tip && spot !== null && spots[spot] !== undefined ? spot : null;

  // a finger that lifts leaves what it asked for on the page, until it touches somewhere else
  const answering = said !== null;
  useEffect(() => {
    if (!answering) return;
    const elsewhere = (event: globalThis.PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) setSpot(null);
    };
    document.addEventListener("pointerdown", elsewhere);
    return () => document.removeEventListener("pointerdown", elsewhere);
  }, [answering, box]);

  function follow(event: PointerEvent<HTMLDivElement>) {
    if (!tip || spots.length === 0) return;
    const frame = event.currentTarget.getBoundingClientRect();
    const [x, y_] = [event.clientX - frame.left, event.clientY - frame.top];
    const far = spots.map((s, i) => {
      const v = heights?.[i];
      return Math.hypot(scale.x(s) - x, v === undefined ? 0 : scale.y(v) - y_);
    });
    const nearest = far.indexOf(Math.min(...far));
    setSpot(heights && far[nearest]! > REACH ? null : nearest);
  }
  function arrows(event: KeyboardEvent<HTMLDivElement>) {
    const last = spots.length - 1;
    const from = spot ?? last;
    const to = {
      ArrowLeft: Math.max(0, from - 1),
      ArrowRight: Math.min(last, from + 1),
      Home: 0,
      End: last,
      Escape: null,
    }[event.key];
    if (to === undefined || last < 0 || (to === null && spot === null)) return;
    event.preventDefault();
    setSpot(to);
  }
  const asked = tip && label;
  const half = spots.length > 1 ? (scale.x(spots[1]!) - scale.x(spots[0]!)) / 2 : 0;
  return (
    <div
      ref={box}
      className={cn(
        "relative h-full w-full touch-pan-y rounded-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
        className,
      )}
      {...(asked
        ? { tabIndex: 0, role: "img", "aria-label": label, onKeyDown: arrows }
        : { "aria-hidden": true })}
      onFocus={asked ? () => setSpot((was) => was ?? spots.length - 1) : undefined}
      onBlur={asked ? () => setSpot(null) : undefined}
      onPointerDown={follow}
      onPointerMove={follow}
      onPointerLeave={(event) => {
        if (event.pointerType === "mouse") setSpot(null);
      }}
      // the finger was going over the page, not asking
      onPointerCancel={() => setSpot(null)}
    >
      {drawn ? (
        <svg width={size.width} height={size.height} className="absolute inset-0 overflow-visible">
          {y.ticks.map((v) => (
            <g key={v}>
              <line
                x1={scale.left}
                x2={scale.right}
                y1={scale.y(v)}
                y2={scale.y(v)}
                stroke={GRID}
              />
              <text x={scale.left - 8} y={scale.y(v)} dy="0.32em" textAnchor="end" {...LETTERS}>
                {y.format(v)}
              </text>
            </g>
          ))}
          {xTicks(scale.right - scale.left).map((tick) => (
            <g key={`${tick.at}${tick.label}`}>
              {verticals ? (
                <line
                  x1={scale.x(tick.at)}
                  x2={scale.x(tick.at)}
                  y1={scale.top}
                  y2={scale.bottom}
                  stroke={GRID}
                />
              ) : null}
              <text
                x={scale.x(tick.at)}
                y={scale.bottom + 8}
                dy="0.71em"
                textAnchor={tick.anchor ?? "middle"}
                {...LETTERS}
              >
                {tick.label}
              </text>
            </g>
          ))}
          {said !== null && cursor === "band" ? (
            <rect
              x={scale.x(spots[said]!) - half}
              y={scale.top}
              width={half * 2}
              height={scale.bottom - scale.top}
              fill="var(--color-elevated)"
              opacity={0.4}
            />
          ) : null}
          {said !== null && cursor === "line" ? (
            <line
              x1={scale.x(spots[said]!)}
              x2={scale.x(spots[said]!)}
              y1={scale.top}
              y2={scale.bottom}
              stroke={AXIS}
            />
          ) : null}
          {children(scale, said)}
        </svg>
      ) : null}
      {drawn && said !== null ? (
        <Tip at={scale.x(spots[said]!)} width={size.width}>
          {tip!(said)}
        </Tip>
      ) : null}
    </div>
  );
}

/** What a chart says of a point: beside it, on the side with more room, and never out of the chart, however long it is. */
export function Tip({ at, width, children }: { at: number; width: number; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [own, setOwn] = useState(0);
  useLayoutEffect(() => setOwn(box.current?.offsetWidth ?? 0), [children]);
  return (
    <div
      ref={box}
      data-testid="chart-tip"
      className="pointer-events-none absolute top-1 z-10 w-max max-w-full rounded-lg border border-border-strong bg-card px-2.5 py-1.5 text-xs shadow-lg"
      style={{ left: besidePoint(at, width, own) }}
    >
      {children}
    </div>
  );
}

/** A figure of a tip with its name, and the mark of its line. */
export function TipRow({ color, name, value }: { color?: string; name: string; value: string }) {
  return (
    <p className="flex flex-wrap items-center gap-x-1.5">
      {color ? (
        <span aria-hidden className="h-0.5 w-2.5 rounded-full" style={{ background: color }} />
      ) : null}
      <span className="text-muted-foreground">{name}</span>
      <span className="numeric font-semibold text-foreground">{value}</span>
    </p>
  );
}
