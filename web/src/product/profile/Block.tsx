/**
 * The pieces of the profile (UX-515; sheets U01-U07). The index: who the account is, its membership and one list with the rest,
 * a row each with its title and the one line it says. Each opens on its own screen (/profile/privacy...), with the way back on a
 * phone and, at a desk, the list at its side. The old addresses (/profile#privacy, the e-mails' links, the guides') are sent to
 * the section's screen.
 */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card } from "@/product/shared/States";
import type { BlockKey } from "./centre";

export const FOCUS =
  "transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring";

/** The rows of the index: one card, a line between them. */
export function BlockList({ children }: { children: ReactNode }) {
  return (
    <Card as="div" className="divide-y divide-border overflow-hidden p-0">
      {children}
    </Card>
  );
}

/** A row of the index: the way into a section, with the line it says. */
export function BlockRow({
  id,
  icon,
  title,
  summary,
  alert = false,
  waiting = false,
}: {
  /** The section it opens; «help», the page of Ayuda. */
  id: BlockKey | "help";
  icon: ReactNode;
  title: string;
  /** The line it says (null while the summary loads or could not be read). */
  summary: string | null;
  /** The line asks for something (an e-mail that does not arrive, a text to accept). */
  alert?: boolean;
  /** The summary is still loading: the line keeps its place, so that no row moves when it comes (UX-488). */
  waiting?: boolean;
}) {
  const row = (
    <>
      <span aria-hidden className="mt-0.5 shrink-0 text-primary [&>svg]:h-5 [&>svg]:w-5">
        {icon}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-title">{title}</span>
        {summary ? (
          <span
            className={cn(
              "mt-0.5 block break-words text-xs font-normal",
              alert ? "text-warning" : "text-muted-foreground",
            )}
            data-testid={`profile-summary-${id}`}
          >
            {summary}
          </span>
        ) : waiting ? (
          <span aria-hidden className="mt-0.5 block text-xs">
            {"\u00a0"}
          </span>
        ) : null}
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 self-center text-subtle-foreground" />
    </>
  );
  const look = cn(
    "flex min-h-14 w-full items-start gap-3.5 px-4 py-3 text-left hover:bg-elevated/40",
    FOCUS,
  );
  return (
    <div id={id} className="scroll-mt-20" data-testid={`profile-block-${id}`} data-open="false">
      <h2 className="m-0" data-guide={`profile-${id}`}>
        {id === "help" ? (
          <Link to="/help" data-testid="profile-toggle-help" className={look}>
            {row}
          </Link>
        ) : (
          <Link
            to="/profile/$section"
            params={{ section: id }}
            data-testid={`profile-toggle-${id}`}
            className={look}
          >
            {row}
          </Link>
        )}
      </h2>
    </div>
  );
}

/** The sections at the side of the one that is open: at a desk only, where the way back would be a second page for nothing. */
function SideList({
  open,
  sections,
}: {
  open: BlockKey;
  sections: ReadonlyArray<{ key: BlockKey; icon: ReactNode; title: string }>;
}) {
  return (
    <nav
      aria-label={t("profile.title")}
      className="sticky top-20 hidden w-60 shrink-0 self-start lg:block"
      data-testid="profile-side"
    >
      <p className="px-3 pb-2 text-label text-subtle-foreground">{t("profile.title")}</p>
      <ul className="space-y-0.5">
        {sections.map((s) => (
          <li key={s.key}>
            <Link
              to="/profile/$section"
              params={{ section: s.key }}
              aria-current={s.key === open ? "page" : undefined}
              className={cn(
                "flex min-h-10 items-center gap-2.5 rounded-control px-3 py-1.5 text-sm font-medium",
                FOCUS,
                s.key === open
                  ? "bg-elevated text-foreground"
                  : "text-muted-foreground hover:bg-elevated/50 hover:text-foreground",
              )}
            >
              <span
                aria-hidden
                className={cn(
                  "shrink-0 [&>svg]:h-[1.125rem] [&>svg]:w-[1.125rem]",
                  s.key === open && "text-primary",
                )}
              >
                {s.icon}
              </span>
              {s.title}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** A section on its own screen: the way back to the index, its title and its cards. */
export function SectionScreen({
  id,
  title,
  lead,
  sections,
  children,
}: {
  id: BlockKey;
  title: string;
  /** One sentence under the title, when the title does not say enough. */
  lead?: string | undefined;
  sections: ReadonlyArray<{ key: BlockKey; icon: ReactNode; title: string }>;
  children: ReactNode;
}) {
  return (
    <div
      className="mx-auto flex max-w-3xl gap-10 lg:max-w-5xl"
      data-testid="profile-section"
      data-section={id}
    >
      <SideList open={id} sections={sections} />
      <div className="min-w-0 max-w-3xl flex-1 space-y-3">
        <Link
          to="/profile"
          data-testid="profile-back"
          className="tap-y relative inline-flex items-center gap-1 text-sm font-medium text-muted-foreground hover:text-foreground lg:hidden"
        >
          <ChevronLeft aria-hidden className="h-4 w-4" />
          {t("profile.title")}
        </Link>
        <section id={id} data-testid={`profile-block-${id}`} data-open="true">
          <h1 className="text-heading" data-guide={`profile-${id}`}>
            {title}
          </h1>
          {lead ? <p className="mt-1 max-w-prose text-sm text-muted-foreground">{lead}</p> : null}
          <div className="mt-4 space-y-5" data-testid={`profile-panel-${id}`}>
            {children}
          </div>
        </section>
      </div>
    </div>
  );
}

/** A part of a section: its name and a card with what it holds. ``id``: the place an address names (/profile#sessions). */
export function Group({
  id,
  title,
  note,
  aside,
  bare = false,
  className,
  testId,
  children,
}: {
  id?: string | undefined;
  title: string;
  /** One line under the name, before the card. */
  note?: ReactNode;
  /** At the end of the name's line: the one action of the part. */
  aside?: ReactNode;
  /** The part draws its own cards. */
  bare?: boolean;
  className?: string | undefined;
  testId?: string | undefined;
  children: ReactNode;
}) {
  return (
    <section id={id} className="scroll-mt-20 space-y-2" data-testid={testId}>
      <div className="flex min-h-7 items-center justify-between gap-3">
        <h2 className={SECTION_TITLE}>{title}</h2>
        {aside}
      </div>
      {note ? <p className="text-xs text-muted-foreground">{note}</p> : null}
      {bare ? (
        children
      ) : (
        <Card as="div" className={cn("space-y-3 p-4", className)}>
          {children}
        </Card>
      )}
    </section>
  );
}
