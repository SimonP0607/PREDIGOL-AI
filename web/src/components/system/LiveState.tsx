/**
 * Rendering the four honest statuses, API errors, and nulls.
 *
 * A null is never shown as 0 and never as a bare dash: it is a dash with the
 * reason in its tooltip, taken from the API.
 */
import { AlertTriangle, CircleSlash, Hourglass, Inbox, WifiOff } from "lucide-react";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { useTapTooltip } from "./tapTooltip";
import { EMPTY } from "@/lib/format";
import { LiveApiError } from "@/lib/api/v1/client";
import type { DataStatus, Section } from "@/lib/api/v1/types";
import { t } from "@/lib/i18n";
import { sectionCodeText, spokenReason } from "./sectionCode";

const STATUS: Record<Exclude<DataStatus, "ok">, { title: () => string; Icon: typeof Inbox }> = {
  empty: { title: () => t("admin.state.empty"), Icon: Inbox },
  insufficient_data: { title: () => t("admin.state.insufficient"), Icon: Hourglass },
  not_available: { title: () => t("admin.state.notAvailable"), Icon: CircleSlash },
};

export function StatusNotice({
  status,
  reason,
  reasonEs,
  code,
  compact = false,
  className,
}: {
  status: DataStatus;
  reason: string | null;
  /** The reason in Spanish, as the API says it (IA-594). */
  reasonEs?: string | null | undefined;
  /** The section's code: said in the reader's language when known, else the reason as the API gave it. */
  code?: string | null | undefined;
  compact?: boolean | undefined;
  className?: string | undefined;
}) {
  if (status === "ok") return null;
  const { title: titleOf, Icon } = STATUS[status];
  const title = titleOf();
  const said = sectionCodeText(code) ?? spokenReason(reason, reasonEs);
  return (
    <div
      data-status={status}
      className={cn(
        "flex items-start gap-2.5 text-xs text-muted-foreground",
        compact ? "px-0 py-1" : "justify-center px-6 py-10 text-center flex-col items-center",
        className,
      )}
    >
      <Icon
        aria-hidden
        className={cn(
          "shrink-0 text-subtle-foreground",
          compact ? "mt-0.5 h-3.5 w-3.5" : "h-5 w-5",
        )}
      />
      <div>
        {!compact ? <div className="text-title text-foreground">{title}</div> : null}
        {said || compact ? (
          <p
            className={cn(compact ? "" : "mt-1 max-w-md")}
            data-code={code ?? undefined}
            title={said ? undefined : (reason ?? undefined)}
          >
            {said ?? title}
          </p>
        ) : null}
      </div>
    </div>
  );
}

/** Renders a Section: its data when ok, its reason otherwise. */
export function SectionView<T>({
  section,
  children,
  compact,
}: {
  section: Section<T>;
  children: (data: T) => React.ReactNode;
  compact?: boolean | undefined;
}) {
  if (section.status !== "ok") {
    return (
      <StatusNotice
        status={section.status}
        reason={section.reason}
        reasonEs={section.reason_es}
        code={section.code}
        compact={compact}
      />
    );
  }
  return <>{children(section.data)}</>;
}

export function ApiErrorNotice({
  error,
  className,
  onRetry,
  retrying = false,
}: {
  error: unknown;
  className?: string;
  /** A «Reintentar» button that asks the same question again (AP-A02): each section fails and retries on its own. */
  onRetry?: (() => void) | undefined;
  retrying?: boolean;
}) {
  const e = error instanceof LiveApiError ? error : null;
  const unreachable = e?.code === "unreachable";
  const Icon = unreachable ? WifiOff : AlertTriangle;
  return (
    <div
      role="alert"
      className={cn(
        "flex items-start gap-2.5 rounded-md border border-negative/30 bg-negative-soft px-3 py-2.5 text-xs",
        className,
      )}
    >
      <Icon aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0 text-negative" />
      <div className="text-foreground/85">
        <div className="font-medium text-foreground">
          {unreachable ? t("admin.state.apiUnreachable") : t("admin.state.apiError")}
        </div>
        <p className="mt-0.5">
          {e ? e.message : t("admin.state.unexpected")}
          {e?.requestId ? (
            <span className="numeric"> · {t("admin.state.request", { id: e.requestId })}</span>
          ) : null}
        </p>
        {e ? (
          <p className="numeric mt-0.5 text-muted-foreground" data-testid="api-error-code">
            {t("admin.state.code", { code: e.code, status: e.status })}
          </p>
        ) : null}
        {unreachable ? (
          <p className="mt-1 text-muted-foreground">{t("admin.state.downNote")}</p>
        ) : null}
        {onRetry ? (
          <button
            type="button"
            onClick={onRetry}
            disabled={retrying}
            data-testid="api-error-retry"
            className="mt-2 inline-flex min-h-8 pointer-coarse:min-h-11 items-center rounded-md border border-border-strong px-3 text-xs font-medium text-foreground hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
          >
            {retrying ? t("admin.state.retrying") : t("admin.state.retry")}
          </button>
        ) : null}
      </div>
    </div>
  );
}

/**
 * A section whose data has not arrived: its own skeleton while the question is on its way, and - if the question
 * failed - its own error with the code and a «Reintentar» (AP-A02). Never a skeleton that waits forever.
 */
export function FailedOrSkeleton({
  isError,
  error,
  onRetry,
  retrying,
  skeleton,
}: {
  isError: boolean;
  error: unknown;
  onRetry: () => void;
  retrying: boolean;
  skeleton: React.ReactNode;
}) {
  if (!isError) return <>{skeleton}</>;
  return (
    <div className="p-4" data-testid="section-failed">
      <ApiErrorNotice error={error} onRetry={onRetry} retrying={retrying} />
    </div>
  );
}

/** A value that may legitimately be absent. Absent shows "—" with the reason on hover. */
export function Nullable({
  value,
  reason,
  className,
}: {
  value: React.ReactNode | null | undefined;
  reason?: string | null;
  className?: string;
}) {
  if (value !== null && value !== undefined && value !== "") {
    return <span className={className}>{value}</span>;
  }
  if (!reason) return <span className={cn("text-subtle-foreground", className)}>{EMPTY}</span>;
  return <NoValue reason={reason} className={className} />;
}

/** "—" whose reason a tap shows on a touch screen as a hover does with a mouse. */
function NoValue({ reason, className }: { reason: string; className?: string | undefined }) {
  const tap = useTapTooltip();
  return (
    <TooltipProvider delayDuration={120}>
      <Tooltip {...tap.root}>
        <TooltipTrigger asChild>
          <button
            type="button"
            {...tap.trigger}
            aria-label={t("admin.state.noValue", { reason })}
            className={cn(
              "tap relative cursor-help text-subtle-foreground underline decoration-dotted underline-offset-2 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:px-2",
              className,
            )}
          >
            {EMPTY}
          </button>
        </TooltipTrigger>
        <TooltipContent className="max-w-xs text-xs leading-relaxed">{reason}</TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}
