/** A line of «Más para hoy» (UX-583): the shield or the sign of its module, what it says today, and the whole line leads to it. */
import type { ReactNode } from "react";
import { Link, type LinkProps } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";

export function HomeLine({
  to,
  params,
  lead,
  title,
  sub,
  testId,
}: {
  to: NonNullable<LinkProps["to"]>;
  params?: Record<string, string>;
  lead: ReactNode;
  title: string;
  sub: string;
  testId: string;
}) {
  return (
    <li className="min-w-0 bg-card" data-testid={testId}>
      <Link
        to={to}
        params={(params ?? {}) as never}
        className="flex h-full min-h-16 items-center gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <span className="grid h-10 w-10 shrink-0 place-items-center">{lead}</span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug">{title}</span>
          <span className="block text-caption text-muted-foreground">{sub}</span>
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-primary" />
      </Link>
    </li>
  );
}
