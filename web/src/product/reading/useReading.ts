/** The structured reading of a match, loaded for the signed-in view (a reader's, or the Admin Console's preview). */
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { useNoPrices, usePreviewParam } from "@/lib/auth/AuthProvider";
import type { Envelope } from "@/lib/api/v1/types";
import type { MatchReading } from "@/lib/api/v1/types_reading";
import type { MatchCtx } from "@/product/match/context";
import { footballOnly } from "./footballOnly";
import { inItsCountry, withNoForecast } from "./text";

export type ReadingLoad =
  | { status: "pending" }
  | { status: "error"; error: unknown; retry?: () => void }
  | { status: "success"; envelope: Envelope<MatchReading | null> };

/**
 * The reading of the page's match. Its opening fact names the competition as the provider does; the page knows the competition's
 * country, and with it the fact is written with the name the header shows (UX-399: «Copa del Emir», not «Emir Cup»). In «solo
 * fútbol» it comes without what is a price or a pick, wherever it is shown (UX-456).
 */
export function useReading(
  ctx: Pick<MatchCtx, "fixtureId"> & { match?: Pick<MatchCtx["match"], "competition"> },
): ReadingLoad {
  const preview = usePreviewParam();
  const q = useQuery(live.matchReading(ctx.fixtureId, preview));
  const country = ctx.match?.competition.country ?? null;
  const noPrices = useNoPrices();
  const envelope = useMemo(() => {
    const got = q.data;
    if (!got || !got.data) return got;
    const named = withNoForecast(inItsCountry(got.data, country));
    const data = noPrices ? footballOnly(named) : named;
    return data === got.data ? got : { ...got, data };
  }, [q.data, country, noPrices]);
  if (q.isPending) return { status: "pending" };
  if (q.isError) return { status: "error", error: q.error, retry: () => void q.refetch() };
  return { status: "success", envelope: envelope ?? q.data };
}

/** Does the match have its chronicle written? Asked for only when something hangs on it (UX-459); undefined until it is known. */
export function useHasChronicle(fixtureId: string, ask: boolean): boolean | undefined {
  const preview = usePreviewParam();
  const q = useQuery({ ...live.matchReading(fixtureId, preview), enabled: ask });
  if (!ask) return false;
  return q.isLoading ? undefined : Boolean(q.data?.data?.narrative);
}
