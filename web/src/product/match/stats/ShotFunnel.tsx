/**
 * «Qué hicieron con sus tiros» and «Desde dónde tiraron» (plan PM, PM-10-01, OP-22, lámina I01 «M01»; FE-005): what a team made of its
 * shots, and where it took them from - inside or outside the box, the only two zones there are. Drawn only with
 * `FBI_MATCH_SHOT_FUNNEL` on and team statistics of level B or better (the page decides: `StatsTab`).
 *
 * Each card is an `EvidenceChart` (PM-10-06): its level (E1, descriptive: one match) and its sentence for a screen reader, which also
 * gets the figures as sentences. Every number of the drawing is written beside it, so it carries no table of its own (UX-505).
 */
import type { ReactNode } from "react";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import { TeamName } from "@/components/football/Logos";
import type { Side } from "@/lib/api/v1/types_center";
import { localInt } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { fmtDecimal, type StatRow } from "../model";
import { StatBars, TeamsLegend } from "../ui";
import { t } from "./matchvizText";
import {
  SHOT_FUNNEL_REVIEW,
  share,
  xgPerShot,
  type ShotFunnel as Funnel,
  type ShotZones,
} from "./shots";

export interface FunnelTeams {
  home: { name: string; logo_url?: string | null | undefined };
  away: { name: string; logo_url?: string | null | undefined };
}

function pctText(v: number | null): string | null {
  return v === null ? null : `${localInt(v)}\u00a0%`;
}

/** «Embudo de remate»: shots, on target and goals of each side, each step against the side's own shots. */
export function ShotFunnelCard({ funnel, teams }: { funnel: Funnel; teams: FunnelTeams }) {
  const steps = [
    { key: "shots", home: funnel.home.shots, away: funnel.away.shots },
    { key: "onTarget", home: funnel.home.onTarget, away: funnel.away.onTarget },
    { key: "goals", home: funnel.home.goals, away: funnel.away.goals },
  ] as const;
  const rows: StatRow[] = steps.map((s) => ({
    key: s.key,
    format: "int",
    home: s.home,
    away: s.away,
  }));
  const whole = (side: Side) => funnel[side].shots;
  const own = funnel.ownGoals.home + funnel.ownGoals.away;
  const aria = (side: Side) =>
    t("matchviz.funnel.aria", {
      team: teams[side].name,
      shots: localInt(funnel[side].shots),
      onTarget: localInt(funnel[side].onTarget),
      goals: localInt(funnel[side].goals),
    });
  return (
    <EvidenceChart
      testId="shot-funnel"
      title={t("matchviz.funnel.title")}
      evidence="E1"
      reading={{
        kind: "match",
        subject: t("matchviz.funnel.subject", { home: teams.home.name, away: teams.away.name }),
        n: 1,
        minSample: 1,
      }}
      review={SHOT_FUNNEL_REVIEW}
    >
      <div className="space-y-4">
        <TeamsLegend home={teams.home} away={teams.away} />
        <ul className="sr-only">
          <li>{aria("home")}</li>
          <li>{aria("away")}</li>
        </ul>
        <div aria-hidden>
          <StatBars
            rows={rows}
            labelOf={(r) => t(`matchviz.funnel.${r.key}`)}
            widthOf={(r, side) => share(r[side] ?? 0, whole(side)) ?? 0}
            noteOf={(r, side) => pctText(share(r[side] ?? 0, whole(side)))}
          />
        </div>
        <p className="text-caption text-muted-foreground">{t("matchviz.funnel.note")}</p>
        {own > 0 ? (
          <p className="text-caption text-muted-foreground" data-testid="shot-funnel-own-goals">
            {t("matchviz.funnel.ownGoals", { count: localInt(own) })}
          </p>
        ) : null}
        {funnel.goalsFrom === "score" ? (
          <p className="text-caption text-muted-foreground" data-testid="shot-funnel-from-score">
            {t("matchviz.funnel.goalsFromScore")}
          </p>
        ) : null}
      </div>
    </EvidenceChart>
  );
}

/** « · 91 %» beside its word; on the narrowest phones under it, without a dot left hanging at the end of the line above (UX-642). */
function ZonePct({ value }: { value: number | null }) {
  if (value === null) return null;
  return (
    <>
      <span className="max-[359px]:hidden"> · </span>
      {/* the figure and its sign never split across lines (PM-14-11: «56» / «%» at 390 px) */}
      <span className="whitespace-nowrap max-[359px]:block">{`${localInt(value)}\u00a0%`}</span>
    </>
  );
}

/** One side's two zones: the area as an inner box (inside), the rest around it (outside). */
function ZoneBox({
  side,
  team,
  inside,
  outside,
}: {
  side: Side;
  team: FunnelTeams["home"];
  inside: number;
  outside: number;
}) {
  const total = inside + outside;
  const inPct = share(inside, total);
  const outPct = share(outside, total);
  const insideLeads = inside >= outside;
  return (
    <div
      data-side={side}
      className="min-w-0 space-y-2 rounded-xl border border-border bg-elevated/30 p-3"
    >
      <TeamName
        name={team.name}
        logo={team.logo_url}
        size={18}
        strong
        wrap
        yields
        className="min-w-0 text-xs"
      />
      <p className="sr-only">
        {t("matchviz.zones.aria", {
          team: team.name,
          inside: localInt(inside),
          insidePct: localInt(inPct ?? 0),
          outside: localInt(outside),
          outsidePct: localInt(outPct ?? 0),
        })}
      </p>
      <div aria-hidden className="rounded-lg border border-border-strong px-2 pb-2 pt-0">
        <div
          className={cn(
            "mx-auto -mt-px w-11/12 rounded-b-md border px-1 py-2 text-center",
            side === "home" ? "border-primary/70 bg-primary/12" : "border-info/70 bg-info-soft",
            insideLeads ? "border-2" : "border",
          )}
        >
          <span className="numeric block text-lg font-bold leading-tight">{localInt(inside)}</span>
          <span className="block text-caption text-foreground-soft">
            {t("matchviz.zones.inside")}
            <ZonePct value={inPct} />
          </span>
        </div>
        <div className="pt-2 text-center">
          <span className="numeric block text-lg font-bold leading-tight">{localInt(outside)}</span>
          <span className="block text-caption text-foreground-soft">
            {t("matchviz.zones.outside")}
            <ZonePct value={outPct} />
          </span>
        </div>
      </div>
    </div>
  );
}

function FigureRow({ label, home, away }: { label: string; home: string; away: string }) {
  return (
    <li className="flex items-baseline justify-between gap-2 border-b border-border/60 py-2 last:border-0">
      <span className="numeric w-14 shrink-0 text-sm font-semibold">{home}</span>
      <span className="min-w-0 text-center text-[0.8125rem] text-muted-foreground">{label}</span>
      <span className="numeric w-14 shrink-0 text-right text-sm font-semibold">{away}</span>
    </li>
  );
}

/** «Zona de remate · 2 zonas»: inside and outside the box per side, with blocked shots and xG where the provider gave them. */
export function ShotZonesCard({
  zones,
  teams,
  shots,
}: {
  zones: ShotZones;
  teams: FunnelTeams;
  /** The sides' shots, for xG per shot (from the funnel when it is drawn). */
  shots?: { home: number; away: number } | undefined;
}) {
  const { home, away } = zones;
  const blocked = home.blocked !== null && away.blocked !== null;
  const xg = home.xg !== null && away.xg !== null;
  const total = (s: "home" | "away") => shots?.[s] ?? zones[s].inside + zones[s].outside;
  const perShot = (s: "home" | "away") => xgPerShot(zones[s].xg, total(s));
  const figures: { key: string; label: string; home: string; away: string }[] = [];
  if (blocked)
    figures.push({
      key: "blocked",
      label: t("matchviz.zones.blocked"),
      home: localInt(home.blocked ?? 0),
      away: localInt(away.blocked ?? 0),
    });
  if (xg) {
    figures.push({
      key: "xg",
      label: t("matchviz.zones.xg"),
      home: fmtDecimal(home.xg, 2),
      away: fmtDecimal(away.xg, 2),
    });
    const ph = perShot("home");
    const pa = perShot("away");
    if (ph !== null && pa !== null)
      figures.push({
        key: "xgPerShot",
        label: t("matchviz.zones.xgPerShot"),
        home: fmtDecimal(ph, 2),
        away: fmtDecimal(pa, 2),
      });
  }
  const extra: ReactNode =
    figures.length > 0 ? (
      <ul className="rounded-xl border border-border px-3" data-testid="shot-zones-figures">
        {figures.map((f) => (
          <FigureRow key={f.key} label={f.label} home={f.home} away={f.away} />
        ))}
      </ul>
    ) : null;
  return (
    <EvidenceChart
      testId="shot-zones"
      title={t("matchviz.zones.title")}
      evidence="E1"
      reading={{
        kind: "match",
        subject: t("matchviz.zones.subject", { home: teams.home.name, away: teams.away.name }),
        n: 1,
        minSample: 1,
      }}
      review={SHOT_FUNNEL_REVIEW}
    >
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-2">
          <ZoneBox side="home" team={teams.home} inside={home.inside} outside={home.outside} />
          <ZoneBox side="away" team={teams.away} inside={away.inside} outside={away.outside} />
        </div>
        {extra}
      </div>
    </EvidenceChart>
  );
}
