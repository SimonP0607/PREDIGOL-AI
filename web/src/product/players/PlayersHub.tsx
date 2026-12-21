/**
 * «Jugadores», the tab beside «Equipos» (módulo Jugadores, fase 3; lámina J01, approved by the owner on 18-dic-2026; UX-339), behind
 * FBI_PLAYERS_HUB. Made only of what the API gives today:
 * - filters: competition, team, position and nationality;
 * - a search by name (GET /players?q);
 * - the leaders of the competition: the provider's goals, assists and yellow cards, and PrediGol's shots, shots on target, key
 *   passes, dribbles and mean rating from the match sheets (BE-127), in «Total · Por 90 minutos» (450 minutes or more);
 * - a team's squad as a table that sorts by column (GET /players?team_id).
 * J01's «Destacados de la fecha» and the table «Explorar» of a whole competition wait for their data (no endpoint yet): they are
 * not drawn. No photo (the monogram stays until the lawyer answers), no medical detail and no probability of a player.
 */
import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ArrowDown, ChevronRight, Search, Trophy } from "lucide-react";
import { Segmented } from "@/components/ui/segmented";
import { fieldVariants } from "@/components/ui/field";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { getLocale, intlTag } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { countryFromEnglish } from "@/product/matches/country";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, SkeletonCards } from "@/product/shared/States";
import { t as tp } from "@/product/teams/profileText";
import type { PositionKey } from "@/product/teams/playerTabs";
import { positionKey } from "@/product/teams/playerTabs";
import { playersHubApi } from "./hubApi";
import {
  filterPlayers,
  formatValue,
  hubCompetitions,
  hubLists,
  isProviderKind,
  nationalities,
  sortSquad,
  squadFigure,
  type HubList,
  type HubMode,
  type LeaderKind,
  type SquadSort,
} from "./hubModel";
import { t } from "./hubText";

export interface HubSearch {
  c?: number | undefined;
  team?: number | undefined;
}

const POSITIONS: readonly PositionKey[] = ["Goalkeeper", "Defender", "Midfielder", "Attacker"];
const SHOWN = 5;
const SELECT = cn(fieldVariants(), "min-h-11 w-full pr-8 text-sm");

function useDebounced(value: string, ms = 300): string {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setV(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return v;
}

function nationLabel(english: string): string {
  return countryFromEnglish(english) ?? english;
}

function Monogram({ name }: { name: string }) {
  const letters = name
    .split(/[\s.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");
  return (
    <span
      aria-hidden
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-elevated text-caption font-semibold text-muted-foreground"
    >
      {letters || "·"}
    </span>
  );
}

function PlayerLink({
  id,
  className,
  children,
}: {
  id: number | null;
  className?: string;
  children: React.ReactNode;
}) {
  if (id === null) return <span className={className}>{children}</span>;
  return (
    <Link
      to="/players/$playerId"
      params={{ playerId: String(id) }}
      className={cn(className, "hover:text-primary")}
    >
      {children}
    </Link>
  );
}

// ── the leaders ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

export function LeadersBlock({
  lists,
  minMinutes,
  season,
  matches,
  footer,
}: {
  lists: readonly HubList[];
  minMinutes: number;
  season: number | null;
  matches: number | null;
  footer: readonly string[];
}) {
  const [kind, setKind] = useState<LeaderKind | null>(null);
  const [all, setAll] = useState(false);
  const shown = lists.find((l) => l.kind === kind) ?? lists[0];
  const locale = intlTag();
  if (!shown) return null;
  const rows = all ? shown.entries : shown.entries.slice(0, SHOWN);
  return (
    <>
      {season !== null || matches !== null ? (
        <p className="text-caption text-subtle-foreground" data-testid="hub-leaders-season">
          {[
            season !== null ? t("playershub.leaders.season", { season }) : null,
            matches !== null ? t("playershub.leaders.matches", { n: matches }) : null,
          ]
            .filter(Boolean)
            .join(" · ")}
        </p>
      ) : null}
      {lists.length > 1 ? (
        <div className="-mx-1 overflow-x-auto px-1 [scrollbar-width:none]">
          <Segmented<LeaderKind>
            full={false}
            className="min-w-max"
            value={shown.kind}
            onChange={(k) => {
              setKind(k);
              setAll(false);
            }}
            label={t("playershub.leaders.choose")}
            testId="hub-leader-kinds"
            options={lists.map((l) => ({
              value: l.kind,
              label: t(`playershub.leaders.kind.${l.kind}`),
            }))}
          />
        </div>
      ) : null}
      <ol className="divide-y divide-border" data-testid="hub-leaders-list" data-kind={shown.kind}>
        {rows.map((e) => (
          <li
            key={`${e.rank}-${e.playerId ?? e.name}`}
            className="flex min-h-12 items-center gap-3 py-1.5"
          >
            <span className="numeric w-6 shrink-0 text-caption text-muted-foreground">
              {e.rank}
            </span>
            <Monogram name={e.name} />
            <PlayerLink id={e.playerId} className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold">{e.name}</span>
              <span className="block truncate text-caption text-muted-foreground">
                {[
                  e.team,
                  e.minutes !== null
                    ? t("playershub.leaders.minutes", {
                        n: new Intl.NumberFormat(locale).format(e.minutes),
                      })
                    : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </PlayerLink>
            <span className="numeric shrink-0 text-base font-bold" data-testid="hub-leader-value">
              {formatValue(e.value, shown.mode, locale)}
            </span>
          </li>
        ))}
      </ol>
      {shown.entries.length > SHOWN ? (
        <button
          type="button"
          onClick={() => setAll((v) => !v)}
          aria-expanded={all}
          data-testid="hub-leaders-more"
          className="inline-flex min-h-9 items-center gap-1 self-start rounded-md text-sm font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:min-h-11"
        >
          {all
            ? t("playershub.leaders.fewer")
            : t("playershub.leaders.more", { n: shown.entries.length })}
        </button>
      ) : null}
      <div
        className="space-y-1 text-caption text-subtle-foreground"
        data-testid="hub-leaders-notes"
      >
        <p>
          {t("playershub.leaders.ties")}{" "}
          {minMinutes > 0 ? t("playershub.leaders.per90Rule", { n: minMinutes }) : null}
        </p>
        {isProviderKind(shown.kind) ? <p>{t("playershub.leaders.providerOnly")}</p> : null}
        {footer.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>
    </>
  );
}

function Leaders({ competitionId }: { competitionId: number }) {
  const [mode, setMode] = useState<HubMode>("total");
  const reference = useQuery(live.competitionReference(String(competitionId)));
  const season = reference.data?.data?.season;
  const computed = useQuery({
    ...playersHubApi.leaders(competitionId, season),
    enabled: !reference.isPending,
  });
  const providerLists =
    reference.data?.data?.leaders.status === "ok" ? reference.data.data.leaders.data : [];
  const out = computed.data?.data ?? null;
  const missing = computed.error instanceof LiveApiError && computed.error.status === 404;
  const lists = hubLists(mode, providerLists, out?.lists ?? []);
  const pending = reference.isPending || (computed.isPending && computed.fetchStatus !== "idle");
  const noSheets = missing || (out !== null && out.matches === 0);
  return (
    <Card className="space-y-3 p-4 sm:p-5" data-testid="hub-leaders">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-subheading">
          <span className="text-subtle-foreground">
            <Trophy className="h-4 w-4" />
          </span>
          {t("playershub.leaders.title")}
        </h2>
        {!noSheets ? (
          <Segmented<HubMode>
            full={false}
            value={mode}
            onChange={setMode}
            label={t("playershub.leaders.mode")}
            testId="hub-leaders-mode"
            options={[
              { value: "total", label: t("playershub.leaders.total") },
              { value: "per90", label: t("playershub.leaders.per90") },
            ]}
          />
        ) : null}
      </div>
      {pending ? (
        <SkeletonCards count={1} />
      ) : lists.length === 0 ? (
        <p className="text-sm text-muted-foreground" data-testid="hub-leaders-empty">
          {noSheets ? t("playershub.leaders.none") : t("playershub.leaders.empty")}
        </p>
      ) : (
        <LeadersBlock
          key={`${competitionId}-${mode}`}
          lists={lists}
          minMinutes={out?.min_minutes ?? 0}
          season={out?.season ?? season ?? null}
          matches={out?.matches ?? null}
          footer={
            out
              ? [out.rule, out.rating_label, out.source]
              : noSheets
                ? [t("playershub.leaders.noneMore")]
                : []
          }
        />
      )}
    </Card>
  );
}

// ── a list of players: the search's answers or a team's squad ──────────────────────────────────────────────────────────────

const SORTS: readonly SquadSort[] = ["apps", "minutes", "goals", "assists", "rating"];

function figureText(p: PlayerSummary, col: SquadSort, locale: string): string {
  const v = squadFigure(p, col);
  if (v === null) return "—";
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: col === "rating" ? 1 : 0,
    maximumFractionDigits: col === "rating" ? 1 : 0,
  }).format(v);
}

export function SquadTable({ team, players }: { team: string; players: readonly PlayerSummary[] }) {
  const [col, setCol] = useState<SquadSort>("minutes");
  const locale = intlTag();
  const sorted = useMemo(() => sortSquad(players, col), [players, col]);
  return (
    <section aria-labelledby="hub-squad-title" className="space-y-2" data-testid="hub-squad">
      <div className="flex items-baseline justify-between gap-3">
        <h2 id="hub-squad-title" className={SECTION_TITLE}>
          {t("playershub.squad.title", { team })}
        </h2>
        <span className="numeric text-caption text-subtle-foreground">
          {t("playershub.squad.count", { n: players.length })}
        </span>
      </div>
      <div className="card-surface overflow-x-auto rounded-card" data-testid="hub-squad-scroll">
        <table className="w-full min-w-[34rem] border-collapse text-sm">
          <thead>
            <tr className="border-b border-border text-caption text-muted-foreground">
              <th
                scope="col"
                className="sticky left-0 z-10 bg-card px-3 py-2 text-left font-medium"
              >
                {t("playershub.squad.player")}
              </th>
              {SORTS.map((c) => (
                <th
                  key={c}
                  scope="col"
                  aria-sort={col === c ? "descending" : "none"}
                  className="px-2 py-1 text-right font-medium"
                >
                  <button
                    type="button"
                    onClick={() => setCol(c)}
                    aria-label={t("playershub.squad.sortBy", { col: t(`playershub.squad.${c}`) })}
                    data-testid={`hub-sort-${c}`}
                    className={cn(
                      "inline-flex min-h-9 items-center gap-0.5 rounded-md px-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:min-h-11",
                      col === c && "font-semibold text-foreground",
                    )}
                  >
                    {t(`playershub.squad.${c}`)}
                    {col === c ? <ArrowDown aria-hidden className="h-3 w-3" /> : null}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {sorted.map((p) => {
              const pos = positionKey(p.position);
              return (
                <tr key={p.id} data-testid="hub-squad-row">
                  <th
                    scope="row"
                    className="sticky left-0 z-10 max-w-[11rem] bg-card px-3 py-2 text-left font-normal"
                  >
                    <PlayerLink id={p.id} className="block min-w-0">
                      <span className="block truncate font-semibold">{p.name}</span>
                      <span className="block truncate text-caption text-muted-foreground">
                        {pos ? tp(`playerprofile.position.${pos}`) : "—"}
                      </span>
                    </PlayerLink>
                  </th>
                  {SORTS.map((c) => (
                    <td key={c} className="numeric px-3 py-2 text-right">
                      {figureText(p, c, locale)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-caption text-subtle-foreground">{t("playershub.squad.legend")}</p>
    </section>
  );
}

function PlayerRows({ players }: { players: readonly PlayerSummary[] }) {
  return (
    <ul className="card-surface divide-y divide-border rounded-card" data-testid="hub-results">
      {players.slice(0, 30).map((p) => {
        const pos = positionKey(p.position);
        return (
          <li key={p.id}>
            <Link
              to="/players/$playerId"
              params={{ playerId: String(p.id) }}
              className="flex min-h-12 items-center gap-3 px-4 py-2.5 hover:bg-elevated"
            >
              <Monogram name={p.name} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold">{p.name}</span>
                <span className="block truncate text-caption text-muted-foreground">
                  {[
                    p.team,
                    pos ? tp(`playerprofile.position.${pos}`) : null,
                    p.nationality ? nationLabel(p.nationality) : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

// ── the tab ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────

export function PlayersHub({
  search,
  onSearch,
}: {
  search: HubSearch;
  onSearch: (next: HubSearch) => void;
}) {
  const [q, setQ] = useState("");
  const [position, setPosition] = useState<PositionKey | "all">("all");
  const [nationality, setNationality] = useState("all");
  const term = useDebounced(q.trim());
  const comps = useQuery(live.competitions);
  const options = useMemo(() => hubCompetitions(comps.data?.data ?? []), [comps.data]);
  const competitionId =
    search.c !== undefined && options.some((c) => c.id === search.c) ? search.c : options[0]?.id;
  const detail = useQuery({
    ...live.competition(String(competitionId ?? 0)),
    enabled: competitionId !== undefined,
  });
  const teams = useMemo(
    () =>
      [...(detail.data?.data?.teams ?? [])].sort((a, b) =>
        a.name.localeCompare(b.name, getLocale()),
      ),
    [detail.data],
  );
  const teamId = teams.some((x) => x.id === search.team) ? search.team : undefined;
  const found = useQuery({ ...live.players({ q: term }), enabled: term.length >= 2 });
  const squad = useQuery({
    ...live.players({ team_id: teamId }),
    enabled: teamId !== undefined && term.length < 2,
  });
  const searched = found.data?.data;
  const squadData = squad.data?.data;
  const listed = useMemo<readonly PlayerSummary[]>(
    () => (term.length >= 2 ? (searched ?? []) : teamId !== undefined ? (squadData ?? []) : []),
    [term, teamId, searched, squadData],
  );
  const nations = useMemo(() => nationalities(listed, nationLabel), [listed]);
  const filtered = filterPlayers(listed, { position, nationality });
  const teamName = teams.find((x) => x.id === teamId)?.name ?? "";
  return (
    <div className="flex flex-col gap-5" data-testid="players-hub">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" data-testid="hub-filters">
        <label className="col-span-2 block min-w-0">
          <span className="mb-1 block text-caption text-muted-foreground">
            {t("playershub.filters.competition")}
          </span>
          <select
            className={SELECT}
            value={competitionId ?? ""}
            onChange={(e) => onSearch({ c: Number(e.target.value) })}
            data-testid="hub-competition"
            disabled={options.length === 0}
          >
            {options.map((c) => (
              <option key={c.id} value={c.id}>
                {c.country ? `${countryFromEnglish(c.country) ?? c.country} · ${c.name}` : c.name}
              </option>
            ))}
          </select>
        </label>
        <label className="col-span-2 block min-w-0">
          <span className="mb-1 block text-caption text-muted-foreground">
            {t("playershub.filters.team")}
          </span>
          <select
            className={SELECT}
            value={teamId ?? ""}
            onChange={(e) =>
              onSearch({
                c: competitionId,
                team: e.target.value ? Number(e.target.value) : undefined,
              })
            }
            data-testid="hub-team"
          >
            <option value="">{t("playershub.filters.teamAll")}</option>
            {teams.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block min-w-0">
          <span className="mb-1 block text-caption text-muted-foreground">
            {t("playershub.filters.position")}
          </span>
          <select
            className={SELECT}
            value={position}
            onChange={(e) => setPosition(e.target.value as PositionKey | "all")}
            data-testid="hub-position"
          >
            <option value="all">{t("playershub.filters.positionAll")}</option>
            {POSITIONS.map((p) => (
              <option key={p} value={p}>
                {tp(`playerprofile.position.${p}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="block min-w-0">
          <span className="mb-1 block text-caption text-muted-foreground">
            {t("playershub.filters.nationality")}
          </span>
          <select
            className={SELECT}
            value={nationality}
            onChange={(e) => setNationality(e.target.value)}
            data-testid="hub-nationality"
            disabled={nations.length === 0}
          >
            <option value="all">{t("playershub.filters.nationalityAll")}</option>
            {nations.map((n) => (
              <option key={n.value} value={n.value}>
                {n.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="relative block">
        <span className="sr-only">{t("playershub.search")}</span>
        <Search
          aria-hidden
          className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-subtle-foreground"
        />
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={t("playershub.search")}
          data-testid="hub-search"
          className={cn(fieldVariants(), "pl-11")}
        />
      </label>
      {term.length >= 2 ? (
        <section aria-label={t("playershub.results")} className="space-y-2">
          {found.isPending ? (
            <SkeletonCards count={1} />
          ) : listed.length === 0 ? (
            <p className="text-sm text-muted-foreground" data-testid="hub-none">
              {t("playershub.none", { q: term })}
            </p>
          ) : filtered.length === 0 ? (
            <p className="text-sm text-muted-foreground" data-testid="hub-none-filtered">
              {t("playershub.noneFiltered")}
            </p>
          ) : (
            <PlayerRows players={filtered} />
          )}
        </section>
      ) : teamId === undefined ? (
        <p className="text-sm text-muted-foreground" data-testid="hub-hint">
          {t("playershub.hint")}
        </p>
      ) : null}
      {competitionId !== undefined ? (
        <Leaders key={competitionId} competitionId={competitionId} />
      ) : comps.isPending ? (
        <SkeletonCards count={1} />
      ) : null}
      {term.length < 2 && teamId !== undefined ? (
        squad.isPending ? (
          <SkeletonCards count={2} />
        ) : listed.length === 0 ? (
          <Card className="p-4">
            <p className="text-sm text-muted-foreground">{t("playershub.squad.none")}</p>
          </Card>
        ) : filtered.length === 0 ? (
          <p className="text-sm text-muted-foreground" data-testid="hub-none-filtered">
            {t("playershub.noneFiltered")}
          </p>
        ) : (
          <SquadTable team={teamName} players={filtered} />
        )
      ) : null}
      <p className="text-caption text-subtle-foreground">{t("playershub.updated")}</p>
    </div>
  );
}
