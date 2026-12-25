/** What the membership's screen is made of (sheet U07): a numbered step, a row of a label and its value, the way a payment is told. */
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card } from "@/product/shared/States";

/** A part of the screen: its title and what it holds. */
export function Part({
  title,
  children,
  testId,
}: {
  title: string;
  children: ReactNode;
  testId?: string;
}) {
  return (
    <section className="space-y-3" data-testid={testId}>
      <h2 className={SECTION_TITLE}>{title}</h2>
      {children}
    </section>
  );
}

/** A step of paying: its number, what to do, and what it takes. */
export function Step({
  n,
  title,
  children,
  testId,
}: {
  n: number;
  title: string;
  children: ReactNode;
  testId?: string;
}) {
  return (
    <Card as="div" className="space-y-3.5 p-4" data-testid={testId}>
      <h3 className="flex items-center gap-2.5 text-title">
        <span
          aria-hidden
          className="numeric inline-flex h-[1.625rem] w-[1.625rem] shrink-0 items-center justify-center rounded-full bg-primary-soft font-display text-[0.8125rem] font-extrabold text-primary"
        >
          {n}
        </span>
        <span className="min-w-0">{title}</span>
      </h3>
      {children}
    </Card>
  );
}

/** «Valor · 150.000 COP»: the label on the left, the value on the right; on its own line when the two do not fit. */
export function Row({
  label,
  children,
  className,
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-border py-2.5 text-sm first:border-t-0",
        className,
      )}
    >
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="ml-auto min-w-0 text-right">{children}</dd>
    </div>
  );
}
