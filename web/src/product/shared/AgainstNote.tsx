/** What goes against a pick, in its own box: a warning - unless it says that nothing was found, which is good news and not a risk (UX-595). */
import type { ReactNode } from "react";
import { CircleCheck, TriangleAlert } from "lucide-react";
import { cn } from "@/lib/utils";

export function AgainstNote({
  clear = false,
  testId,
  children,
}: {
  /** Its sentence says that nothing was found. */
  clear?: boolean;
  testId: string;
  children: ReactNode;
}) {
  const Icon = clear ? CircleCheck : TriangleAlert;
  return (
    <div
      className={cn(
        "flex items-start gap-3 rounded-xl border px-3.5 py-3",
        clear ? "border-border bg-elevated/50" : "border-warning/40 bg-warning-soft",
      )}
      data-testid={testId}
      data-clear={clear}
    >
      <Icon
        aria-hidden
        className={cn("mt-0.5 h-4 w-4 shrink-0", clear ? "text-muted-foreground" : "text-warning")}
      />
      <p className="min-w-0 break-words text-pretty text-sm leading-normal">{children}</p>
    </div>
  );
}
