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
  Star,
  Store,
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
import type { Scope } from "@/product/favorites/follow";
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

const STATES = ["live", "upcoming", "finished"] as const;

/** One chip of the row: its icon, its word and how many matches it shows (no number while the day is being read: none beats a wrong 0). */
function Chip({
  on,
  count,
  onClick,
  testId,
  icon,
  children,
}: {
  on: boolean;
  count: number | null;
  onClick: () => void;
  testId: string;
  icon?: ReactNode;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={chipClass(on)}
      data-testid={testId}
    >
      {icon}
      {children}
      {count === null ? null : (
        <span
          className={cn(
            "numeric rounded-full px-1.5 py-[3px] text-xs font-bold leading-none tabular-nums",
            on ? "bg-primary/20" : "bg-foreground/8",
          )}
        >
          {count}
        </span>
      )}
    </button>
  );
}

/**
 * The row of chips under the days (UX-508): every match, the ones their houses have, the reader's own, what is in play, what has a pick, what is to come and what is
 * over - only the ones that have something that day. A day with nothing to tell apart (tomorrow, for a reader without favourites) has no
 * row. Every chip that is on narrows the list; «Todos» takes them all off, and a second tap takes one off.
 */
export function StatusChips({
  status,
  counts,
  total,
  mine,
  scope,
  houses,
  onlyHouses,
  picks,
  onlyPick,
  expected,
  onAll,
  onMine,
  onHouses,
  onStatus,
  onPick,
}: {
  status: StatusFilter;
  /** Null while the day is loading (or failed). */
  counts: Record<StatusFilter, number> | null;
  /** Every match of the day (with the filters of the sheet that are on). */
  total: number;
  /** The reader's own among them; null for who has chosen no favourites. */
  mine: number | null;
  scope: Scope;
  /** The matches that some house or market of the reader has (UX-568); null for who has chosen none, or a day that is over. */
  houses: number | null;
  onlyHouses: boolean;
  /** The matches whose Picks tab shows a pick («Con pick», lámina P01). */
  picks: number;
  onlyPick: boolean;
  /** While the day is read: whether the row is going to be there. */
  expected: boolean;
  onAll: () => void;
  onMine: () => void;
  onHouses: () => void;
  onStatus: (status: StatusFilter) => void;
  onPick: () => void;
}) {
  const strip = useRef<HTMLDivElement>(null);
  useScrollCue(strip);
  const has = (s: StatusFilter) => counts === null || counts[s] > 0;
  // one state only (tomorrow, everything is to come) says the same as «Todos»; what is in play is always worth its chip
  const several = counts === null || STATES.filter((s) => counts[s] > 0).length > 1;
  const states = STATES.filter((s) => status === s || (has(s) && (several || s === "live")));
  const withPicks = onlyPick || picks > 0;
  const withHouses = houses !== null && (onlyHouses || counts === null || houses > 0);
  if (counts === null && !expected && mine === null && !withHouses) return null;
  if (counts !== null && states.length === 0 && mine === null && !withPicks && !withHouses)
    return null;
  const chip = (s: (typeof STATES)[number]) =>
    states.includes(s) ? (
      <Chip
        key={s}
        on={status === s}
        count={counts ? counts[s] : null}
        onClick={() => onStatus(status === s ? "all" : s)}
        testId={`matches-status-${s}`}
        icon={
          s === "live" && counts && counts.live > 0 ? (
            <span aria-hidden className="relative flex h-1.5 w-1.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-primary opacity-60" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-primary" />
            </span>
          ) : null
        }
      >
        {statusLabel(s)}
      </Chip>
    ) : null;
  return (
    <div
      ref={strip}
      role="group"
      aria-label={t("matches.status.label")}
      className="scroll-strip -my-1 flex gap-2 py-1 pr-1 sm:flex-wrap sm:overflow-visible"
      data-testid="status-chips"
      data-guide="matches-status"
    >
      <Chip
        on={status === "all" && scope === "all" && !onlyPick && !onlyHouses}
        count={counts ? total : null}
        onClick={onAll}
        testId="matches-all"
      >
        {statusLabel("all")}
      </Chip>
      {withHouses ? (
        <Chip
          on={onlyHouses}
          count={counts ? houses : null}
          onClick={onHouses}
          testId="matches-houses"
          icon={<Store aria-hidden className="h-3.5 w-3.5" />}
        >
          {t("matches.status.houses")}
        </Chip>
      ) : null}
      {mine === null ? null : (
        <Chip
          on={scope === "mine"}
          count={counts ? mine : null}
          onClick={onMine}
          testId="matches-mine"
          icon={
            <Star
              aria-hidden
              className={cn("h-3.5 w-3.5 text-gold-strong", scope === "mine" && "fill-current")}
            />
          }
        >
          {t("matches.status.mine")}
        </Chip>
      )}
      {chip("live")}
      {withPicks ? (
        <Chip
          on={onlyPick}
          count={picks}
          onClick={onPick}
          testId="matches-only-pick"
          icon={<Crown aria-hidden className="h-3.5 w-3.5 text-gold-strong" />}
        >
          {t("matches.group.onlyPick")}
        </Chip>
      ) : null}
      {chip("upcoming")}
      {chip("finished")}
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
}: {
  filters: readonly AppliedFilter[];
  onClear: () => void;
}) {
  if (filters.length === 0) return null;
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
      <button
        type="button"
        onClick={onClear}
        data-testid="matches-clear"
        className="tap-y relative inline-flex h-9 shrink-0 items-center rounded-md px-2 text-[0.8125rem] font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {t("matches.filters.clear")}
      </button>
    </div>
  );
}
