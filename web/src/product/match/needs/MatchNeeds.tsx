/**
 * Where the match page tells what each side needs of the other matches (UX-409): the Resumen before the kick-off, in short, and Análisis,
 * whole. Almost no match has it - only a side's last one in its table with something open that others decide too -, so its code and its
 * words are asked for when the reading brings it.
 */
import { lazy, Suspense, useEffect, useRef, type ReactNode } from "react";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { prefersReducedMotion } from "@/product/shared/motion";
import { useReading } from "@/product/reading/useReading";
import { LoadingBlock } from "@/product/shared/States";
import type { MatchCtx } from "../context";

const Whole = lazy(() => import("./Needs").then((m) => ({ default: m.NeedsBlock })));
const Lead = lazy(() => import("./Needs").then((m) => ({ default: m.NeedsLead })));

/** The match whose «Ver las cuentas» was pressed, until its accounts are in view. */
let asked: string | null = null;

/**
 * The accounts, brought into view when the reader comes from «Ver las cuentas»: Análisis opens on the chronicle and, on a phone, they
 * are two screens below it (UX-420). The keyboard and the screen reader go on from there too.
 */
function Accounts({ fixtureId, children }: { fixtureId: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (asked !== fixtureId) return;
    // two frames on: the first is the section's own, which puts its top in view (useMatchTab)
    let frame = requestAnimationFrame(() => {
      frame = requestAnimationFrame(() => {
        asked = null;
        ref.current?.focus({ preventScroll: true });
        ref.current?.scrollIntoView({
          block: "start",
          behavior: prefersReducedMotion() ? "auto" : "smooth",
        });
      });
    });
    return () => cancelAnimationFrame(frame);
  }, [fixtureId]);
  return (
    <div ref={ref} tabIndex={-1} className="scroll-mt-28 focus:outline-none">
      {children}
    </div>
  );
}

export function MatchNeeds({ ctx, lead = false }: { ctx: MatchCtx; lead?: boolean }) {
  const noPrices = useNoPrices();
  const reading = useReading(ctx);
  const needs = reading.status === "success" ? reading.envelope.data?.combinations : null;
  if (!needs || !(needs.home ?? needs.away)) return null;
  return (
    <Suspense fallback={<LoadingBlock className="h-48" />}>
      {lead ? (
        <Lead
          needs={needs}
          onMore={
            noPrices
              ? undefined
              : () => {
                  asked = ctx.fixtureId;
                  ctx.goTo("analysis");
                }
          }
        />
      ) : (
        <Accounts fixtureId={ctx.fixtureId}>
          <Whole needs={needs} />
        </Accounts>
      )}
    </Suspense>
  );
}
