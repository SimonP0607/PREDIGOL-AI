/**
 * The reader's own or everything, in Picks (plan UX, B2; section 38): two buttons with their counts - «Tus ligas · 12» and «Todas · 340»
 * (or «Sugeridas» while the reader chose none). The reader's own come first by default; everything else is one tap away and always
 * counted, so nothing is hidden without saying so. (In Partidos it is one more chip of the row of filters since UX-508.)
 */
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { Scope } from "./follow";

const BUTTON =
  "tap-y relative inline-flex min-h-9 items-center whitespace-nowrap rounded-full px-3 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:min-h-11";

export function ScopeSwitch({
  value,
  onChange,
  mine,
  all,
  suggested,
  testId,
}: {
  value: Scope;
  onChange: (next: Scope) => void;
  /** How many the reader's own are, and how many in all. */
  mine: number;
  all: number;
  suggested: boolean;
  testId: string;
}) {
  const option = (scope: Scope, label: string) => (
    <button
      type="button"
      aria-pressed={value === scope}
      onClick={() => onChange(scope)}
      data-testid={`${testId}-${scope}`}
      className={cn(
        BUTTON,
        value === scope
          ? "bg-primary text-primary-foreground"
          : "text-muted-foreground hover:bg-elevated hover:text-foreground",
      )}
    >
      {label}
    </button>
  );
  return (
    <div
      role="group"
      aria-label={t("picks.scope.label")}
      data-testid={testId}
      data-scope={value}
      className="inline-flex max-w-full shrink-0 items-center gap-0.5 rounded-full border border-border bg-card p-0.5"
    >
      {option("mine", t(suggested ? "picks.scope.suggested" : "picks.scope.mine", { count: mine }))}
      {option("all", t("picks.scope.all", { count: all }))}
    </div>
  );
}
