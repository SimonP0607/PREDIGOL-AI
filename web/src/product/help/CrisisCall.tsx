/**
 * What the help says to somebody who talks of hurting themselves, and where to call right now (UX-570): in its assistant and in its own
 * search (UX-596). The search of every page says the same words in its own dialog.
 */
import { Phone } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { t } from "./helpText";

export function CrisisCall({ testId, className }: { testId: string; className?: string }) {
  return (
    <>
      <p>{t("helpbook.assistant.crisis")}</p>
      <p className={cn("mt-3 flex flex-col gap-2", className)} data-testid={testId}>
        <a href="tel:106" className={buttonVariants({ variant: "primary" })}>
          <Phone aria-hidden className="h-4 w-4" />
          {t("helpbook.assistant.call106")}
        </a>
        <a href="tel:123" className={buttonVariants({ variant: "secondary" })}>
          <Phone aria-hidden className="h-4 w-4" />
          {t("helpbook.assistant.call123")}
        </a>
      </p>
    </>
  );
}
