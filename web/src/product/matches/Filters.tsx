/**
 * The controls of the Matches page: the reader's day (Hoy, Mañana, arrows, a date
 * picker), the state chips, a competition picker, a small text search and the filters on, as
 * chips with «×».
 */
import {
  CalendarDays,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Crown,
  Search,
  Trophy,
  X,
} from "lucide-react";
import { useRef, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { intlTag, t } from "@/lib/i18n";
import { useScrollCue } from "@/lib/scrollCue";
import { formatDate, getTimeZone, shiftDay, zonedInstant } from "@/lib/time";
import { cn } from "@/lib/utils";
import type { CompetitionOption, StatusFilter } from "./model";

const DAY = /^\d{4}-\d{2}-\d{2}$/;

const SHORT_DATES = new Map<string, Intl.DateTimeFormat>();

/** "3 oct" / "3 Oct": the narrow chip on a phone (the subtitle carries the weekday). */
function shortDate(day: string): string {
  const tag = intlTag();
  const zone = getTimeZone();
  const key = `${tag}|${zone}`;
  let f = SHORT_DATES.get(key);
  if (!f) {
    f = new Intl.DateTimeFormat(tag, { timeZone: zone, day: "numeric", month: "short" });
    SHORT_DATES.set(key, f);
  }
  return f.format(new Date(zonedInstant(day, 12)));
}

/** The system's filter chip («Noche de partido», sheet 3): 36 px, a pill on surface 2, green when it is on. */
function chipClass(active: boolean): string {
  return cn(
    "tap-y relative inline-flex h-9 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 text-[0.8125rem] font-semibold leading-none transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
    active
      ? "border-primary/40 bg-primary-soft text-primary"
      : "border-transparent bg-elevated text-foreground-soft hover:text-foreground",
  );
}

/**
 * A day of the strip (plan maestro UX/UI 2026, PR-15, sheet P01): a tile with the day's word above its number. The
 * same days as before - today, tomorrow, the day after and any other by the calendar - only drawn as the sheet does.
 */
function dayTile(active: boolean): string {
  return cn(
    "tap-y relative inline-flex h-[3.75rem] min-w-12 flex-1 shrink-0 flex-col items-center justify-center gap-1 rounded-control border px-2 text-xs font-semibold leading-none transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:min-w-[4.25rem] sm:flex-none",
    active
      ? "border-primary/40 bg-primary-soft text-primary"
      : "border-foreground/[0.055] bg-card text-muted-foreground hover:text-foreground",
  );
}

const DAY_NUMBER = "numeric text-[1.0625rem] font-extrabold leading-none";

const WEEKDAYS = new Map<string, Intl.DateTimeFormat>();

function dayNumber(day: string): string {
  return String(Number(day.slice(8, 10)));
}

function weekday(day: string): string {
  const tag = intlTag();
  const zone = getTimeZone();
  const key = `${tag}|${zone}`;
  let f = WEEKDAYS.get(key);
  if (!f) {
    f = new Intl.DateTimeFormat(tag, { timeZone: zone, weekday: "short" });
    WEEKDAYS.set(key, f);
  }
  return f.format(new Date(zonedInstant(day, 12))).replace(/\.$/, "");
}

function ArrowButton({
  direction,
  label,
  onClick,
}: {
  direction: "prev" | "next";
  label: string;
  onClick: () => void;
}) {
  const Icon = direction === "prev" ? ChevronLeft : ChevronRight;
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className="tap relative inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-transparent bg-elevated text-muted-foreground transition-colors hover:border-border-strong hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
    >
      <Icon aria-hidden className="h-4 w-4" />
    </button>
  );
}

/** A chip showing the chosen date; the native picker (calendar or wheel) opens on tap. */
function DatePicker({
  day,
  active,
  onChange,
}: {
  day: string;
  active: boolean;
  onChange: (day: string) => void;
}) {
  return (
    <label
      className={cn(dayTile(active), "cursor-pointer focus-within:ring-1 focus-within:ring-ring")}
    >
      {active ? (
        <>
          <span aria-hidden className="first-letter:uppercase">
            {weekday(day)}
          </span>
          <span aria-hidden className={DAY_NUMBER}>
            {shortDate(day)}
          </span>
        </>
      ) : (
        <>
          <CalendarDays aria-hidden className="h-[1.125rem] w-[1.125rem] shrink-0" />
          {/* On a phone the calendar alone (the picker keeps its label): the three days fit beside it. */}
          <span aria-hidden className="hidden sm:inline">
            {t("matches.day.other")}
          </span>
        </>
      )}
      <input
        type="date"
        required
        value={day}
        aria-label={t("matches.day.pick")}
        onChange={(e) => {
          if (DAY.test(e.target.value)) onChange(e.target.value);
        }}
        onClick={(e) => {
          try {
            e.currentTarget.showPicker();
          } catch {
            /* the browser opens its own picker */
          }
        }}
        // 16 px, though nobody sees it: a field under 16 px makes an iPhone zoom in on focus (UX-096; it was 13 px).
        className="absolute inset-0 h-full w-full cursor-pointer text-base opacity-0"
      />
    </label>
  );
}

export function DayNav({
  day,
  today,
  onChange,
}: {
  day: string;
  today: string;
  onChange: (day: string) => void;
}) {
  // Sheet P01: yesterday, today and the three days after as tiles (the weekday over the day's number; «Hoy» for today), then the
  // calendar. The arrows still step a day at a time beyond them.
  const days = [-1, 0, 1, 2, 3].map((n) => shiftDay(today, n));
  const quick = days.includes(day);
  const strip = useRef<HTMLDivElement>(null);
  useScrollCue(strip);
  return (
    <div
      role="group"
      aria-label={t("matches.day.label")}
      className="flex min-w-0 items-center gap-1.5"
      data-testid="day-nav"
      data-guide="matches-days"
    >
      <ArrowButton
        direction="prev"
        label={t("matches.day.prev")}
        onClick={() => onChange(shiftDay(day, -1))}
      />
      {/* The chips scroll inside the row on a narrow phone, between the two arrows; the page never does. Its
          edge fades where a chip waits beyond it; py-1 leaves room for the chips' 44 px reach on a touch screen. */}
      <div
        ref={strip}
        className="scroll-strip -my-1 flex min-w-0 flex-1 items-stretch gap-1.5 py-1 sm:flex-none"
      >
        {days.map((d) =>
          d === today ? (
            <button
              key={d}
              type="button"
              aria-pressed={day === d}
              onClick={() => onChange(d)}
              className={dayTile(day === d)}
              data-testid="day-today"
            >
              {t("common.day.today")}
              <span className={DAY_NUMBER}>{dayNumber(d)}</span>
            </button>
          ) : (
            <button
              key={d}
              type="button"
              aria-pressed={day === d}
              onClick={() => onChange(d)}
              className={dayTile(day === d)}
              data-testid="day-tile"
            >
              {/* its whole date for a screen reader; the tile draws the weekday and the number */}
              <span className="sr-only">{formatDate(zonedInstant(d, 12))}</span>
              <span aria-hidden className="first-letter:uppercase">
                {weekday(d)}
              </span>
              <span aria-hidden className={DAY_NUMBER}>
                {dayNumber(d)}
              </span>
            </button>
          ),
        )}
        <DatePicker day={day} active={!quick} onChange={onChange} />
      </div>
      <ArrowButton
        direction="next"
        label={t("matches.day.next")}
        onClick={() => onChange(shiftDay(day, 1))}
      />
    </div>
  );
}

function statusLabel(filter: StatusFilter): string {
  switch (filter) {
    case "all":
      return t("matches.status.all");
    case "live":
      return t("matches.status.live");
    case "upcoming":
      return t("matches.status.upcoming");
    case "finished":
      return t("matches.status.finished");
  }
}

export function StatusChips({
  value,
  counts,
  onChange,
  pick,
  className,
}: {
  value: StatusFilter;
  /** Null while the day is loading (or failed): no count beats a wrong 0. */
  counts: Record<StatusFilter, number> | null;
  onChange: (value: StatusFilter) => void;
  /** «Con pick» (lámina P01): the matches whose Picks tab shows a pick; a chip of its own, on or off beside the state. */
  pick?: { on: boolean; count: number; onToggle: () => void } | undefined;
  className?: string | undefined;
}) {
  const filters: StatusFilter[] = ["all", "live", "upcoming", "finished"];
  const strip = useRef<HTMLDivElement>(null);
  useScrollCue(strip);
  return (
    <div
      ref={strip}
      role="group"
      aria-label={t("matches.status.label")}
      className={cn(
        "scroll-strip -mx-4 -my-1 flex gap-2 px-4 py-1 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0",
        className,
      )}
      data-testid="status-chips"
      data-guide="matches-status"
    >
      {filters.map((f) => (
        <button
          key={f}
          type="button"
          aria-pressed={value === f}
          onClick={() => onChange(f)}
          className={chipClass(value === f)}
        >
          {f === "live" && counts && counts.live > 0 ? (
            <span aria-hidden className="relative flex h-1.5 w-1.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-60" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-primary" />
            </span>
          ) : null}
          {statusLabel(f)}
          {counts ? (
            <span
              className={cn(
                "numeric rounded-full px-1.5 py-[3px] text-xs font-bold leading-none tabular-nums",
                value === f ? "bg-primary/20" : "bg-foreground/8",
              )}
            >
              {counts[f]}
            </span>
          ) : null}
        </button>
      ))}
      {pick ? (
        <button
          type="button"
          aria-pressed={pick.on}
          onClick={pick.onToggle}
          className={chipClass(pick.on)}
          data-testid="matches-only-pick"
        >
          <Crown aria-hidden className="h-3.5 w-3.5 text-gold-strong" />
          {t("matches.group.onlyPick")}
          <span
            className={cn(
              "numeric rounded-full px-1.5 py-[3px] text-xs font-bold leading-none tabular-nums",
              pick.on ? "bg-primary/20" : "bg-foreground/8",
            )}
          >
            {pick.count}
          </span>
        </button>
      ) : null}
    </div>
  );
}

/* 16 px text on phones: iOS zooms into any smaller form field it focuses. */
const fieldClass =
  "h-10 w-full rounded-lg border border-border bg-card text-base text-foreground transition-colors placeholder:text-subtle-foreground hover:border-border-strong focus:border-border-strong focus:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:h-9 sm:text-[0.8125rem] pointer-coarse:h-11";

/**
 * The native list (a wheel on phones) to pick from, under a label that stays readable
 * when narrow: "Competición" when none is picked, else the competition's name.
 */
export function CompetitionPicker({
  value,
  options,
  onChange,
  className,
  emptyText,
}: {
  value: number | null;
  options: readonly CompetitionOption[];
  onChange: (value: number | null) => void;
  className?: string | undefined;
  /** What it says while none is chosen, where its name is written above it (a sheet): «Todas las competiciones». */
  emptyText?: string | undefined;
}) {
  const selected = options.find((o) => o.id === value) ?? null;
  return (
    <div
      className={cn(
        className,
        "relative flex h-10 min-w-0 flex-1 items-center gap-2 rounded-lg border bg-card pl-3 pr-8 text-sm transition-colors focus-within:ring-1 focus-within:ring-ring hover:border-border-strong sm:h-9 lg:w-64 lg:flex-none sm:text-[0.8125rem] pointer-coarse:h-11",
        selected ? "border-primary/45 text-foreground" : "border-border text-muted-foreground",
      )}
    >
      <Trophy aria-hidden className="h-3.5 w-3.5 shrink-0 text-subtle-foreground" />
      <span aria-hidden className="truncate">
        {selected ? selected.name : (emptyText ?? t("matches.filters.competitionAny"))}
      </span>
      <ChevronDown
        aria-hidden
        className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-subtle-foreground"
      />
      <select
        value={value === null ? "" : String(value)}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
        aria-label={t("matches.filters.competition")}
        data-testid="competition-select"
        className="absolute inset-0 h-full w-full cursor-pointer appearance-none bg-card text-base text-foreground opacity-0"
      >
        <option value="">{t("matches.filters.allCompetitions")}</option>
        {options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

/** The door to the world directory of competitions (plan PM, PM-09-05; UX-179): only while FBI_COMPETITION_DIRECTORY is on. */
export function DirectoryLink() {
  const { directory } = usePmReaderSwitches();
  if (!directory) return null;
  return (
    <Link
      to="/competitions"
      className="inline-flex min-h-11 items-center gap-2 self-start text-sm font-semibold text-primary hover:underline"
      data-testid="directory-link"
    >
      <Trophy aria-hidden className="h-4 w-4" />
      {t("matches.filters.directory")}
    </Link>
  );
}

export function SearchBox({
  value,
  onChange,
  placeholder,
  label,
  testId = "match-search",
  className,
}: {
  value: string;
  onChange: (v: string) => void;
  /** Another page's words (Cuotas: a team or a competition). */
  placeholder?: string | undefined;
  label?: string | undefined;
  testId?: string | undefined;
  className?: string | undefined;
}) {
  return (
    <div className={cn("relative min-w-0 flex-1 lg:w-72 lg:flex-none", className)}>
      <Search
        aria-hidden
        className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-subtle-foreground"
      />
      <input
        type="search"
        value={value}
        maxLength={80}
        enterKeyHint="search"
        autoComplete="off"
        spellCheck={false}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder ?? t("matches.filters.searchPlaceholder")}
        aria-label={label ?? t("matches.filters.search")}
        data-testid={testId}
        className={cn(
          fieldClass,
          // on a phone under 340 px its words are smaller, and end in «…» if they still do not fit (UX-492)
          "text-ellipsis pl-8 max-[339px]:placeholder:text-[0.8125rem] [&::-webkit-search-cancel-button]:appearance-none",
          value ? "pr-9" : "pr-2",
        )}
      />
      {value ? (
        <button
          type="button"
          onClick={() => onChange("")}
          aria-label={t("matches.filters.clearSearch")}
          className="tap absolute right-1 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-subtle-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          <X aria-hidden className="h-3.5 w-3.5" />
        </button>
      ) : null}
    </div>
  );
}

/** A native list under a short label: the reader's country, or a category of competition (REVIEW point 3). */
export function FacetPicker<T extends string>({
  label,
  anyLabel,
  value,
  options,
  onChange,
  icon,
  testId,
  className,
  emptyText,
}: {
  label: string;
  anyLabel: string;
  value: T | null;
  options: ReadonlyArray<{ key: T; label: string; count?: number }>;
  onChange: (value: T | null) => void;
  icon: ReactNode;
  testId: string;
  className?: string | undefined;
  /** What it says while nothing is chosen, where its name is written above it (a sheet): «Todos los países». */
  emptyText?: string | undefined;
}) {
  const selected = options.find((o) => o.key === value) ?? null;
  return (
    <div
      className={cn(
        className,
        "relative flex h-10 min-w-0 flex-1 items-center gap-2 rounded-lg border bg-card pl-3 pr-8 text-sm transition-colors focus-within:ring-1 focus-within:ring-ring hover:border-border-strong sm:h-9 lg:w-48 lg:flex-none sm:text-[0.8125rem] pointer-coarse:h-11",
        selected ? "border-primary/45 text-foreground" : "border-border text-muted-foreground",
      )}
    >
      <span aria-hidden className="shrink-0 text-subtle-foreground [&>svg]:h-3.5 [&>svg]:w-3.5">
        {icon}
      </span>
      <span aria-hidden className="truncate">
        {selected ? selected.label : (emptyText ?? label)}
      </span>
      <ChevronDown
        aria-hidden
        className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-subtle-foreground"
      />
      <select
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value ? (e.target.value as T) : null)}
        aria-label={label}
        data-testid={testId}
        className="absolute inset-0 h-full w-full cursor-pointer appearance-none bg-card text-base text-foreground opacity-0"
      >
        <option value="">{anyLabel}</option>
        {options.map((o) => (
          <option key={o.key} value={o.key}>
            {o.count !== undefined ? `${o.label} (${o.count})` : o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export interface AppliedFilter {
  /** country | category | competition | query: the test id is `applied-${key}`. */
  key: string;
  label: string;
  onRemove: () => void;
}

/**
 * The filters on, as chips with «×» - one tap takes one away -, and «Limpiar», which takes them all and the state
 * back to «Todos» (plan Partidos, P3). Nothing is drawn while the list is the whole day.
 */
export function AppliedFilters({
  filters,
  onClear,
  showClear,
}: {
  filters: readonly AppliedFilter[];
  onClear: () => void;
  /** «Limpiar» also when only the state is chosen (the state is not a chip: its own control shows it). */
  showClear: boolean;
}) {
  if (filters.length === 0 && !showClear) return null;
  return (
    <div
      role="group"
      aria-label={t("matches.filters.applied")}
      className="flex flex-wrap items-center gap-2"
      data-testid="matches-applied"
    >
      {filters.map((f) => (
        <button
          key={f.key}
          type="button"
          onClick={f.onRemove}
          aria-label={t("matches.filters.remove", { name: f.label })}
          data-testid={`applied-${f.key}`}
          className={cn(chipClass(true), "min-w-0 max-w-full pr-2")}
        >
          <span className="min-w-0 truncate">{f.label}</span>
          <X aria-hidden className="h-3.5 w-3.5 shrink-0" />
        </button>
      ))}
      {showClear ? (
        <button
          type="button"
          onClick={onClear}
          data-testid="matches-clear"
          className="tap-y relative inline-flex h-9 shrink-0 items-center rounded-md px-2 text-[0.8125rem] font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          {t("matches.filters.clear")}
        </button>
      ) : null}
    </div>
  );
}
