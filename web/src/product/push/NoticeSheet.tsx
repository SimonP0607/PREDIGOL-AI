/** The frame of the sheets about the notices (UX-594): a title, a line under it, what scrolls and what stays at the foot. */
import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { InstallGuide } from "./InstallGuide";
import type { NoticeSave } from "./useNoticeSave";
import { placeOf, placeText, thisSystem } from "./words";

export function NoticeSheet({
  title,
  description,
  testId,
  footer = null,
  children,
}: {
  title: string;
  description: string;
  testId: string;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <SheetContent
      side="bottom"
      closeLabel={t("common.close")}
      data-testid={testId}
      className="mx-auto flex max-h-[88dvh] max-w-lg flex-col gap-0 p-0 pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)]"
    >
      <SheetHeader className="px-4 pb-1 pr-14 pt-4 text-left">
        <SheetTitle className="font-display text-base">{title}</SheetTitle>
        <SheetDescription className="text-caption">{description}</SheetDescription>
      </SheetHeader>
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-3">{children}</div>
      {footer ? (
        <div className="border-t border-border px-4 pb-[calc(0.75rem+env(safe-area-inset-bottom))] pt-3">
          {footer}
        </div>
      ) : null}
    </SheetContent>
  );
}

export function SaveButton({
  saving,
  onClick,
  testId,
  label,
  disabled = false,
}: {
  saving: NoticeSave;
  onClick: () => void;
  testId: string;
  /** What it says when nothing has to be turned on first. */
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled || saving.busy || (saving.turnsOn && saving.here === null)}
      data-testid={testId}
      className={cn(buttonVariants({ variant: "primary", block: true }), "min-h-11")}
    >
      {saving.busy ? <Loader2 aria-hidden className="animate-spin" /> : null}
      {saving.turnsOn ? t("push.bell.saveEnable") : label}
    </button>
  );
}

/** What is said of this device in a sheet: that it cannot receive (and what to do), that it will be asked, or that another one gets them. */
export function DeviceNote({ saving, testId }: { saving: NoticeSave; testId: string }) {
  if (saving.cannot) {
    return (
      <div className="space-y-2" data-testid={testId}>
        <p className="text-sm">
          {t(`push.profile.status.${saving.here}`, { place: placeText(placeOf(thisSystem())) })}
        </p>
        {saving.here === "needs_install" ? <InstallGuide platform="ios" /> : null}
      </div>
    );
  }
  if (saving.turnsOn) return <p className="text-sm">{t("push.bell.needsDevice")}</p>;
  return saving.here === "on" ? null : (
    <p className="text-caption text-muted-foreground">{t("push.bell.elsewhere")}</p>
  );
}

export function SheetNote({ text, testId }: { text: string | null; testId: string }) {
  return text ? (
    <p role="alert" className="text-sm text-negative" data-testid={testId}>
      {text}
    </p>
  ) : null;
}
