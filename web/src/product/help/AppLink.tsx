import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";

/** A link inside the app, its path and its anchor apart (the router wants them so). */
export function AppLink({
  to,
  children,
  className,
  onClick,
  testId,
}: {
  to: string;
  children: ReactNode;
  className?: string | undefined;
  onClick?: (() => void) | undefined;
  testId?: string;
}) {
  const [path, hash] = to.split("#");
  return (
    <Link
      to={(path || "/") as never}
      {...(hash ? { hash } : {})}
      className={className}
      onClick={onClick}
      data-testid={testId}
    >
      {children}
    </Link>
  );
}
