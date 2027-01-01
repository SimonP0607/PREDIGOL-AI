/**
 * The two-column frame of the Match Center's Resumen and Análisis (plan maestro UX/UI 2026, sheets P09-P11; UX-275): two
 * columns at a desk and one on a phone, where each block takes the place its `order` gives it. The columns are `contents` on a
 * phone, so every block is a direct child of the flex column and sits where `order` says; flex columns at a desk, where the shorter of
 * the two goes along with the page (UX-598). With nothing for the side, one column everywhere.
 */
import type { ReactNode } from "react";
import { ALONGSIDE, tellsItsHeight } from "@/lib/alongside";
import { cn } from "@/lib/utils";

export interface OrderedBlock {
  key: string;
  node: ReactNode;
  /** Its place on a phone, where both columns read as one. */
  order: number;
}

const ORDER_CLASS = [
  "order-1",
  "order-2",
  "order-3",
  "order-4",
  "order-5",
  "order-6",
  "order-7",
  "order-8",
  "order-9",
  "order-10",
  "order-11",
  "order-12",
];

const COLUMN = `contents lg:@container lg:flex lg:min-w-0 lg:flex-col lg:gap-4 lg:*:order-none ${ALONGSIDE}`;

export function OrderedColumns({
  main,
  side,
  testId,
  holding = false,
}: {
  main: readonly OrderedBlock[];
  side: readonly OrderedBlock[];
  testId: string;
  /**
   * The block that opens the page on a phone is still loading and nobody knows how tall it is: the rest is there, not painted, until it
   * comes (UX-488). At a desk each column stands on its own.
   */
  holding?: boolean;
}) {
  const first = Math.min(...[...main, ...side].map((b) => b.order));
  const cell = (b: OrderedBlock) => (
    <div
      key={b.key}
      data-block={b.key}
      className={cn(
        // brought into sight from another tab (`goTo`), it stops under the page's own bars
        "min-w-0 scroll-mt-32 empty:hidden",
        ORDER_CLASS[b.order - 1],
        holding && b.order !== first && "max-lg:invisible",
      )}
    >
      {b.node}
    </div>
  );
  return (
    <div
      className={cn(
        "flex flex-col gap-4",
        side.length > 0 && "lg:grid lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] lg:items-start",
      )}
      data-testid={testId}
    >
      <div ref={tellsItsHeight} className={COLUMN}>
        {main.map(cell)}
      </div>
      {side.length > 0 ? (
        <aside ref={tellsItsHeight} className={COLUMN}>
          {side.map(cell)}
        </aside>
      ) : null}
    </div>
  );
}
