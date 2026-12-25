/**
 * A row of chips that shows one section at a time: the front page of Noticias and a match's Noticias tab (UX-496). Apart from
 * the front's pieces, so that the match does not bring the front page's words and drawings with it.
 */
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { cn } from "@/lib/utils";

export function SectionChips({
  options,
  value,
  onChange,
  label,
  testId = "news-sections",
}: {
  /** ``count`` is how many items the section has, said after its name. */
  options: ReadonlyArray<{ key: string; label: string; count?: number }>;
  value: string;
  onChange: (key: string) => void;
  label: string;
  testId?: string;
}) {
  return (
    <ScrollStrip
      role="radiogroup"
      aria-label={label}
      className="flex gap-2 py-1"
      data-testid={testId}
    >
      {options.map((o) => (
        <button
          key={o.key}
          type="button"
          role="radio"
          aria-checked={value === o.key}
          onClick={() => onChange(o.key)}
          data-testid={`news-section-${o.key}`}
          className={cn(
            "tap-y relative inline-flex h-10 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-4 text-[0.8125rem] font-semibold leading-none transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
            value === o.key
              ? "border-primary/40 bg-primary-soft text-primary"
              : "border-transparent bg-elevated text-foreground-soft hover:text-foreground",
          )}
        >
          {o.label}
          {o.count === undefined ? null : (
            <span className="numeric font-medium opacity-80">{o.count}</span>
          )}
        </button>
      ))}
    </ScrollStrip>
  );
}
