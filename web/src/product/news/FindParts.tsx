/**
 * The pieces of Noticias' search and filters (maqueta 10): the order, the filters in force as chips, the filter sheet with its
 * counts, the result line, what to do when nothing is left and how to widen the dates. Presentation only: the filtering itself is
 * `find.ts`, over the news the feed already gave.
 */
import { ChevronDown, X } from "lucide-react";
import { fieldVariants } from "@/components/ui/field";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";
import type { NewsStatus } from "@/lib/api/v1/types_news";
import { type Entry } from "./front";
import {
  type AppliedChip,
  CATEGORIES,
  type Facets,
  type Find,
  LEVELS,
  RANGES,
  type Range,
  type Sort,
  WARNINGS,
  type Widen,
  appliedChips,
  cleared,
  sourcesOf,
  toggle,
  without,
} from "./find";
import { t } from "./frontText";
import { statusLabel } from "./news";

const SORTS: readonly Sort[] = ["recent", "relevant"];

/** «Reciente» / «Relevante». */
export function SortToggle({ value, onChange }: { value: Sort; onChange: (s: Sort) => void }) {
  return (
    <div
      role="radiogroup"
      aria-label={t("newsfront.find.sort.label")}
      data-testid="news-sort"
      className="inline-flex rounded-full border border-border bg-card p-0.5"
    >
      {SORTS.map((s) => (
        <button
          key={s}
          type="button"
          role="radio"
          aria-checked={value === s}
          onClick={() => onChange(s)}
          data-testid={`news-sort-${s}`}
          className={cn(
            "tap-y relative h-8 rounded-full px-4 text-[0.8125rem] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
            value === s
              ? "bg-primary-soft text-primary"
              : "text-foreground-soft hover:text-foreground",
          )}
        >
          {t(`newsfront.find.sort.${s}`)}
        </button>
      ))}
    </div>
  );
}

function chipName(c: AppliedChip): string {
  switch (c.key) {
    case "competition":
    case "team":
      return c.value;
    case "player":
      return t("newsfront.find.chip.player", { name: c.value });
    case "range":
      return t(`newsfront.find.chip.${c.value}`);
    case "category":
      return t(`newsfront.find.category.${c.value}`);
    case "level":
      return statusLabel(c.value);
  }
}

/** The filters in force, each with its «x» (and «Solo lo que sigo» when it is on). */
export function AppliedChips({
  find,
  mine,
  onChange,
  onMine,
}: {
  find: Find;
  mine: boolean;
  onChange: (f: Find) => void;
  onMine: (v: boolean) => void;
}) {
  const chips = appliedChips(find);
  if (chips.length === 0 && !mine) return null;
  const cls =
    "tap-y relative inline-flex h-8 items-center gap-1.5 rounded-full border border-primary/40 bg-primary-soft pl-3 pr-2 text-[0.8125rem] font-semibold text-primary hover:bg-primary-soft/80 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring";
  return (
    <ul className="scroll-strip -mx-1 flex gap-2 px-1 py-1" data-testid="news-applied">
      {mine ? (
        <li>
          <button
            type="button"
            onClick={() => onMine(false)}
            className={cls}
            aria-label={t("newsfront.find.chip.remove", { name: t("newsfront.find.chip.mine") })}
          >
            {t("newsfront.find.chip.mine")}
            <X aria-hidden className="h-3.5 w-3.5" />
          </button>
        </li>
      ) : null}
      {chips.map((c) => (
        <li key={`${c.key}:${c.value}`}>
          <button
            type="button"
            onClick={() => onChange(without(find, c))}
            className={cls}
            data-testid="news-applied-chip"
            aria-label={t("newsfront.find.chip.remove", { name: chipName(c) })}
          >
            {chipName(c)}
            <X aria-hidden className="h-3.5 w-3.5" />
          </button>
        </li>
      ))}
    </ul>
  );
}

/** The system's field; a list to pick from has the system's arrow, not the browser's. */
const FIELD = fieldVariants({ size: "sm" });

function Pick({ children, ...rest }: React.ComponentProps<"select">) {
  return (
    <span className="relative block">
      <select {...rest} className={cn(FIELD, "appearance-none truncate pr-9")}>
        {children}
      </select>
      <ChevronDown
        aria-hidden
        className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
      />
    </span>
  );
}

function Label({ id, children }: { id: string; children: React.ReactNode }) {
  return (
    <label htmlFor={id} className="mb-1.5 block text-caption font-semibold text-muted-foreground">
      {children}
    </label>
  );
}

function Check({
  checked,
  onChange,
  label,
  count,
  testId,
}: {
  checked: boolean;
  onChange: () => void;
  label: string;
  count: number;
  testId: string;
}) {
  return (
    <label className="flex min-h-11 cursor-pointer items-center gap-3 px-1">
      <input
        type="checkbox"
        checked={checked}
        onChange={onChange}
        data-testid={testId}
        className="h-4 w-4 shrink-0 accent-[var(--primary)]"
      />
      <span className="flex-1 text-sm">{label}</span>
      <span className="numeric text-sm text-muted-foreground">{count}</span>
    </label>
  );
}

/** The filter sheet (maqueta 10): competition, team, player, date, category, level and warnings, each count with the others applied. */
export function FilterSheet({
  find,
  facets,
  mine,
  shown,
  onChange,
  onMine,
  onClose,
}: {
  find: Find;
  facets: Facets;
  mine: boolean;
  /** How many stories the filters leave. */
  shown: number;
  onChange: (f: Find) => void;
  onMine: (v: boolean) => void;
  onClose: () => void;
}) {
  const set = (patch: Partial<Find>) => onChange({ ...find, ...patch });
  // the chosen value stays in the list even when the other filters leave it with none
  const competitions = facets.competitions.some((c) => c.name === find.competition)
    ? facets.competitions
    : find.competition
      ? [...facets.competitions, { name: find.competition, count: 0 }]
      : facets.competitions;
  const teams = facets.teams.some((c) => c.name === find.team)
    ? facets.teams
    : find.team
      ? [...facets.teams, { name: find.team, count: 0 }]
      : facets.teams;
  return (
    <section
      id="news-filters"
      aria-label={t("newsfront.find.sheet.title")}
      data-testid="news-filters"
      className="card-surface space-y-4 rounded-card p-4"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-subheading">{t("newsfront.find.sheet.title")}</h2>
        <button
          type="button"
          onClick={onClose}
          aria-label={t("newsfront.find.sheet.close")}
          className="tap relative inline-flex h-8 w-8 items-center justify-center rounded-full text-muted-foreground hover:text-foreground"
        >
          <X aria-hidden className="h-4 w-4" />
        </button>
      </div>

      <div>
        <Label id="news-f-competition">{t("newsfront.find.sheet.competition")}</Label>
        <Pick
          id="news-f-competition"
          value={find.competition ?? ""}
          onChange={(e) => set({ competition: e.target.value || null })}
          data-testid="news-f-competition"
        >
          <option value="">{t("newsfront.find.sheet.competitionAll")}</option>
          {competitions.map((c) => (
            <option key={c.name} value={c.name}>
              {c.name} ({c.count})
            </option>
          ))}
        </Pick>
      </div>

      <div>
        <Label id="news-f-team">{t("newsfront.find.sheet.team")}</Label>
        <Pick
          id="news-f-team"
          value={find.team ?? ""}
          onChange={(e) => set({ team: e.target.value || null })}
          data-testid="news-f-team"
        >
          <option value="">{t("newsfront.find.sheet.teamAll")}</option>
          {teams.map((c) => (
            <option key={c.name} value={c.name}>
              {c.name} ({c.count})
            </option>
          ))}
        </Pick>
      </div>

      <div>
        <Label id="news-f-player">{t("newsfront.find.sheet.player")}</Label>
        <input
          id="news-f-player"
          type="text"
          value={find.player}
          onChange={(e) => set({ player: e.target.value })}
          placeholder={t("newsfront.find.sheet.playerPlaceholder")}
          autoComplete="off"
          className={FIELD}
          data-testid="news-f-player"
        />
      </div>

      <div>
        <p className="mb-1.5 text-caption font-semibold text-muted-foreground">
          {t("newsfront.find.sheet.date")}
        </p>
        <div
          role="radiogroup"
          aria-label={t("newsfront.find.sheet.date")}
          className="grid grid-cols-4 rounded-full border border-border bg-card p-0.5"
        >
          {RANGES.map((r: Range) => (
            <button
              key={r}
              type="button"
              role="radio"
              aria-checked={find.range === r}
              onClick={() => set({ range: r })}
              data-testid={`news-f-range-${r}`}
              className={cn(
                "tap-y relative h-9 rounded-full text-[0.8125rem] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
                find.range === r
                  ? "bg-primary-soft text-primary"
                  : "text-foreground-soft hover:text-foreground",
              )}
            >
              {t(`newsfront.find.range.${r}`)}
            </button>
          ))}
        </div>
      </div>

      <div>
        <p className="mb-1.5 text-caption font-semibold text-muted-foreground">
          {t("newsfront.find.sheet.category")}
        </p>
        <div className="flex flex-wrap gap-2">
          {CATEGORIES.map((c) => {
            const on = find.categories.includes(c);
            return (
              <button
                key={c}
                type="button"
                aria-pressed={on}
                onClick={() => set({ categories: toggle(find.categories, c) })}
                data-testid={`news-f-category-${c}`}
                className={cn(
                  "tap-y relative inline-flex h-9 items-center gap-1.5 rounded-full border px-3.5 text-[0.8125rem] font-semibold focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
                  on
                    ? "border-primary/40 bg-primary-soft text-primary"
                    : "border-transparent bg-elevated text-foreground-soft hover:text-foreground",
                )}
              >
                {t(`newsfront.find.category.${c}`)}
                <span className="numeric text-xs opacity-80">{facets.categories[c]}</span>
              </button>
            );
          })}
        </div>
      </div>

      <fieldset>
        <legend className="mb-1 text-caption font-semibold text-muted-foreground">
          {t("newsfront.find.sheet.level")}
        </legend>
        {LEVELS.map((s: NewsStatus) => (
          <Check
            key={s}
            testId={`news-f-level-${s}`}
            checked={find.levels.includes(s)}
            onChange={() => set({ levels: toggle(find.levels, s) })}
            label={statusLabel(s)}
            count={facets.levels[s]}
          />
        ))}
      </fieldset>

      <fieldset>
        <legend className="mb-1 text-caption font-semibold text-muted-foreground">
          {t("newsfront.find.sheet.warnings")}
        </legend>
        {WARNINGS.map((s: NewsStatus) => (
          <Check
            key={s}
            testId={`news-f-level-${s}`}
            checked={find.levels.includes(s)}
            onChange={() => set({ levels: toggle(find.levels, s) })}
            label={statusLabel(s)}
            count={facets.levels[s]}
          />
        ))}
      </fieldset>

      <label className="flex min-h-11 items-center justify-between gap-4 px-1">
        <span className="text-sm font-medium">{t("newsfront.find.sheet.mine")}</span>
        <Switch checked={mine} onCheckedChange={onMine} data-testid="news-feed-mine" />
      </label>

      <div className="grid grid-cols-[1fr_2fr] gap-3">
        <button
          type="button"
          onClick={() => {
            onChange(cleared(find));
            onMine(false);
          }}
          data-testid="news-f-clear"
          className="tap-y relative h-11 rounded-control border border-border-strong text-sm font-semibold hover:bg-elevated/60"
        >
          {t("newsfront.find.sheet.clear")}
        </button>
        <button
          type="button"
          onClick={onClose}
          data-testid="news-f-apply"
          className="tap-y relative h-11 rounded-control bg-primary text-sm font-semibold text-primary-foreground hover:bg-primary/90"
        >
          {t("newsfront.find.sheet.apply", { count: shown })}
        </button>
      </div>
      <p className="text-center text-caption text-muted-foreground">
        {t("newsfront.find.sheet.live")}
      </p>
    </section>
  );
}

/** «6 noticias · de 9 fuentes». */
export function ResultsLine({ entries }: { entries: readonly Entry[] }) {
  return (
    <p
      className="numeric px-1 text-[0.8125rem] text-muted-foreground"
      aria-live="polite"
      data-testid="news-results-line"
    >
      {t("newsfront.find.results", { count: entries.length })} ·{" "}
      {t("newsfront.find.sourcesOf", { count: sourcesOf(entries) })}
    </p>
  );
}

/** Nothing is left: what is on, and what would bring stories back (every level, the next wider dates), or clearing it all. */
export function NoResults({
  query,
  find,
  widen,
  onChange,
  onClear,
}: {
  query: string;
  find: Find;
  widen: readonly Widen[];
  onChange: (f: Find) => void;
  onClear: () => void;
}) {
  const typed = query.trim();
  const title =
    typed && appliedChips(find).length === 0
      ? t("newsfront.search.none", { q: typed })
      : t("newsfront.find.none.title");
  const body =
    typed && appliedChips(find).length === 0
      ? t("newsfront.search.noneBody")
      : t("newsfront.find.none.body");
  const btn =
    "tap-y relative flex min-h-11 w-full items-center justify-center rounded-control border border-border-strong px-4 text-sm font-semibold hover:bg-elevated/60";
  return (
    <div
      className="card-surface space-y-3 rounded-card p-5 text-center"
      data-testid="news-no-results"
    >
      <h2 className="text-subheading">{title}</h2>
      <p className="text-sm text-muted-foreground">{body}</p>
      {widen.map((w) =>
        w.kind === "levels" ? (
          <button
            key="levels"
            type="button"
            onClick={() => onChange({ ...find, levels: [] })}
            className={btn}
            data-testid="news-widen-levels"
          >
            {t("newsfront.find.none.levels", { count: w.count })}
          </button>
        ) : (
          <button
            key="range"
            type="button"
            onClick={() => onChange({ ...find, range: w.to })}
            className={btn}
            data-testid="news-widen-range"
          >
            {t("newsfront.find.none.range", {
              range: t(`newsfront.find.expand.${w.to === "all" ? "all" : w.to}`),
              count: w.count,
            })}
          </button>
        ),
      )}
      {appliedChips(find).length > 0 ? (
        <button
          type="button"
          onClick={onClear}
          className="tap-y relative text-sm font-semibold text-primary hover:underline"
          data-testid="news-clear-all"
        >
          {t("newsfront.find.none.clear")}
        </button>
      ) : null}
    </div>
  );
}

/** «No hay más noticias en los últimos 7 días. [Ampliar a 30 días (17)]». */
export function ExpandRange({
  range,
  to,
  count,
  onExpand,
}: {
  range: Exclude<Range, "all">;
  to: Range;
  count: number;
  onExpand: () => void;
}) {
  return (
    <div className="space-y-2 text-center" data-testid="news-expand">
      <p className="text-caption text-muted-foreground">{t(`newsfront.find.end.${range}`)}</p>
      <button
        type="button"
        onClick={onExpand}
        className="tap-y relative inline-flex min-h-11 items-center justify-center rounded-control border border-border-strong px-5 text-sm font-semibold hover:bg-elevated/60"
      >
        {t(`newsfront.find.expand.${to === "all" ? "all" : to}`)} ({count})
      </button>
    </div>
  );
}
