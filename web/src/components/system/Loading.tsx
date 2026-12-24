/**
 * What a part of a page shows while it loads: the silhouette of what comes and, past eight seconds, that it is taking longer than usual
 * (the system's sheet 9, «Estados de una pantalla»; UX-443). Of all that wait on a page, only the first one says it.
 */
import { useRef, type HTMLAttributes, type ReactNode } from "react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { useSlow } from "./slow";

/** Over the silhouette, near its top: nothing moves when it comes or goes. */
export function SlowNote({ className }: { className?: string | undefined }) {
  return (
    <span
      data-testid="slow-note"
      className={cn(
        "absolute left-1/2 z-10 w-max -translate-x-1/2 rounded-full border border-border bg-card px-3 py-1 text-center text-small text-foreground/80",
        className,
      )}
    >
      {t("common.slow")}
    </span>
  );
}

export function Loading({
  children,
  className,
  label,
  ...rest
}: HTMLAttributes<HTMLDivElement> & {
  children: ReactNode;
  /** What is loading, for a screen reader; «Cargando» when it is just the page. */
  label?: string | undefined;
}) {
  const part = useRef<HTMLDivElement>(null);
  const slow = useSlow(part);
  return (
    // a region marked busy is not read out: it stops being so when it has something to say
    <div
      ref={part}
      className={cn("relative isolate", className)}
      role="status"
      aria-busy={!slow}
      aria-label={label ?? t("common.loading")}
      {...rest}
    >
      {slow ? (
        <SlowNote className="top-[min(50%,6rem)] max-w-[calc(100%-1rem)] -translate-y-1/2" />
      ) : null}
      {children}
    </div>
  );
}
