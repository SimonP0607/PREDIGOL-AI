import type { ResultStatus } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { RESULT_MARK } from "./marks";

/** How a selection ended, as a drawing with its word for who cannot see it; while it is open, its number. */
export function ResultMark({
  status,
  n,
  testId,
}: {
  status: ResultStatus;
  /** The number of a leg still to be decided. */
  n?: number | undefined;
  testId: string;
}) {
  const mark = RESULT_MARK[status];
  const Icon = mark?.icon;
  return (
    <span
      className={cn(
        "numeric mt-px flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-micro font-semibold",
        mark?.tone ?? "border border-border-strong text-muted-foreground",
      )}
      data-testid={testId}
      data-status={status}
    >
      {Icon ? (
        <>
          <Icon aria-hidden className="h-3.5 w-3.5" />
          <span className="sr-only">{t(`records.status.${status}`)}</span>
        </>
      ) : (
        n
      )}
    </span>
  );
}
