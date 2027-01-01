/** «Copiar» under a parlay PrediGol recorded (sheet L01): its legs and combined price as text. Nothing is sent anywhere. */
import { Copy } from "lucide-react";
import { toast } from "@/lib/toast";
import type { ParlayRecord, RecordKind } from "@/lib/api/v1/types_records";
import { parlayCopyText } from "./copyText";
import { t } from "./moreText";

export function CopyParlayButton({
  parlay,
  kind,
}: {
  parlay: ParlayRecord | null;
  kind: RecordKind;
}) {
  if (!parlay || parlay.legs.length === 0) return null;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(parlayCopyText(parlay, kind));
      toast.success(t("parlaysmore.copy.done"));
    } catch {
      toast.error(t("parlaysmore.copy.failed"));
    }
  };
  return (
    <button
      type="button"
      onClick={() => void copy()}
      aria-label={t("parlaysmore.copy.aria")}
      data-testid="parlay-copy"
      className="inline-flex min-h-11 shrink-0 items-center justify-center gap-1.5 rounded-full border border-border-strong px-4 text-sm font-semibold text-foreground transition-colors hover:bg-elevated focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
    >
      <Copy aria-hidden className="h-4 w-4" />
      {t("parlaysmore.copy.button")}
    </button>
  );
}
