/** How each end of a selection is drawn: in Mis picks, and in «Avisos» (UX-517). */
import { Ban, Check, Undo2, X, type LucideIcon } from "lucide-react";
import type { ResultStatus } from "@/lib/api/v1/types_records";

export const RESULT_MARK: Partial<Record<ResultStatus, { icon: LucideIcon; tone: string }>> = {
  WIN: { icon: Check, tone: "bg-positive text-primary-foreground" },
  HALF_WIN: { icon: Check, tone: "text-positive ring-[1.5px] ring-inset ring-positive/60" },
  LOSS: { icon: X, tone: "bg-negative/[0.16] text-negative" },
  HALF_LOSS: { icon: X, tone: "text-negative ring-[1.5px] ring-inset ring-negative/50" },
  PUSH: { icon: Undo2, tone: "bg-info/15 text-info" },
  VOID: { icon: Ban, tone: "bg-foreground/[0.05] text-muted-foreground" },
};
