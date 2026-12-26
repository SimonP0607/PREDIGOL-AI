/**
 * «Del día | De varios días»: one of PrediGol's two parlays at a time, at every width (lámina L01). It is there only while both exist
 * (UX-513): a switch to an empty card was a tap for nothing.
 */
import { Segmented } from "@/components/ui/segmented";
import { t } from "@/lib/i18n";
import type { RecordKind } from "@/lib/api/v1/types_records";

const KINDS: readonly RecordKind[] = ["daily", "multiday"];

export function KindSwitch({
  active,
  onChange,
}: {
  active: RecordKind;
  onChange: (kind: RecordKind) => void;
}) {
  return (
    <Segmented<RecordKind>
      label={t("parlays.kindSwitch.label")}
      value={active}
      onChange={onChange}
      options={KINDS.map((kind) => ({ value: kind, label: t(`parlays.kindSwitch.${kind}`) }))}
      testId="parlay-kind"
      full
    />
  );
}
