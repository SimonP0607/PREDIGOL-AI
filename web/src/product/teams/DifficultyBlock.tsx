/**
 * How strong a team's coming rivals are, under its calendar (plan PM, PM-08-05; BE-123; lámina I05; UX-332, UX-511). From the start, one
 * sentence: against the mean of its league, stronger, weaker or as usual, only when the 95 % interval says so. One tap away, what it comes
 * from: the mean Elo of its next rivals within 60 days as the team faces them, with its interval, against the mean of its league; the same
 * mean at home and away; each rival with its date, its venue and its Elo; the contract's note - it is how the rivals are rated, not a
 * forecast of results - and its formula, both in the reader's language (UX-426).
 *
 * Drawn only while FBI_SCHEDULE_DIFFICULTY is on (`/auth/me` → `schedule_difficulty`; the route answers 404 while it is off) and
 * only with an index the API computed: without a rated rival in 60 days there is no block.
 */
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import type { DifficultyRival } from "@/lib/api/v1/types_difficulty";
import { formatDate } from "@/lib/time";
import { useBoxWidth } from "@/lib/useBoxWidth";
import { TeamLogo } from "@/components/football/Logos";
import { ApiText } from "@/product/shared/ApiText";
import { eloNumber, gapNumber, type DifficultyView } from "./scheduleDifficulty";
import { t } from "./difficultyText";

const LEFT = 8;
/** The width the chart is drawn at before its box is measured: a phone's card. */
const PHONE = 326;
const SIDE_KEY = {
  inside: "difficulty.leagueInside",
  above: "difficulty.leagueAbove",
  below: "difficulty.leagueBelow",
} as const;

function finite(v: unknown): v is number {
  return typeof v === "number" && Number.isFinite(v);
}

/** The index (a dot) in its interval (a band), the league's mean (a grey diamond) and each rival (a tick), on one axis of Elo. */
function Chart({ v, w, league }: { v: DifficultyView; w: number; league: string }) {
  const right = w - LEFT;
  const [a0, a1] = v.axis;
  const at = (x: number) => LEFT + ((x - a0) / (a1 - a0)) * (right - LEFT);
  const faced = v.data.rivals.map((r) => r.elo_faced).filter(finite);
  const aria =
    t("difficulty.aria", { index: eloNumber(v.index) }) +
    (v.low !== null && v.high !== null
      ? t("difficulty.ariaInterval", { low: eloNumber(v.low), high: eloNumber(v.high) })
      : "") +
    (v.mean !== null ? t("difficulty.ariaLeague", { mean: eloNumber(v.mean), league }) : "");
  const xl = v.mean === null ? null : at(v.mean);
  return (
    <svg
      viewBox={`0 0 ${w} 48`}
      width="100%"
      height="48"
      role="img"
      aria-label={aria}
      className="block"
      data-testid="difficulty-chart"
    >
      <line x1={LEFT} y1="14" x2={right} y2="14" className="stroke-border" strokeWidth="2" />
      {faced.map((f, i) => (
        <line
          key={i}
          x1={at(f)}
          x2={at(f)}
          y1="28"
          y2="35"
          className="stroke-subtle-foreground"
          strokeWidth="2"
          strokeLinecap="round"
        />
      ))}
      {v.low !== null && v.high !== null ? (
        <rect
          x={at(v.low)}
          y="9"
          width={Math.max(at(v.high) - at(v.low), 2)}
          height="10"
          rx="5"
          className="fill-info/30 stroke-info"
          strokeWidth="1.5"
        />
      ) : null}
      {xl === null ? null : (
        <path
          d={`M${xl} 4 L${xl + 6} 14 L${xl} 24 L${xl - 6} 14 Z`}
          className="fill-none stroke-muted-foreground"
          strokeWidth="2"
        />
      )}
      <circle cx={at(v.index)} cy="14" r="6" className="fill-foreground" />
      <text x={LEFT} y="46" className="fill-muted-foreground text-[12px]">
        {eloNumber(a0)}
      </text>
      <text x={right} y="46" textAnchor="end" className="fill-muted-foreground text-[12px]">
        {eloNumber(a1)}
      </text>
    </svg>
  );
}

function Legend() {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-caption text-muted-foreground" aria-hidden>
      <li className="flex items-center gap-1.5">
        <span className="h-3 w-3 rounded-full bg-foreground" />
        {t("difficulty.legend.index")}
      </li>
      <li className="flex items-center gap-1.5">
        <span className="h-2.5 w-5 rounded-full border border-info bg-info/30" />
        {t("difficulty.legend.interval")}
      </li>
      <li className="flex items-center gap-1.5">
        <span className="h-2.5 w-2.5 rotate-45 border-2 border-muted-foreground" />
        {t("difficulty.legend.league")}
      </li>
      <li className="flex items-center gap-1.5">
        <span className="h-3 w-0.5 rounded-full bg-subtle-foreground" />
        {t("difficulty.legend.rival")}
      </li>
    </ul>
  );
}

function Side({ label, n, index }: { label: string; n: number; index: number | null }) {
  return (
    <div className="rounded-xl border border-border bg-elevated p-3" data-testid="difficulty-side">
      <p className="text-caption text-muted-foreground">{label}</p>
      <p className="numeric font-display text-lg font-semibold">
        {index === null ? "—" : eloNumber(index)}
      </p>
      <p className="text-caption text-muted-foreground">{t("difficulty.matches", { count: n })}</p>
    </div>
  );
}

function RivalRow({ r }: { r: DifficultyRival }) {
  const rated = finite(r.elo) && finite(r.elo_faced);
  return (
    <li className="list-none">
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(r.fixture_id) }}
        // under 340 px the date and the venue go over the rival, whose name keeps its words whole
        className="flex min-h-12 items-center gap-3 py-2 hover:text-primary max-[339px]:flex-wrap max-[339px]:gap-y-0.5"
        data-testid="difficulty-rival"
      >
        <span className="w-20 shrink-0 max-[339px]:flex max-[339px]:w-full max-[339px]:gap-2">
          <span className="block text-caption font-semibold text-foreground">
            {formatDate(r.kickoff_at)}
          </span>
          <span className="block text-caption text-muted-foreground">
            {t(`difficulty.venue.${r.venue}`)}
          </span>
        </span>
        <TeamLogo src={r.opponent.logo_url} name={r.opponent.name} size={22} />
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
            <span className="min-w-0 break-words text-sm font-semibold">{r.opponent.name}</span>
            {r.flag === "pocas_partidas" ? (
              <span
                className="rounded-full bg-warning-soft px-2 py-0.5 text-caption text-warning"
                data-testid="difficulty-few"
              >
                {t("difficulty.fewTag")}
              </span>
            ) : null}
          </span>
          <span className="block text-caption text-muted-foreground">
            {rated
              ? t(`difficulty.adjust.${r.venue}`, { elo: eloNumber(r.elo as number) })
              : t("difficulty.unratedHint")}
          </span>
        </span>
        <span className="numeric shrink-0 font-display text-base font-semibold">
          {rated ? eloNumber(r.elo_faced as number) : t("difficulty.unratedRow")}
        </span>
      </Link>
    </li>
  );
}

/** The sentence and, folded, its figures. Without an interval nobody can say that the rivals are harder or easier: the figures alone. */
export function DifficultyLine({ v }: { v: DifficultyView }) {
  const said = v.sentence && v.sentence !== "gapOnly" ? v.sentence : null;
  return (
    <div className="border-t border-border pb-1 pt-3" data-testid="profile-difficulty">
      {said ? (
        <p className="text-sm font-semibold" data-testid="difficulty-words">
          {t(`difficulty.words.${said}`)}
        </p>
      ) : null}
      <details className="group text-sm">
        <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 font-semibold text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
          {t("difficulty.open", { count: v.data.rivals.length })}
          <ChevronRight aria-hidden className="h-4 w-4 transition-transform group-open:rotate-90" />
        </summary>
        <DifficultyFigures v={v} />
      </details>
    </div>
  );
}

/** The figures themselves, from an answer the API already gave (also what the tests draw). */
export function DifficultyFigures({ v }: { v: DifficultyView }) {
  const [box, w] = useBoxWidth<HTMLDivElement>(PHONE);
  const d = v.data.difficulty;
  const league = v.data.league?.competition.name ?? "";
  const uncertain = d.state === "incierto";
  const warnings = [
    v.few.length > 0
      ? t("difficulty.fewRated", { count: v.few.length, teams: v.few.join(", ") })
      : null,
    d.unrated > 0 ? t("difficulty.unrated", { count: d.unrated }) : null,
    v.low === null ? t("difficulty.noInterval") : null,
  ].filter((x): x is string => Boolean(x));
  return (
    <div className="space-y-4 pb-3" data-testid="schedule-difficulty">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-0.5">
          <p className="flex items-baseline gap-2">
            <span
              className="numeric font-display text-2xl font-semibold"
              data-testid="difficulty-index"
            >
              {eloNumber(v.index)}
            </span>
            {finite(d.margin95) && v.low !== null ? (
              <span className="numeric text-sm text-muted-foreground">
                ± {eloNumber(d.margin95)}
              </span>
            ) : null}
          </p>
          <p className="text-sm text-muted-foreground">{t("difficulty.indexLabel")}</p>
        </div>
        {uncertain ? (
          <span
            className="shrink-0 rounded-full bg-warning-soft px-2 py-0.5 text-caption font-semibold text-warning"
            data-testid="difficulty-uncertain"
          >
            {t("difficulty.uncertain")}
          </span>
        ) : null}
      </div>
      {warnings.length > 0 ? (
        <ul
          className="space-y-1 rounded-xl border border-warning/40 bg-warning-soft p-3 text-sm"
          data-testid="difficulty-warnings"
        >
          {warnings.map((x) => (
            <li key={x} className="list-none">
              {x}
            </li>
          ))}
        </ul>
      ) : null}
      {v.sentence && v.gap !== null ? (
        <p className="text-sm font-semibold" data-testid="difficulty-sentence">
          {t(`difficulty.${v.sentence}`, { gap: gapNumber(v.gap) })}
        </p>
      ) : null}
      <div ref={box} className="space-y-1.5">
        <Chart v={v} w={w} league={league} />
        {v.low !== null && v.high !== null ? (
          <p className="text-caption text-muted-foreground">
            {t("difficulty.interval", { low: eloNumber(v.low), high: eloNumber(v.high) })}
            {v.side && v.mean !== null
              ? ` · ${t(SIDE_KEY[v.side], { league, mean: eloNumber(v.mean) })}`
              : ""}
          </p>
        ) : null}
      </div>
      <Legend />
      {d.home.n > 0 || d.away.n > 0 ? (
        <div className="grid grid-cols-2 gap-2">
          {d.home.n > 0 ? (
            <Side label={t("difficulty.asHome")} n={d.home.n} index={d.home.index} />
          ) : null}
          {d.away.n > 0 ? (
            <Side label={t("difficulty.asAway")} n={d.away.n} index={d.away.index} />
          ) : null}
        </div>
      ) : null}
      <ul className="m-0 divide-y divide-border p-0">
        {v.data.rivals.map((r) => (
          <RivalRow key={r.fixture_id} r={r} />
        ))}
      </ul>
      <p className="text-caption text-subtle-foreground">{t("difficulty.hint")}</p>
      <p
        className="rounded-xl border border-border bg-elevated p-3 text-sm"
        data-testid="difficulty-note"
      >
        <ApiText said={v.data.note} />
      </p>
      <details className="text-sm" data-testid="difficulty-formula">
        <summary className="inline-flex min-h-11 cursor-pointer items-center font-semibold text-primary">
          {t("difficulty.how")}
        </summary>
        <p className="mt-1 text-caption text-muted-foreground">
          <ApiText said={v.data.formula} />
        </p>
      </details>
    </div>
  );
}
