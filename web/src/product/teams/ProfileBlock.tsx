/** A titled block of a player's page, with what qualifies it on the right. */
import type { ReactNode } from "react";
import { Card } from "@/product/shared/States";

export function Block({
  title,
  children,
  testId,
  aside,
}: {
  title: string;
  children: ReactNode;
  testId?: string;
  aside?: ReactNode;
}) {
  return (
    <Card className="min-w-0 space-y-3 p-4 sm:p-5" data-testid={testId}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-subheading">{title}</h2>
        {aside}
      </div>
      {children}
    </Card>
  );
}
