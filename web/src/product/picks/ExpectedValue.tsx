/** «Valor esperado al elegirlo: +14,8 %», with what that is one tap away (UX-510): it left the cards, where nobody read «VE». */
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import type { PickExplanation } from "@/lib/api/v1/types_explanation";
import { t } from "@/lib/i18n";
import { fmtSignedPct } from "@/lib/i18n/format";
import { chosenEv } from "./explanation";

export function ExpectedValue({ e }: { e: PickExplanation }) {
  const ev = chosenEv(e);
  if (ev === null) return null;
  return (
    <p className="text-sm text-muted-foreground" data-testid="why-ev">
      <GlossaryTerm term="expectedValue">{t("picks.why.market.ev")}</GlossaryTerm>
      {": "}
      <b className="numeric font-semibold text-foreground">{fmtSignedPct(ev)}</b>
    </p>
  );
}
