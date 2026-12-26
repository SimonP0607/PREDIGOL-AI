/** A named control in one of Picks' filter sheets: a row of chips under its name, or a competition to choose from a list. */
import { useId, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import type { CompetitionBadge } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { competitionLabel } from "@/product/matches/country";

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <span aria-hidden className="text-label text-subtle-foreground">
        {label}
      </span>
      {children}
    </div>
  );
}

export function CompetitionSelect({
  value,
  competitions,
  onChange,
  testId,
}: {
  value: { id: number; name: string } | null;
  competitions: readonly CompetitionBadge[];
  onChange: (next: { id: number; name: string } | null) => void;
  testId: string;
}) {
  const id = useId();
  const options = competitions.map((c) => ({ id: c.id, name: competitionLabel(c) }));
  // A choice the current window no longer has stays listed, so the select never lies.
  if (value && !options.some((c) => c.id === value.id)) options.unshift(value);
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <label htmlFor={id} className="text-label text-subtle-foreground">
        {t("picks.filters.competition")}
      </label>
      <div className="relative">
        <select
          id={id}
          value={value ? String(value.id) : ""}
          onChange={(e) => {
            const chosen = Number(e.target.value);
            onChange(options.find((c) => c.id === chosen) ?? null);
          }}
          data-testid={testId}
          className="h-10 w-full appearance-none truncate rounded-lg border border-border bg-background pl-3 pr-9 text-base text-foreground transition-colors hover:border-border-strong focus:border-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:text-sm pointer-coarse:h-11"
        >
          <option value="">{t("picks.filters.allCompetitions")}</option>
          {options.map((c) => (
            <option key={c.id} value={String(c.id)}>
              {c.name}
            </option>
          ))}
        </select>
        <ChevronDown
          aria-hidden
          className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
        />
      </div>
    </div>
  );
}
