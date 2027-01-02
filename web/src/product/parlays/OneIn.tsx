/**
 * How often all the selections of PrediGol's parlay come true together, by the bookmakers (`parlay-why-v2`, IA-290): the figure Intelligence
 * found closer to what happens than PrediGol's own. Its route also brings why each selection is there, which the card already says under
 * each one (IA-295); until UX-513 a block under the card said them all again. It is off or only the owner's at times: then no line.
 */
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { Dec } from "@/lib/api/v1/types";
import type { ParlayKind } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { toNumber } from "@/lib/i18n/format";

export function OneIn({ kind, market }: { kind: ParlayKind; market?: Dec | undefined }) {
  // a parlay of the readings brings the bookmakers' own figure (IA-726): nothing is asked for it
  const why = useQuery({ ...live.parlayWhy(kind), enabled: market === undefined }).data?.data;
  const known = toNumber(market);
  const n = known ? Math.round(1 / known) : why?.status === "ok" ? why.one_in : null;
  if (!n || n < 2) return null;
  return (
    <p className="text-caption text-muted-foreground" data-testid={`parlay-one-in-${kind}`}>
      {t("records.parlay.oneIn", { n })}
    </p>
  );
}
