import { cn } from "@/lib/utils";

/** The letter a name starts with, in a tile: never a logo. */
export function Initial({ name, className }: { name: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-elevated font-display text-xs font-bold text-foreground-soft",
        className,
      )}
    >
      {(name.trim()[0] ?? "·").toUpperCase()}
    </span>
  );
}
