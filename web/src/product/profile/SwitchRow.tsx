/**
 * A choice that is on or off (UX-515): the whole row answers the finger and is the switch itself (`role="switch"`), drawn as the
 * system's (sheet 3). One for the notices, the e-mails, the weekly summary and the usage statistics, which each drew their own.
 */
import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";

export function SwitchRow({
  on,
  busy = false,
  disabled = false,
  onToggle,
  title,
  help,
  testId,
}: {
  on: boolean;
  /** Saving this one. */
  busy?: boolean;
  /** Waits for another that is being saved. */
  disabled?: boolean;
  onToggle: () => void;
  title: ReactNode;
  help?: ReactNode;
  testId?: string | undefined;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      disabled={busy || disabled}
      onClick={onToggle}
      data-testid={testId}
      className="flex min-h-11 w-full items-center justify-between gap-4 rounded-md py-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
    >
      <span className="min-w-0 space-y-0.5">
        <span className="block text-sm font-medium">{title}</span>
        {help ? <span className="block text-xs text-muted-foreground">{help}</span> : null}
      </span>
      <span className="flex shrink-0 items-center gap-2">
        {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
        <span className="sr-only">
          {on ? t("profile.notifications.on") : t("profile.notifications.off")}
        </span>
        <span
          aria-hidden
          className={cn(
            "inline-flex h-7 w-[2.875rem] items-center rounded-full p-[3px] transition-colors",
            on ? "bg-primary" : "bg-border-strong",
          )}
        >
          <span
            className={cn(
              "block h-[1.375rem] w-[1.375rem] rounded-full transition-transform",
              on ? "translate-x-[1.125rem] bg-primary-foreground" : "bg-foreground-soft",
            )}
          />
        </span>
      </span>
    </button>
  );
}
