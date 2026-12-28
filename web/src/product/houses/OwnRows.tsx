/**
 * «Las tuyas» in a table of houses (UX-568; «Comparar casas» of Cuotas and of a match's Mercados): the reader's houses and markets first, on
 * green and with a star, in their order; under them the rest, «Las demás», as always. Among theirs the best price of each column is in green:
 * the mark of the best of all stays where it was.
 */
import type { ReactNode } from "react";
import { Star } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "./housesText";

/** The ground of the reader's rows: opaque, a column that stays put slides over the others; on it, the quietest grey is one step stronger. */
export const OWN_GROUND =
  "bg-[color-mix(in_oklch,var(--color-primary)_9%,var(--color-card))] [&_.text-subtle-foreground]:text-muted-foreground";

/** The heading of a group, on a line of its own. */
export function GroupHeading({
  columns,
  className,
  children,
}: {
  columns: number;
  /** The classes of the name's cell of the table. */
  className: string;
  children: ReactNode;
}) {
  return (
    <tr>
      <th
        scope="rowgroup"
        colSpan={columns}
        className={cn(className, "max-w-none pb-1 pt-2 text-caption text-muted-foreground")}
      >
        {children}
      </th>
    </tr>
  );
}

/** The name of one of theirs, with its star; `kind`, what it is when it is not a house. */
export function OwnName({ name, kind = null }: { name: string; kind?: string | null }) {
  return (
    <span className="flex items-start gap-1 sm:gap-1.5">
      <Star
        aria-hidden
        className="mt-[0.1875rem] h-2.5 w-2.5 shrink-0 fill-current text-gold-strong sm:h-3 sm:w-3"
      />
      <span className="min-w-0">
        {name}
        {kind ? (
          <span className="block max-w-[5.5rem] whitespace-normal text-micro font-normal leading-tight text-muted-foreground sm:max-w-none">
            {kind}
          </span>
        ) : null}
      </span>
    </span>
  );
}

/** What the ring and the green of a price say, for who does not see them. */
export function TopMark({ best, top }: { best: boolean; top: boolean }) {
  if (!best && !top) return null;
  return <span className="sr-only"> {t(best ? "mybooks.mark.best" : "mybooks.mark.yours")}</span>;
}

/** The heading of theirs and, when none of them has the line, that they do not. */
export function OwnHeading({
  columns,
  className,
  none,
}: {
  columns: number;
  className: string;
  none: boolean;
}) {
  return (
    <>
      <GroupHeading columns={columns} className={className}>
        {t("mybooks.group.yours")}
      </GroupHeading>
      {none ? (
        <tr data-testid="own-none">
          <td colSpan={columns} className="px-2 pb-2 pt-0.5 text-small text-foreground-soft">
            {t("mybooks.group.yoursNone")}
          </td>
        </tr>
      ) : null}
    </>
  );
}

export const restHeading = (): string => t("mybooks.group.rest");
