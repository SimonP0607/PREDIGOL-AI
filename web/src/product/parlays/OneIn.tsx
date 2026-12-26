/**
 * How often all the selections of PrediGol's parlay come true together, by the bookmakers (`parlay-why-v2`, IA-290): the figure Intelligence
 * found closer to what happens than PrediGol's own. Its route also brings why each selection is there, which the card already says under
 * each one (IA-295); until UX-513 a block under the card said them all again. It is off or only the owner's at times: then no line.
 */
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { ParlayKind } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";

export function OneIn({ kind }: { kind: ParlayKind }) {
  const why = useQuery(live.parlayWhy(kind)).data?.data;
  if (!why || why.status !== "ok" || !why.one_in || why.one_in < 2) return null;
  return (
    <p className="text-caption text-muted-foreground" data-testid={`parlay-one-in-${kind}`}>
      {t("records.parlay.oneIn", { n: why.one_in })}
    </p>
  );
}
