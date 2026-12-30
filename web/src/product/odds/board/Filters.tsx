/**
 * «Filtros» of Cuotas (UX-514): a team or a league, the order of the list, the reader's own, where one bookmaker pays the most, and a range
 * of prices. Everything reads what is already on the page, so the list behind changes at once and «Ver N partidos» says how long it is.
 */
import { useEffect, useId, useState } from "react";
import { BookOpen } from "lucide-react";
import { t } from "../oddsText";
import { cn } from "@/lib/utils";
import { Segmented } from "@/components/ui/segmented";
import { FacetPicker, SearchBox } from "@/product/matches/Filters";
import { FilterSheet, SheetField } from "@/product/shared/FilterSheet";
import { activeFilters, NO_FILTERS, normalizeOdds, type OddsOrder, type OddsState } from "./state";

/** A price bound typed as text: it is read when it is left (or Enter), so the list does not change at every key. */
function OddsField({
  label,
  value,
  onCommit,
  testId,
}: {
  label: string;
  value: string | null;
  onCommit: (v: string | null) => void;
  testId: string;
}) {
  const id = useId();
  const [text, setText] = useState(value ?? "");
  useEffect(() => setText(value ?? ""), [value]);
  const commit = () => {
    const next = normalizeOdds(text);
    setText(next ?? "");
    if (next !== value) onCommit(next);
  };
  return (
    <label htmlFor={id} className="flex min-w-0 flex-1 items-center gap-2">
      <span className="shrink-0 text-small text-muted-foreground">{label}</span>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            commit();
          }
        }}
        placeholder="—"
        maxLength={7}
        data-testid={testId}
        className="numeric h-11 w-full min-w-0 rounded-lg border border-border bg-card px-3 text-base tabular-nums focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      />
    </label>
  );
}

export function OddsFilterSheet({
  state,
  draft,
  onDraft,
  onChange,
  onReset,
  bookmakers,
  follow,
  shown,
  search,
}: {
  state: OddsState;
  /** The search as it is typed. */
  draft: string;
  onDraft: (q: string) => void;
  onChange: (patch: Partial<OddsState>) => void;
  onReset: () => void;
  /** The ones that pay the most for something of what is on show; null: it is not asked («Las mías»). */
  bookmakers: ReadonlyArray<{ key: string; label: string }> | null;
  /** The reader's teams and leagues are known. */
  follow: boolean;
  /** How many matches are left; none while they load. */
  shown: number | null;
  /** The search lives here on a phone; on a wide screen it is on the page. */
  search: boolean;
}) {
  return (
    <FilterSheet
      testId="odds-filters"
      everywhere
      active={activeFilters(state)}
      onReset={onReset}
      showLabel={shown === null ? undefined : t("oddspage.filters.show", { count: shown })}
    >
      {search ? (
        <SheetField label={t("oddspage.filters.search")}>
          <SearchBox
            value={draft}
            onChange={onDraft}
            placeholder={t("oddspage.filters.example")}
            label={t("oddspage.filters.search")}
            testId="odds-search"
          />
        </SheetField>
      ) : null}
      <SheetField label={t("oddspage.filters.order")}>
        <div>
          <Segmented<OddsOrder>
            label={t("oddspage.filters.order")}
            value={state.order}
            onChange={(order) => onChange({ order })}
            testId="odds-order"
            size="lg"
            options={[
              { value: "league", label: t("oddspage.filters.byLeague") },
              { value: "time", label: t("oddspage.filters.byTime") },
            ]}
          />
        </div>
      </SheetField>
      {bookmakers ? (
        <SheetField label={t("oddspage.filters.bookmaker")}>
          <FacetPicker<string>
            label={t("oddspage.filters.bookmaker")}
            anyLabel={t("oddspage.filters.anyBookmaker")}
            emptyText={t("oddspage.filters.anyBookmaker")}
            value={state.bookmaker === null ? null : String(state.bookmaker)}
            options={bookmakers}
            onChange={(b) => onChange({ bookmaker: b === null ? null : Number(b) })}
            icon={<BookOpen />}
            testId="odds-bookmaker"
          />
        </SheetField>
      ) : null}
      <SheetField label={t("oddspage.filters.range")}>
        <div
          role="group"
          aria-label={t("oddspage.filters.range")}
          className="flex items-center gap-3"
        >
          <OddsField
            label={t("oddspage.filters.from")}
            value={state.oddsMin}
            onCommit={(oddsMin) => onChange({ oddsMin })}
            testId="odds-min"
          />
          <OddsField
            label={t("oddspage.filters.to")}
            value={state.oddsMax}
            onCommit={(oddsMax) => onChange({ oddsMax })}
            testId="odds-max"
          />
        </div>
      </SheetField>
      {follow ? (
        <button
          type="button"
          aria-pressed={state.mine}
          onClick={() => onChange({ mine: !state.mine })}
          data-testid="odds-mine"
          className={cn(
            "tap-y relative inline-flex min-h-10 items-center rounded-full border px-4 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            state.mine
              ? "border-primary/55 bg-primary-soft text-primary"
              : "border-border text-foreground-soft hover:border-border-strong hover:text-foreground",
          )}
        >
          {t("oddspage.filters.mine")}
        </button>
      ) : null}
    </FilterSheet>
  );
}

/** Every filter off: the day, the market and the order stay. */
export function withoutFilters(state: OddsState): OddsState {
  return { ...state, ...NO_FILTERS };
}
