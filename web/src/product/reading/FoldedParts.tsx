/**
 * The whole analysis, folded by its parts (UX-623): what each one is about, how long it takes to read, and its text behind it. Some thousand
 * words were six or seven screens of a phone, and who came for one thing had to walk past all the others; the comparisons above
 * (`match/glance`) say in one look what most people come for. Every part stays in the page, closed: the browser's search finds it, and
 * «Leer todo» opens them all.
 */
import { useId, useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { secondsOf } from "@/product/match/glance/glanceModel";

export interface FoldedPart {
  key: string;
  testId: string;
  /** A side's crest, both, or an icon in its tile. */
  mark: ReactNode;
  title: string;
  words: number;
  children: ReactNode;
}

/** «30 s» under the minute, by tens; from there, whole minutes. */
function timeText(words: number): string {
  const s = secondsOf(words);
  return s < 55
    ? t("match.glance.sec", { count: Math.max(10, Math.round(s / 10) * 10) })
    : t("match.glance.min", { count: Math.round(s / 60) });
}

export function FoldedParts({ parts }: { parts: readonly FoldedPart[] }) {
  const titleId = useId();
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  if (parts.length === 0) return null;
  const all = parts.every((p) => open.has(p.key));
  const words = parts.reduce((n, p) => n + p.words, 0);
  const put = (key: string, on: boolean) =>
    setOpen((was) => {
      if (was.has(key) === on) return was;
      const next = new Set(was);
      if (on) next.add(key);
      else next.delete(key);
      return next;
    });
  return (
    <section aria-labelledby={titleId} data-testid="reading-folded">
      <div className="flex items-end justify-between gap-3">
        <div className="min-w-0">
          <h3 id={titleId} className="font-display text-base font-semibold leading-snug">
            {t("match.glance.whole")}
          </h3>
          <p className="text-caption text-muted-foreground">
            {t("match.glance.minutes", { count: Math.max(1, Math.round(secondsOf(words) / 60)) })}
          </p>
        </div>
        <button
          type="button"
          className="tap relative inline-flex min-h-8 shrink-0 items-center rounded-sm text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          onClick={() => setOpen(all ? new Set() : new Set(parts.map((p) => p.key)))}
          data-testid="reading-open-all"
        >
          {t(all ? "match.glance.closeAll" : "match.glance.openAll")}
        </button>
      </div>
      <ul className="mt-2 divide-y divide-border border-t border-border">
        {parts.map((p) => (
          <li key={p.key}>
            <details
              className="group"
              data-testid={p.testId}
              open={open.has(p.key)}
              onToggle={(e) => put(p.key, e.currentTarget.open)}
            >
              <summary className="flex min-h-14 cursor-pointer list-none items-center gap-3 rounded-md py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
                <span aria-hidden className="flex w-9 shrink-0 justify-center">
                  {p.mark}
                </span>
                <h4 className="min-w-0 flex-1 break-words text-sm font-semibold">{p.title}</h4>
                <span className="shrink-0 text-caption text-muted-foreground">
                  {timeText(p.words)}
                </span>
                <ChevronDown
                  aria-hidden
                  className={cn(
                    "h-4 w-4 shrink-0 text-muted-foreground transition-transform",
                    "group-open:rotate-180 motion-reduce:transition-none",
                  )}
                />
              </summary>
              <div className="space-y-3 pb-5 pt-1 sm:pl-12">{p.children}</div>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}
