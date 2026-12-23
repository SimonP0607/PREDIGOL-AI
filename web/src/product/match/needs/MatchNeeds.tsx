/**
 * Where the match page tells what each side needs of the other matches (UX-409): the Resumen before the kick-off, in short, and Análisis,
 * whole. Almost no match has it - only a side's last one in its table with something open that others decide too -, so its code and its
 * words are asked for when the reading brings it.
 */
import { lazy, Suspense } from "react";
import { useReading } from "@/product/reading/useReading";
import { SkeletonBlock } from "@/product/shared/States";
import type { MatchCtx } from "../context";

const Whole = lazy(() => import("./Needs").then((m) => ({ default: m.NeedsBlock })));
const Lead = lazy(() => import("./Needs").then((m) => ({ default: m.NeedsLead })));

export function MatchNeeds({ ctx, lead = false }: { ctx: MatchCtx; lead?: boolean }) {
  const reading = useReading(ctx);
  const needs = reading.status === "success" ? reading.envelope.data?.combinations : null;
  if (!needs || !(needs.home ?? needs.away)) return null;
  return (
    <Suspense fallback={<SkeletonBlock className="h-48" />}>
      {lead ? <Lead needs={needs} onMore={() => ctx.goTo("analysis")} /> : <Whole needs={needs} />}
    </Suspense>
  );
}
