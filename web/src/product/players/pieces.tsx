/** The small pieces «Jugadores» shares (lámina J01; UX-373): a pill, a pill that opens the system's own list, a face and a way to a player. */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronDown } from "lucide-react";
import { PlayerPhoto } from "@/components/football/Logos";
import { cn } from "@/lib/utils";

const PILL =
  "relative inline-flex min-h-11 shrink-0 items-center gap-1 rounded-full border px-3.5 text-sm font-semibold transition-colors";
const pillColor = (on: boolean) =>
  on
    ? "border-primary/45 bg-primary-soft text-primary"
    : "border-border bg-card text-foreground hover:border-border-strong";

/** A choice that is on or off. */
export function Pill({
  on,
  onClick,
  children,
  testId,
}: {
  on: boolean;
  onClick: () => void;
  children: ReactNode;
  testId?: string;
}) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      data-testid={testId}
      className={cn(
        PILL,
        pillColor(on),
        "cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
      )}
    >
      {children}
    </button>
  );
}

interface Option {
  value: string;
  label: string;
}

const choice = (o: Option) => (
  <option key={o.value} value={o.value}>
    {o.label}
  </option>
);

/** A filter: the pill says what is chosen and, over it, the native list (a wheel on a phone). */
export function PillSelect({
  label,
  text,
  value,
  on,
  options,
  groups = [],
  onChange,
  testId,
  disabled = false,
  wide = false,
}: {
  /** What is being chosen, for a screen reader. */
  label: string;
  /** What the pill says: the choice, or the filter's name while nothing is chosen. */
  text: string;
  value: string;
  on: boolean;
  options: readonly Option[];
  /** The rest of a long list, each part under its name. */
  groups?: readonly { label: string; options: readonly Option[] }[];
  onChange: (value: string) => void;
  testId: string;
  disabled?: boolean;
  /** As wide as its box: in the sheet of the filters. */
  wide?: boolean;
}) {
  return (
    <span
      className={cn(
        PILL,
        pillColor(on),
        "pr-2.5 focus-within:ring-2 focus-within:ring-ring",
        // beside «Filtros» it gives its room before the page grows wider than a phone of 277 px
        wide ? "w-full justify-between" : "min-w-0 max-w-[17rem] shrink",
        disabled && "opacity-50",
      )}
    >
      <span aria-hidden className="truncate">
        {text}
      </span>
      <ChevronDown aria-hidden className="h-4 w-4 shrink-0" />
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        data-testid={testId}
        className="absolute inset-0 h-full w-full cursor-pointer appearance-none bg-card text-base text-foreground opacity-0 disabled:cursor-default"
      >
        {options.map(choice)}
        {groups.map((g) => (
          <optgroup key={g.label} label={g.label}>
            {g.options.map(choice)}
          </optgroup>
        ))}
      </select>
    </span>
  );
}

/** The provider's photo (decision of the owner of 21-dic; UX-342), his initials when there is none or it fails. */
export function Face({ name, photo }: { name: string; photo: string | null | undefined }) {
  return <PlayerPhoto src={photo ?? null} name={name} size={36} className="shrink-0" />;
}

/** The way to a player's page; plain text for one PrediGol does not know. */
export function PlayerLink({
  id,
  className,
  children,
}: {
  id: number | null;
  className?: string;
  children: ReactNode;
}) {
  if (id === null) return <span className={className}>{children}</span>;
  return (
    <Link
      to="/players/$playerId"
      params={{ playerId: String(id) }}
      className={cn(
        className,
        "hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
      )}
    >
      {children}
    </Link>
  );
}

/** A quiet green control at the end of a block («Lista completa», «Todos»). */
export const MORE =
  "inline-flex min-h-9 shrink-0 cursor-pointer items-center gap-0.5 rounded-md text-[0.8125rem] font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:min-h-11";
