/**
 * The profile of a player (plan maestro unificado, UX-156; maqueta 13), in tabs since UX-327 (Módulo de Jugadores, fase 2;
 * láminas J02 a J04 aprobadas por el dueño el 18-dic-2026): Resumen, Partidos, Estadísticas y Trayectoria. Since UX-335 the
 * sheets of fase 0 (BE-126) give the shots of «Temporada», the match sheet that opens (J03) and «Total · Por partido · Por
 * 90» with its families and splits (J04). Since UX-342 (decision of the owner of 21-dic) his photo and why he is out, as the
 * provider gives them. Never shown here: the estimated line-up, the players' engine or player markets - all private. The shots in the form
 * (across competitions), the next match and his news still wait for their data.
 *
 * Shown only while FBI_PROFILES is on (`/auth/me`).
 */
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { ArrowLeftRight, ChevronRight } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { live } from "@/lib/api/v1/queries";
import { ScrollStrip } from "@/components/ui/ScrollStrip";
import { Skeleton } from "@/components/ui/skeleton";
import { bringAhead, onDemand } from "@/lib/onDemand";
import { LiveApiError } from "@/lib/api/v1/client";
import type { PlayerDetail } from "@/lib/api/v1/types_center";
import { useAhead } from "@/lib/api/ahead";
import { useAuth, useStatsSwitches } from "@/lib/auth/AuthProvider";
import { getLocale } from "@/lib/i18n";
import { fmtInt, localFixed, localPct } from "@/lib/i18n/format";
import { formatDate, formatDateYear } from "@/lib/time";
import { useBoxWidth } from "@/lib/useBoxWidth";
import { useNamedTab } from "@/lib/useNamedTab";
import { cn } from "@/lib/utils";
import { PlayerPhoto, TeamLogo } from "@/components/football/Logos";
import { FollowPlayer } from "@/product/favorites/FollowExtras";
import { countryFromEnglish } from "@/product/matches/country";
import { RatingBadge } from "@/product/match/ui";
import { Card, EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { MissingPage } from "@/product/shared/MissingPage";
import { currentAbsence, injuryHistory, injuryLabel } from "@/product/shared/injury";
import { t as ts } from "@/product/shared/matchSheetsText";
import { CareerSeasonsView, useCareer } from "./CareerSeasons";
import { linesOf } from "./career";
import { OrderedColumns, type OrderedBlock } from "@/product/match/layouts";
import { PlayerNextMatch } from "./PlayerNextMatch";
import { ChipGroup } from "@/product/picks/Controls";
import { Block } from "./ProfileBlock";
import { ageOf } from "./model";
import { t } from "./profileText";
import {
  feeLabel,
  formPoints,
  formSummary,
  heightLabel,
  latestSeasonRows,
  moves,
  playedMatches,
  ratingOf,
  transferType,
  TROPHIES_SHOWN,
  trophyPlace,
  trophyRows,
  type FormPoint,
} from "./playerModel";
import { PLAYER_TABS, positionKey, type PlayerTab } from "./playerTabs";
import {
  ALL_LIMIT,
  figureOf,
  mostSay,
  isAll,
  keeperPoints,
  ratioOf,
  sheetSum,
  shotPoints,
  shotSummary,
  splitOf,
} from "./playerSheet";
import { playerNextApi, whoHeIs } from "./playerNext";
import { KeeperFormChart, SheetMatches, SheetStats, ShotsFormChart } from "./SheetBlocks";
import { keeperText } from "./keeperText";
import { usePlayerSheetAll, useSheetNamed } from "./usePlayerSheet";
import { OfSide, useOfWomen } from "@/product/shared/Women";

/** The rates per 90 on his position's distribution, with the charts' library, come when «Estadísticas» is opened (UX-364). */
const PlayerStatsHub = onDemand(
  () => import("./stats/PlayerStatsHub").then((m) => m.PlayerStatsHub),
  <SkeletonCards count={2} />,
);

function None({ text }: { text: string }) {
  return <p className="text-sm text-muted-foreground">{text}</p>;
}

/** Lámina J02: initials, the position in the reader's language, the name, his club, then age, nationality and height. */
function Header({ d, age: said = null }: { d: PlayerDetail; age?: number | null }) {
  const p = d.player;
  const her = useOfWomen();
  const position = positionKey(p.position);
  const age = ageOf(p.birth_date) ?? said;
  const nationality = countryFromEnglish(p.nationality);
  const height = heightLabel(d.height_cm, getLocale() === "en" ? "en" : "es");
  const facts = [
    age !== null
      ? { label: t("playerprofile.ageLabel"), value: t("profiles.player.age", { n: age }) }
      : null,
    nationality ? { label: t("playerprofile.nationality"), value: nationality } : null,
    height ? { label: t("playerprofile.height"), value: height } : null,
  ].filter((x): x is { label: string; value: string } => Boolean(x));
  return (
    <header className="space-y-4" data-testid="entity-header" data-kind="player">
      <div className="flex min-w-0 items-center gap-4">
        {/* the provider's photo (decision of the owner of 21-dic); initials when there is none or it fails */}
        <PlayerPhoto src={p.photo_url ?? null} name={p.name} size={64} className="rounded-full" />
        <div className="min-w-0 flex-1">
          <p className="text-label text-muted-foreground" data-testid="player-position">
            {her(
              position ? t(`playerprofile.position.${position}`) : t("intelligence.entity.player"),
            )}
          </p>
          <h1 className="break-words font-display text-[1.75rem] font-medium leading-tight md:text-[2rem]">
            {p.name}
          </h1>
          {p.team && p.team_id ? (
            <Link
              to="/teams/$teamId"
              params={{ teamId: String(p.team_id) }}
              className="inline-flex min-h-11 items-center gap-2 text-sm text-muted-foreground hover:text-primary"
            >
              <TeamLogo src={p.team_logo ?? null} name={p.team} size={20} />
              {p.team}
            </Link>
          ) : p.team ? (
            <p className="text-sm text-muted-foreground">{p.team}</p>
          ) : null}
        </div>
      </div>
      <Availability d={d} />
      {facts.length > 0 ? (
        <dl className="grid grid-cols-3 gap-x-6 gap-y-3" data-testid="profile-facts">
          {facts.map((f) => (
            <div key={f.label} className="min-w-0">
              <dt className="text-caption text-muted-foreground">{f.label}</dt>
              <dd className="break-words text-sm font-semibold">{f.value}</dd>
            </div>
          ))}
        </dl>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        {/* he was followed from a line-up or from the profile, never from his own page (UX-511) */}
        <FollowPlayer id={p.id} name={p.name} />
        <Link
          to="/compare/players"
          search={{ a: p.id } as never}
          className="inline-flex min-h-11 items-center gap-2 rounded-md border border-border bg-card px-3 text-sm font-medium hover:border-primary hover:text-primary"
          data-testid="player-compare"
        >
          <ArrowLeftRight aria-hidden className="h-4 w-4" />
          {her(t("playerprofile.compare"))}
        </Link>
      </div>
    </header>
  );
}

/**
 * «Baja» or «Duda» and why, with the match or the dates and the source (decision of the owner of 21-dic; UX-342). Only what the
 * provider says of now (`currentAbsence`, UX-343); nothing when it says nothing: «Apto» is never claimed.
 */
export function Availability({ d }: { d: PlayerDetail }) {
  const her = useOfWomen();
  const now = currentAbsence(
    d.absences?.data ?? [],
    d.sidelined?.data ?? [],
    playedMatches(d.matches?.data ?? []).map((m) => m.kickoff_at),
  );
  if (!now) return null;
  const reason = injuryLabel(now.reason);
  const when = [
    now.fixtureAt
      ? ts("matchsheets.availability.forMatch", { date: formatDate(now.fixtureAt) })
      : null,
    now.since
      ? ts("matchsheets.availability.since", { date: formatDateYear(now.since, "UTC") })
      : null,
    now.until
      ? ts("matchsheets.availability.until", { date: formatDateYear(now.until, "UTC") })
      : null,
  ].filter(Boolean);
  return (
    <div
      className={cn(
        "rounded-xl border px-3 py-2 text-sm",
        now.state === "out" ? "border-negative/40 bg-negative/5" : "border-warning/40 bg-warning/5",
      )}
      data-testid="player-availability"
      data-state={now.state}
    >
      <p className="font-semibold">
        {ts(`matchsheets.availability.${now.state}`)}
        {reason ? ` · ${her(reason)}` : null}
      </p>
      {when.length > 0 ? (
        <p className="text-caption text-muted-foreground">{when.join(" · ")}</p>
      ) : null}
      <p className="text-micro text-subtle-foreground">{ts("matchsheets.availability.source")}</p>
    </div>
  );
}

/** «Lesiones y bajas» of Trayectoria: every spell on record, newest first (UX-342). */
export function Injuries({ d }: { d: PlayerDetail }) {
  const [all, setAll] = useState(false);
  const her = useOfWomen();
  const rows = injuryHistory(d.sidelined?.data ?? []);
  if (rows.length === 0) return <None text={her(ts("matchsheets.availability.historyNone"))} />;
  const shown = all ? rows : rows.slice(0, 8);
  return (
    <>
      <ol className="space-y-2.5" data-testid="player-injuries">
        {shown.map((s, i) => (
          <li key={`${s.start}-${i}`} className="text-sm">
            <span className="block font-semibold">{her(injuryLabel(s.type) ?? "")}</span>
            <span className="block text-caption text-muted-foreground">
              {s.start && s.end
                ? ts("matchsheets.availability.range", {
                    from: formatDateYear(s.start, "UTC"),
                    to: formatDateYear(s.end, "UTC"),
                  })
                : s.start
                  ? ts("matchsheets.availability.noEnd", { date: formatDateYear(s.start, "UTC") })
                  : "—"}
            </span>
          </li>
        ))}
      </ol>
      {rows.length > 8 ? (
        <button
          type="button"
          onClick={() => setAll((v) => !v)}
          aria-expanded={all}
          className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary"
        >
          {ts("matchsheets.availability.more", { n: rows.length })}
        </button>
      ) : null}
      {rows.some((r) => r.start && !r.end) ? (
        <p className="text-caption text-subtle-foreground">
          {ts("matchsheets.availability.openNote")}
        </p>
      ) : null}
    </>
  );
}

/** The four tabs as underlined text across the page, like the club's (on a phone they scroll sideways). */
function PlayerTabs({ value, onChange }: { value: PlayerTab; onChange: (v: PlayerTab) => void }) {
  const her = useOfWomen();
  return (
    <ScrollStrip
      role="tablist"
      aria-label={her(t("playerprofile.tabsLabel"))}
      data-testid="player-tabs"
      wrapperClassName="-mx-4 sm:mx-0"
      className="flex border-b border-border px-4 sm:gap-1 sm:px-0"
    >
      {PLAYER_TABS.map((v) => {
        const selected = v === value;
        return (
          <button
            key={v}
            id={`player-tab-${v}`}
            type="button"
            role="tab"
            aria-selected={selected}
            aria-controls="player-tab-panel"
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(v)}
            onPointerEnter={() => {
              if (v === "stats") bringAhead(PlayerStatsHub);
            }}
            onKeyDown={(e) => {
              const i = PLAYER_TABS.indexOf(v);
              const to =
                e.key === "ArrowRight"
                  ? PLAYER_TABS[(i + 1) % PLAYER_TABS.length]
                  : e.key === "ArrowLeft"
                    ? PLAYER_TABS[(i - 1 + PLAYER_TABS.length) % PLAYER_TABS.length]
                    : undefined;
              if (!to) return;
              e.preventDefault();
              onChange(to);
            }}
            className={cn(
              "relative flex min-h-11 shrink-0 items-center whitespace-nowrap px-3 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
              selected ? "text-foreground" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {t(`playerprofile.tabs.${v}`)}
            {selected ? (
              <span
                aria-hidden
                className="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-primary"
              />
            ) : null}
          </button>
        );
      })}
    </ScrollStrip>
  );
}

/**
 * Lámina J02 «Temporada»: his newest season in a competition, in six figures, and in eight with his shots and shots on target
 * when that season has its sheets (BE-126); the competition is chosen when there are more.
 */
function SeasonFigures({ d, playerId }: { d: PlayerDetail; playerId: string }) {
  const rows = latestSeasonRows(d.seasons.data ?? []);
  const [pick, setPick] = useState(0);
  const chosen = rows.length > 0 ? rows[Math.min(pick, rows.length - 1)] : undefined;
  const { sheet, pending } = useSheetNamed(
    playerId,
    chosen?.competition ?? null,
    chosen?.season ?? null,
  );
  if (rows.length === 0)
    return (
      <Block title={t("profiles.player.season")}>
        <None text={t("profiles.player.none")} />
      </Block>
    );
  const s = rows[Math.min(pick, rows.length - 1)]!;
  const rating = ratingOf(s.avg_rating);
  const season = sheet ? splitOf(sheet, "season") : null;
  const shots = season ? figureOf(season, "shots_total") : null;
  const onTarget = season ? figureOf(season, "shots_on_target") : null;
  const goalkeeper = positionKey(d.player.position) === "Goalkeeper";
  const keeper = season && sheet && goalkeeper;
  const saved = keeper ? (ratioOf(season, "save_pct")?.value ?? null) : null;
  const conceded = keeper ? (figureOf(season, "goals_conceded")?.total ?? null) : null;
  const saves = keeper ? (figureOf(season, "saves")?.total ?? null) : null;
  // what his sheets bring a moment later keeps its place meanwhile (UX-383): nothing moves, and a goalkeeper is not told «0 goles». A
  // season with the provider's rating has sheets; without it, what a goalkeeper let in is the score's
  const rated = rating !== null;
  const coming = !pending
    ? []
    : goalkeeper
      ? rated
        ? ["saves", "conceded", "savePct", "cleanSheets"]
        : ["conceded", "cleanSheets"]
      : rated
        ? ["shots", "onTarget"]
        : [];
  const wait = coming.map((key) => ({ key, value: null }));
  // what a match without the provider's sheets does not say is left out (UX-379): no «Tiros —», no «0 porterías a cero», no «valoración —»
  // (UX-558); nor how many matches he played in a league that mostly does not tell who did (UX-385)
  const figures: Array<{ key: string; value: string | null }> = [
    ...(s.apps !== null
      ? [
          { key: "apps", value: fmtInt(s.apps) },
          { key: "starts", value: fmtInt(s.starts) },
          { key: "minutes", value: fmtInt(s.minutes) },
          ...(rating !== null ? [{ key: "rating", value: localFixed(rating, 1) }] : []),
        ]
      : []),
    // a goalkeeper's own four (UX-358): his goals and shots would be four zeros
    ...(keeper && (saves !== null || conceded !== null)
      ? [
          ...(saves !== null ? [{ key: "saves", value: fmtInt(saves) }] : []),
          { key: "conceded", value: fmtInt(conceded) },
          ...(saved !== null ? [{ key: "savePct", value: localPct(saved / 100, 0) }] : []),
          { key: "cleanSheets", value: fmtInt(sheetSum(sheet.matches).cleanSheets) },
        ]
      : goalkeeper && pending
        ? wait
        : [
            { key: "goals", value: fmtInt(s.goals) },
            ...(s.apps !== null || s.assists !== null
              ? [{ key: "assists", value: fmtInt(s.assists) }]
              : []),
          ]),
    ...(goalkeeper ? [] : wait),
    ...(season && !keeper && (shots?.total ?? null) !== null
      ? [
          { key: "shots", value: fmtInt(shots?.total ?? null) },
          { key: "onTarget", value: fmtInt(onTarget?.total ?? null) },
        ]
      : []),
  ];
  return (
    <Block
      title={t("profiles.player.season")}
      testId="player-season-figures"
      aside={
        rows.length > 1 ? (
          <label className="inline-flex items-center">
            <span className="sr-only">{t("profiles.competition")}</span>
            <select
              value={Math.min(pick, rows.length - 1)}
              onChange={(e) => setPick(Number(e.target.value))}
              className="min-h-11 max-w-[14rem] truncate rounded-full border border-border bg-elevated px-3 text-sm font-medium"
              data-testid="player-season-pick"
            >
              {rows.map((r, i) => (
                <option key={`${r.competition}-${i}`} value={i}>
                  {r.competition}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <span className="text-caption text-muted-foreground">{s.competition}</span>
        )
      }
    >
      <dl
        className={cn(
          "grid gap-2",
          figures.length > 6
            ? "grid-cols-4 max-[339px]:-mx-2 max-[339px]:gap-1"
            : "grid-cols-3 sm:grid-cols-6",
        )}
      >
        {figures.map((f) => (
          <div
            key={f.key}
            className="flex min-w-0 flex-col-reverse justify-end rounded-xl border border-border bg-elevated px-0.5 py-2.5 text-center max-[339px]:px-0 sm:px-2"
          >
            <dt className="text-caption text-muted-foreground">
              {t(`playerprofile.fig.${f.key}`)}
            </dt>
            <dd
              className={cn(
                "numeric font-display text-lg font-semibold",
                f.key === "goals" && (s.goals ?? 0) > 0 ? "text-positive" : null,
              )}
            >
              {f.value ?? <Skeleton aria-hidden className="mx-auto my-1 h-5 w-9" />}
            </dd>
          </div>
        ))}
      </dl>
      <p className="text-caption text-muted-foreground">
        {[String(s.season), s.team].filter(Boolean).join(" · ")}
        {rating !== null ? ` · ${t("playerprofile.ratingNote")}` : ""}
      </p>
    </Block>
  );
}

/**
 * Minutes as bars (a darker one: from the bench) and a dot per goal over each match, oldest on the left. The drawing takes
 * the width of its box and is always 112 px high: scaled up from a phone's 320, it grew with the box (237 px at 1440).
 */
function FormChart({ points, label }: { points: FormPoint[]; label: string }) {
  const [box, W] = useBoxWidth<HTMLDivElement>(320);
  const H = 112;
  const slot = W / Math.max(points.length, 1);
  const bar = Math.min(28, slot * 0.6);
  const base = 104;
  const tall = 64;
  return (
    <div ref={box} className="w-full">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width="100%"
        height={H}
        className="block"
        role="img"
        aria-label={label}
        data-testid="player-form-chart"
      >
        <line x1="0" y1={base} x2={W} y2={base} className="stroke-border" strokeWidth="1" />
        {points.map((p, i) => {
          const h = Math.max(3, (Math.min(p.minutes ?? 0, 90) / 90) * tall);
          const x = i * slot + (slot - bar) / 2;
          const top = base - h;
          return (
            <g key={p.fixtureId}>
              <title>
                {[
                  t("profiles.player.against", { team: p.opponent ?? "—" }),
                  p.minutes !== null ? t("profiles.player.min", { n: p.minutes }) : null,
                  p.bench ? t("playerprofile.fromBench") : t("playerprofile.starter"),
                  p.goals > 0 ? t("profiles.player.goalsN", { count: p.goals }) : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </title>
              <rect
                x={x}
                y={top}
                width={bar}
                height={h}
                rx="4"
                className={p.bench ? "fill-border" : "fill-muted-foreground/70"}
              />
              {Array.from({ length: Math.min(p.goals, 3) }, (_, k) => (
                <circle
                  key={k}
                  cx={x + bar / 2}
                  cy={top - 9 - k * 12}
                  r="5"
                  className="fill-foreground stroke-card"
                  strokeWidth="2"
                />
              ))}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

/**
 * Lámina J02 «Forma»: his last 5 or 10 matches of every competition - with his shots and shots on target when the sheets of
 * every competition answer (BE-133); else minutes, starter or bench, and goals, from the player's page.
 */
function Form({ d, playerId }: { d: PlayerDetail; playerId: string }) {
  const [n, setN] = useState<5 | 10>(10);
  const sheets = usePlayerSheetAll(playerId);
  const every = sheets.data?.data ?? null;
  const all = every && isAll(every) && every.matches.length > 0 ? every : null;
  // without the provider's sheet of most of them (UX-379, UX-558), his minutes and his goals: a chart of shots would be empty
  const latest = all ? shotPoints(all, n) : null;
  const shots = latest && mostSay(latest, (p) => p.shots) ? latest : null;
  // what came to his goal, in place of the shots he does not take (UX-358)
  const goal = all && positionKey(d.player.position) === "Goalkeeper" ? keeperPoints(all, n) : null;
  const kept = goal?.some((p) => p.saves !== null || p.conceded !== null) ? goal : null;
  const keptSum = all && kept ? sheetSum(all.matches.slice(0, n)) : null;
  const points = formPoints(d.matches.data ?? [], n);
  if (!shots && !kept && points.length === 0) return null;
  const drawn = shots ?? (kept ? latest : null);
  const sum = drawn ? shotSummary(drawn) : formSummary(points);
  const shotSum = shots ? shotSummary(shots) : null;
  const line = [
    t("playerprofile.formAll"),
    t("playerprofile.minutesN", { n: fmtInt(sum.minutes) }),
    t("playerprofile.startsOf", { starts: sum.starts, played: sum.played }),
    keptSum ? null : t("profiles.player.goalsN", { count: sum.goals }),
    keptSum
      ? keeperText(keptSum.saves, keptSum.conceded, keptSum.cleanSheets)
      : shotSum && shotSum.shots !== null
        ? [
            t("playerprofile.sheet.shotsN", { count: shotSum.shots }),
            shotSum.onTarget !== null
              ? t("playerprofile.sheet.onTargetN", { n: shotSum.onTarget })
              : null,
          ]
            .filter(Boolean)
            .join(", ")
        : null,
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <Block
      title={t("playerprofile.form")}
      testId="player-form"
      aside={
        <div
          role="radiogroup"
          aria-label={t("playerprofile.formHowMany")}
          className="inline-flex rounded-full border border-border bg-card p-0.5"
        >
          {([5, 10] as const).map((k) => (
            <button
              key={k}
              type="button"
              role="radio"
              aria-checked={n === k}
              onClick={() => setN(k)}
              className={cn(
                "min-h-11 rounded-full px-4 text-sm font-semibold",
                n === k
                  ? "bg-primary/15 text-primary"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {t("playerprofile.lastN", { n: k })}
            </button>
          ))}
        </div>
      }
    >
      {sheets.isPending ? (
        // his sheets are on their way: their place, not the chart of minutes for a moment (UX-383)
        <Loading className="space-y-3" data-testid="player-form-coming">
          <Skeleton className="h-10 w-full sm:h-5 sm:w-4/5" />
          <Skeleton className="h-45 w-full" />
          <Skeleton className="h-10 w-4/5 sm:h-4 sm:w-3/5" />
        </Loading>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">{line}</p>
          {kept ? (
            <KeeperFormChart points={kept} label={line} />
          ) : shots ? (
            <ShotsFormChart points={shots} label={line} />
          ) : (
            <FormChart points={points} label={line} />
          )}
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-caption text-muted-foreground">
            {kept ? (
              <>
                {kept.some((p) => p.saves !== null) ? (
                  <li className="flex items-center gap-1.5">
                    <span aria-hidden className="h-3 w-3 rounded-sm bg-positive" />
                    {t("playerprofile.legendSaves")}
                  </li>
                ) : null}
                <li className="flex items-center gap-1.5">
                  <span aria-hidden className="h-3 w-3 rounded-sm bg-foreground" />
                  {t("playerprofile.legendConceded")}
                </li>
              </>
            ) : shots ? (
              <>
                <li className="flex items-center gap-1.5">
                  <span aria-hidden className="h-3 w-3 rounded-sm bg-muted-foreground/40" />
                  {t("playerprofile.legendShots")}
                </li>
                <li className="flex items-center gap-1.5">
                  <span aria-hidden className="h-3 w-3 rounded-sm bg-positive" />
                  {t("playerprofile.legendOnTarget")}
                </li>
              </>
            ) : null}
            <li className="flex items-center gap-1.5">
              <span aria-hidden className="h-3 w-3 rounded-sm bg-muted-foreground/70" />
              {t("playerprofile.legendStart")}
            </li>
            <li className="flex items-center gap-1.5">
              <span aria-hidden className="h-3 w-3 rounded-sm bg-border" />
              {t("playerprofile.legendBench")}
            </li>
            {kept ? null : (
              <li className="flex items-center gap-1.5">
                <span aria-hidden className="h-3 w-3 rounded-full bg-foreground" />
                {t("playerprofile.legendGoal")}
              </li>
            )}
          </ul>
        </>
      )}
      <p className="text-caption text-muted-foreground">{t("playerprofile.formHint")}</p>
    </Block>
  );
}

function Career({ d }: { d: PlayerDetail }) {
  const spells = d.club_history?.data ?? [];
  if (spells.length === 0) return <None text={t("profiles.player.careerNone")} />;
  return (
    <ol className="space-y-2" data-testid="player-career">
      {spells.map((s, i) => (
        <li
          key={`${s.provider_team_id}-${i}`}
          className="flex items-baseline justify-between gap-3 text-sm"
        >
          <span className="min-w-0">
            {s.team_id ? (
              <Link
                to="/teams/$teamId"
                params={{ teamId: String(s.team_id) }}
                className="font-semibold hover:text-primary"
              >
                {s.team ?? "—"}
              </Link>
            ) : (
              <span className="font-semibold">{s.team ?? "—"}</span>
            )}
          </span>
          {/* dates without a time: read in UTC, or a reader west of Greenwich sees the day before (UX-328) */}
          <span className="numeric shrink-0 text-caption text-muted-foreground">
            {s.valid_from ? formatDateYear(s.valid_from, "UTC") : "…"} –{" "}
            {s.valid_to ? formatDateYear(s.valid_to, "UTC") : t("profiles.player.now")}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** Resumen: his next match, the season in figures, the form and his clubs; on a wide screen the first and the last go beside the others. */
function SummaryTab({
  d,
  playerId,
  onTab,
}: {
  d: PlayerDetail;
  playerId: string;
  onTab: (v: PlayerTab) => void;
}) {
  const next: OrderedBlock[] = [
    { key: "next", order: 1, node: <PlayerNextMatch d={d} playerId={playerId} /> },
  ];
  // of a player whose league keeps no figures the season is one line: his next match leads the page, and is not beside almost nothing
  const figures = latestSeasonRows(d.seasons.data ?? []).length > 0;
  return (
    <OrderedColumns
      testId="player-summary"
      main={[
        ...(figures ? [] : next),
        { key: "season", order: 2, node: <SeasonFigures d={d} playerId={playerId} /> },
        { key: "form", order: 3, node: <Form d={d} playerId={playerId} /> },
      ]}
      side={[
        ...(figures ? next : []),
        {
          key: "clubs",
          order: 4,
          node: (
            <Block
              title={t("profiles.player.career")}
              aside={
                <button
                  type="button"
                  onClick={() => onTab("career")}
                  className="inline-flex min-h-11 min-w-11 items-center justify-end gap-1 text-sm font-semibold text-primary"
                >
                  {t("playerprofile.careerAll")}
                  <ChevronRight aria-hidden className="h-4 w-4" />
                </button>
              }
            >
              <Career d={d} />
            </Block>
          ),
        },
      ]}
    />
  );
}

/** The list from the player's page (all competitions): what Partidos shows when his sheets do not answer. */
function PlayedList({ d }: { d: PlayerDetail }) {
  const rows = playedMatches(d.matches.data ?? []);
  if (rows.length === 0)
    return (
      <Card className="p-4">
        <None text={t("profiles.player.none")} />
      </Card>
    );
  return (
    <Card className="p-2 sm:p-3">
      <ul className="divide-y divide-border" data-testid="player-matches">
        {rows.map((m) => {
          const rating = ratingOf(m.rating);
          const detail = [
            m.minutes !== null ? t("profiles.player.min", { n: m.minutes }) : null,
            m.substitute === null
              ? null
              : m.substitute
                ? t("playerprofile.fromBench")
                : t("playerprofile.starter"),
            m.goals ? t("profiles.player.goalsN", { count: m.goals }) : null,
            m.assists ? t("playerprofile.assistsN", { count: m.assists }) : null,
          ]
            .filter(Boolean)
            .join(" · ");
          return (
            <li key={m.fixture_id}>
              <Link
                to="/matches/$fixtureId"
                params={{ fixtureId: String(m.fixture_id) }}
                className="flex min-h-14 items-center gap-3 px-2 py-2.5 hover:text-primary"
              >
                <span className="min-w-0 flex-1">
                  <span className="block break-words text-caption text-muted-foreground">
                    {[formatDate(m.kickoff_at), m.competition].join(" · ")}
                  </span>
                  <span className="block break-words text-sm font-semibold leading-snug">
                    {t("profiles.player.against", { team: m.opponent ?? "—" })}
                  </span>
                  <span className="block break-words text-caption text-muted-foreground">
                    {detail}
                  </span>
                </span>
                {rating !== null ? <RatingBadge value={rating} /> : null}
                <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
              </Link>
            </li>
          );
        })}
      </ul>
      <p className="px-2 pb-1 pt-2 text-caption text-muted-foreground">
        {t("playerprofile.matchesHint")}
      </p>
    </Card>
  );
}

/** The columns of his seasons, each with its field. */
const SEASON_COLUMNS = [
  ["apps", "apps"],
  ["starts", "starts"],
  ["minutes", "minutes"],
  ["goals", "goals"],
  ["assists", "assists"],
  ["yellow", "yellow_cards"],
  ["red", "red_cards"],
  ["rating", "avg_rating"],
] as const;

/** Which competition a row is, while a phone goes through its columns (UX-465). */
const SEASON_NAME = "sticky left-0 z-[1] max-w-[9.5rem] bg-card pr-2 sm:max-w-none";

/** His seasons by competition, every count the API gives (the provider's rating, its own metric, as a mean); a column no season of his has is
 * left out (UX-385), as in his club's squad. */
function Seasons({ d }: { d: PlayerDetail }) {
  const rows = (d.seasons.data ?? []).slice(0, 16);
  if (rows.length === 0) return <None text={t("profiles.player.none")} />;
  const cols = SEASON_COLUMNS.filter(([, field]) => rows.some((s) => s[field] !== null));
  return (
    <div className="relative -mx-1 overflow-x-auto px-1">
      <table
        className={cn("w-full text-sm", cols.length > 5 && "min-w-[28rem]")}
        data-testid="player-seasons"
      >
        <thead>
          <tr className="text-left text-label text-subtle-foreground">
            <th scope="col" className={cn(SEASON_NAME, "py-1 font-medium")}>
              {t("profiles.competition")}
            </th>
            {cols.map(([c]) => (
              <th key={c} scope="col" className="py-1 pl-2 text-right font-medium">
                {t(`playerprofile.col.${c}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="numeric">
          {rows.map((s, i) => (
            <tr key={`${s.competition}-${s.season}-${i}`} className="border-t border-border">
              <th
                scope="row"
                className={cn(SEASON_NAME, "break-words py-1.5 text-left font-semibold")}
              >
                {s.competition}
                <span className="block text-caption font-normal text-muted-foreground">
                  {[s.season, s.team].filter(Boolean).join(" · ")}
                </span>
              </th>
              {cols.map(([c, field]) => {
                const rating = field === "avg_rating" ? ratingOf(s.avg_rating) : null;
                return (
                  <td key={c} className="py-1.5 pl-2 text-right">
                    {field !== "avg_rating"
                      ? fmtInt(s[field])
                      : rating !== null
                        ? localFixed(rating, 1)
                        : "—"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Lámina J03: a competition season's matches with his sheet (BE-126); the list he had before when the sheets do not answer. */
function MatchesTab({ d, playerId }: { d: PlayerDetail; playerId: string }) {
  return (
    <SheetMatches
      playerId={playerId}
      position={positionKey(d.player.position)}
      fallback={<PlayedList d={d} />}
    />
  );
}

/** What Estadísticas shows, one part at a time on a phone and a tablet - one under another they were seven screens -; at the desk, all of it. */
const STATS_VIEWS = ["figures", "rank", "splits", "last", "seasons"] as const;
type StatsView = (typeof STATS_VIEWS)[number];

/**
 * Estadísticas: lámina J04 with his sheets (BE-126), the rates per 90 on his position's distribution (EA-103, with
 * FBI_STATS_V2) and his seasons in full.
 */
function StatsTab({
  d,
  playerId,
  statsV2,
}: {
  d: PlayerDetail;
  playerId: string;
  statsV2: boolean;
}) {
  const [view, setView] = useState<StatsView>("figures");
  const views = STATS_VIEWS.filter((v) => statsV2 || (v !== "rank" && v !== "last"));
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <ChipGroup<StatsView>
        label={t("playerprofile.viewLabel")}
        value={view}
        onChange={setView}
        testId="player-stats-views"
        className="relative lg:hidden max-sm:-mx-4 max-sm:flex-nowrap max-sm:overflow-x-auto max-sm:px-4 max-sm:py-1 max-sm:[scrollbar-width:none] max-sm:[&>button]:shrink-0"
        options={views.map((v) => ({ value: v, label: t(`playerprofile.view.${v}`) }))}
      />
      <SheetStats
        playerId={playerId}
        position={positionKey(d.player.position)}
        view={view === "figures" || view === "splits" ? view : null}
      />
      {statsV2 ? (
        <PlayerStatsHub
          playerId={playerId}
          view={view === "rank" || view === "last" ? view : null}
        />
      ) : null}
      <div className={cn("min-w-0", view !== "seasons" && "max-lg:hidden")}>
        <Block title={t("playerprofile.byCompetition")}>
          <Seasons d={d} />
          {d.seasons.data?.some((s) => s.avg_rating !== null) ? (
            <p className="text-caption text-muted-foreground">{t("playerprofile.ratingNote")}</p>
          ) : null}
        </Block>
      </div>
    </div>
  );
}

function Transfers({ d }: { d: PlayerDetail }) {
  const locale = getLocale() === "en" ? "en" : "es";
  const rows = moves((d.transfers?.data ?? []).filter((x) => x.team_in || x.team_out));
  if (rows.length === 0) return <None text={t("playerprofile.transfersNone")} />;
  return (
    <ol className="space-y-2.5" data-testid="player-transfers">
      {rows.slice(0, 12).map((x, i) => {
        const kind = transferType(x.type);
        const how =
          kind === "fee" && x.type
            ? feeLabel(x.type, locale)
            : kind && kind !== "fee"
              ? t(`playerprofile.transferType.${kind}`)
              : null;
        return (
          <li key={`${x.transfer_date}-${i}`} className="text-sm">
            <span className="block font-semibold">
              {t("playerprofile.transferLine", {
                from: x.team_out ?? "—",
                to: x.team_in ?? "—",
              })}
            </span>
            <span className="block text-caption text-muted-foreground">
              {[x.transfer_date ? formatDateYear(x.transfer_date, "UTC") : null, how]
                .filter(Boolean)
                .join(" · ")}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function Trophies({ d }: { d: PlayerDetail }) {
  const [all, setAll] = useState(false);
  const rows = trophyRows(d.trophies?.data ?? []);
  if (rows.length === 0) return <None text={t("playerprofile.trophiesNone")} />;
  const shown = all ? rows : rows.slice(0, TROPHIES_SHOWN);
  return (
    <>
      <ul className="space-y-2" data-testid="player-trophies">
        {shown.map((x, i) => {
          const place = trophyPlace(x.place);
          return (
            <li
              key={`${x.league}-${x.season}-${i}`}
              className="flex items-baseline justify-between gap-3 text-sm"
            >
              <span className="min-w-0">
                <span className="font-semibold">{x.league}</span>
                {x.season ? (
                  <span className="text-caption text-muted-foreground"> · {x.season}</span>
                ) : null}
              </span>
              {place ? (
                <span className="shrink-0 text-caption text-muted-foreground">
                  {t(`playerprofile.trophyPlace.${place}`)}
                </span>
              ) : null}
            </li>
          );
        })}
      </ul>
      {rows.length > shown.length ? (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="tap-y relative text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          data-testid="player-trophies-all"
        >
          {t("common.seeAll")}
        </button>
      ) : null}
    </>
  );
}

/** Trayectoria: his seasons one by one (UX-566), and his clubs, transfers, honours, injuries and caps. */
function CareerTab({ d, playerId }: { d: PlayerDetail; playerId: string }) {
  const p = d.player;
  const caps = (d.national_caps?.data ?? []).filter((c) => c.appeared === true);
  const nation = countryFromEnglish(p.national_team ?? p.nationality) ?? p.national_team ?? "";
  const career = useCareer(playerId);
  // told season by season, they are not told again with the matches held here alone: that would be two numbers of the same (UX-566)
  const capsTold = linesOf(career?.seasons ?? [], true).length > 0;
  return (
    <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
      <div className="min-w-0 empty:hidden lg:col-span-2">
        {career ? (
          <CareerSeasonsView career={career} keeper={positionKey(p.position) === "Goalkeeper"} />
        ) : null}
      </div>
      <Block title={t("playerprofile.clubs")}>
        <Career d={d} />
      </Block>
      <Block title={t("playerprofile.transfers")}>
        <Transfers d={d} />
      </Block>
      <Block title={t("playerprofile.trophies")}>
        <Trophies d={d} />
      </Block>
      <Block title={ts("matchsheets.availability.history")} testId="player-injuries-block">
        <Injuries d={d} />
      </Block>
      {capsTold ? null : (
        <Block title={t("profiles.player.caps")} testId="player-caps">
          <p className="text-sm">
            {caps.length > 0
              ? t("profiles.player.capsN", {
                  count: caps.length,
                  team: nation,
                  // since the first one there is: it is not his whole career with them
                  year: Math.min(...caps.map((c) => new Date(c.kickoff_at).getUTCFullYear())),
                })
              : t("profiles.player.capsNone")}
          </p>
        </Block>
      )}
    </div>
  );
}

export function PlayerPage({ playerId }: { playerId: string }) {
  const open = useAuth().user?.profiles === true;
  const { stats: statsV2 } = useStatsSwitches();
  const search = useSearch({ strict: false }) as { tab?: PlayerTab };
  const navigate = useNavigate();
  const tab = search.tab ?? "summary";
  // a link that opens on them brings them with the profile, not after it
  useEffect(() => {
    if (tab === "stats") bringAhead(PlayerStatsHub);
  }, [tab]);
  const q = useQuery({ ...live.player(playerId), enabled: open });
  // what his Resumen draws besides, asked for with him and not after him
  useAhead(
    playerId,
    [
      live.playerMatches(playerId),
      live.playerMatchesAll(playerId, ALL_LIMIT),
      playerNextApi.profile(playerId),
    ],
    open && tab === "summary",
  );
  const light = useQuery({ ...playerNextApi.profile(playerId), enabled: open && q.isPending });
  const header = q.isPending ? light.data?.data?.player?.header : undefined;
  const who = header ? whoHeIs(header) : null;
  useNamedTab(q.data?.data?.player.name ?? header?.name);
  if (!open)
    return (
      <Card className="p-4">
        <EmptyState page title={t("profiles.closed")} />
      </Card>
    );
  if (q.isPending && !who) return <SkeletonCards count={3} />;
  const none = (
    <MissingPage title={t("profiles.player.missing")} to="/teams" list={t("nav.teams")} />
  );
  if (q.isError)
    return missing(q.error) ? (
      none
    ) : (
      <Card>
        <ErrorState page error={q.error} onRetry={() => void q.refetch()} />
      </Card>
    );
  const d = q.isPending ? who?.d : q.data.data;
  if (!d) return none;
  const go = (v: PlayerTab) =>
    void navigate({
      to: ".",
      search: (v === "summary" ? {} : { tab: v }) as never,
      replace: true,
    });
  return (
    <OfSide side={d.player.team}>
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-5" data-testid="player-page">
        <Header d={d} age={who?.age ?? null} />
        <PlayerTabs value={tab} onChange={go} />
        <div
          id="player-tab-panel"
          role="tabpanel"
          aria-labelledby={`player-tab-${tab}`}
          data-testid={`player-panel-${tab}`}
          className="min-w-0"
        >
          {q.isPending ? (
            <SkeletonCards count={2} />
          ) : tab === "matches" ? (
            <MatchesTab d={d} playerId={playerId} />
          ) : tab === "stats" ? (
            <StatsTab d={d} playerId={playerId} statsV2={statsV2} />
          ) : tab === "career" ? (
            <CareerTab d={d} playerId={playerId} />
          ) : (
            <SummaryTab d={d} playerId={playerId} onTab={go} />
          )}
        </div>
      </div>
    </OfSide>
  );
}

/** A profile that does not exist answers 404: said as such, not as an error to retry. */
function missing(error: unknown): boolean {
  return error instanceof LiveApiError && error.status === 404;
}
