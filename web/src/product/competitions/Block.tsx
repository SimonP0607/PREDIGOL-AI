/** A block of a competition's page: a card with its title. */
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { Card } from "@/product/shared/States";

export function Block({
  title,
  icon,
  children,
  className,
  testId,
}: {
  title: string;
  icon?: ReactNode;
  children: ReactNode;
  className?: string | undefined;
  testId?: string;
}) {
  return (
    <Card className={cn("min-w-0 space-y-3 p-4 sm:p-5", className)} data-testid={testId}>
      <h2 className="flex items-center gap-2 text-subheading">
        {icon ? <span className="text-subtle-foreground">{icon}</span> : null}
        {title}
      </h2>
      {children}
    </Card>
  );
}
