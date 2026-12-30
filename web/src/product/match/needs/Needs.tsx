/**
 * «Qué necesita cada equipo» (UX-409): a side's last match of its table, when what it plays for depends on other matches too. For each
 * thing still open - reaching the final, staying up - the three results of the match and what each one gives it: made, missed, or so many
 * of these rivals behind it, with where every result of theirs leaves each of them.
 *
 * Two sizes: the whole one in Análisis, where a result is chosen and its rivals are listed, and the short one in the Resumen before the
 * kick-off, which only says what each result gives. It is of before the kick-off, like the chronicle, and says up to when it counts.
 * Never a probability, nor how many combinations serve, nor the place it would end in.
 */
import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import {
  Calculator,
  Check,
  CircleCheck,
  CircleDashed,
  CircleEqual,
  CircleX,
  Equal,
  X,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { getLocale } from "@/lib/i18n";
import { formatDateTime, formatDay, isFar } from "@/lib/time";
import type {
  CombinationObjective,
  CombinationResult,
  CombinationRival,
  CombinationSide,
  CombinationStanding,
  MatchCombinations,
} from "@/lib/api/v1/types_reading";
import { TeamLogo } from "@/components/football/Logos";
import { criterion } from "@/product/competitions/criterion";
import { Block, MoreButton } from "../ui";
import {
  endsOn,
  headed,
  opensOn,
  opponentOf,
  said,
  sidesOf,
  standingOf,
  standingsOf,
  takes,
  titleOf,
  type Verdict,
} from "./needsModel";
import { t } from "./needsText";

const VERDICT: Record<Verdict, { icon: LucideIcon; tone: string }> = {
  in: { icon: CircleCheck, tone: "text-positive" },
  out: { icon: CircleX, tone: "text-negative" },
  level: { icon: CircleEqual, tone: "text-warning" },
  others: { icon: CircleDashed, tone: "text-info" },
};

const STANDING: Record<CombinationStanding, { icon: LucideIcon; tone: string }> = {
  behind: { icon: Check, tone: "bg-positive-soft text-positive" },
  level: { icon: Equal, tone: "bg-warning-soft text-warning" },
  above: { icon: X, tone: "bg-negative-soft text-negative" },
};

/** Rivals shown before «Ver los 13 rivales». */
const SHOWN = 6;

function Standing({ of, className }: { of: CombinationStanding; className?: string }) {
  const { icon: Icon, tone } = STANDING[of];
  return (
    <span
      aria-hidden
      className={cn("inline-flex items-center justify-center rounded-full", tone, className)}
    >
      <Icon className="h-[60%] w-[60%]" strokeWidth={2.5} />
    </span>
  );
}

function SideHead({ side }: { side: CombinationSide }) {
  return (
    <div className="flex items-center gap-2.5">
      <TeamLogo src={side.team.logo_url} name={side.team.name} size={28} />
      <div className="min-w-0">
        <p className="break-words text-sm font-semibold leading-tight">{side.team.name}</p>
        <p className="numeric text-caption text-muted-foreground">{standingOf(side)}</p>
      </div>
    </div>
  );
}

/** What a result gives: «Si gana» over «Depende de otros», with its mark. */
function Outcome({ r }: { r: CombinationResult }) {
  const { icon: Icon, tone } = VERDICT[r.state];
  return (
    <>
      <span className="block text-caption text-muted-foreground">{t(`needs.if.${r.result}`)}</span>
      <span className={cn("mt-0.5 flex items-start gap-1 text-small font-semibold", tone)}>
        <Icon aria-hidden className="mt-[0.15em] h-3.5 w-3.5 shrink-0 max-[359px]:hidden" />
        <span className="min-w-0 leading-tight">{t(`needs.verdict.${r.state}`)}</span>
      </span>
    </>
  );
}

const CELL = "min-w-0 rounded-lg border px-2.5 py-2 text-left max-[389px]:px-2";

function RivalRow({ r }: { r: CombinationRival }) {
  const standings = standingsOf(r);
  const opponent = opponentOf(r);
  const at = r.match?.kickoff_at;
  const when = at ? ` · ${isFar(at) ? formatDay(at) : formatDateTime(at)}` : "";
  return (
    <tr data-testid="needs-rival">
      <th scope="row" className="py-2 pr-2 text-left align-middle font-normal">
        <span className="flex items-start gap-2">
          <TeamLogo src={r.team.logo_url} name={r.team.name} size={20} className="mt-0.5" />
          <span className="min-w-0">
            <span className="block break-words text-sm font-medium leading-tight">
              {r.team.name}
            </span>
            {opponent && r.match ? (
              <Link
                to="/matches/$fixtureId"
                params={{ fixtureId: String(r.match.fixture_id) }}
                className="tap-y relative block break-words text-caption text-muted-foreground hover:text-foreground hover:underline"
              >
                {t("needs.rivals.match", { team: opponent })}
              </Link>
            ) : null}
            <span className="numeric block text-caption text-muted-foreground">
              {t("needs.points", { count: r.points })}
              {when}
            </span>
          </span>
        </span>
      </th>
      {standings ? (
        standings.map((s, i) => (
          <td key={i} className="py-2 text-center align-middle" data-standing={s}>
            <Standing of={s} className="h-7 w-7" />
            <span className="sr-only">{t(`needs.rivals.${s}`)}</span>
          </td>
        ))
      ) : (
        <td colSpan={3} className="py-2 pl-1 text-caption text-muted-foreground">
          {takes(r)}
        </td>
      )}
    </tr>
  );
}

function Rivals({ rivals }: { rivals: readonly CombinationRival[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? rivals : rivals.slice(0, SHOWN);
  return (
    <div className="space-y-2.5">
      <table className="w-full table-fixed border-collapse">
        <colgroup>
          <col />
          <col className="w-12" />
          <col className="w-12" />
          <col className="w-12" />
        </colgroup>
        <thead>
          <tr className="border-b border-border text-caption text-muted-foreground">
            <th scope="col" className="py-1.5 pr-2 text-left font-medium">
              {t("needs.rivals.head")}
            </th>
            {(["wins", "draws", "loses"] as const).map((k) => (
              <th key={k} scope="col" className="py-1.5 text-center font-medium">
                {t(`needs.rivals.${k}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border/70">
          {shown.map((r) => (
            <RivalRow key={r.team.id} r={r} />
          ))}
        </tbody>
      </table>
      {rivals.length > SHOWN ? (
        <MoreButton expanded={all} onClick={() => setAll(!all)}>
          {all ? t("needs.rivals.less") : t("needs.rivals.more", { n: rivals.length })}
        </MoreButton>
      ) : null}
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-caption text-muted-foreground" aria-hidden>
        {(["behind", "level", "above"] as const).map((s) => (
          <li key={s} className="flex items-center gap-1.5">
            <Standing of={s} className="h-4 w-4" />
            {t(`needs.rivals.${s}`)}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Objective({ o }: { o: CombinationObjective }) {
  const id = useId();
  const [on, setOn] = useState(() => opensOn(o.results));
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const chosen = o.results.find((r) => r.result === on) ?? o.results[0];
  const move = (to: number) => {
    const at = (to + o.results.length) % o.results.length;
    const next = o.results[at];
    if (!next) return;
    setOn(next.result);
    refs.current[at]?.focus();
  };
  const onKeyDown = (e: KeyboardEvent, at: number) => {
    if (e.key === "ArrowRight") move(at + 1);
    else if (e.key === "ArrowLeft") move(at - 1);
    else if (e.key === "Home") move(0);
    else if (e.key === "End") move(o.results.length - 1);
    else return;
    e.preventDefault();
  };
  if (!chosen) return null;
  const ends = endsOn(chosen);
  return (
    <div
      role="group"
      aria-labelledby={`${id}-t`}
      className="space-y-3"
      data-testid="needs-objective"
    >
      <h3 id={`${id}-t`} className="text-sm font-semibold leading-snug">
        {headed(getLocale() === "en" ? o.en : o.es)}
      </h3>
      <div role="tablist" aria-labelledby={`${id}-t`} className="grid grid-cols-3 gap-2">
        {o.results.map((r, at) => {
          const selected = r.result === chosen.result;
          return (
            <button
              key={r.result}
              ref={(el) => {
                refs.current[at] = el;
              }}
              type="button"
              role="tab"
              id={`${id}-${r.result}`}
              aria-selected={selected}
              aria-controls={`${id}-panel`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setOn(r.result)}
              onKeyDown={(e) => onKeyDown(e, at)}
              data-testid={`needs-${r.result}`}
              data-state={r.state}
              className={cn(
                CELL,
                "flex flex-col focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
                selected
                  ? "border-primary/60 bg-elevated"
                  : "border-border/70 bg-elevated/40 hover:border-border-strong",
              )}
            >
              <Outcome r={r} />
            </button>
          );
        })}
      </div>
      <div
        role="tabpanel"
        id={`${id}-panel`}
        aria-labelledby={`${id}-${chosen.result}`}
        className="space-y-3"
        data-testid="needs-panel"
      >
        <p className="text-sm leading-relaxed">
          {ends ? <span className="text-muted-foreground">{ends} </span> : null}
          {said(chosen).join(" ")}
        </p>
        {chosen.rivals.length > 0 ? <Rivals key={chosen.result} rivals={chosen.rivals} /> : null}
      </div>
    </div>
  );
}

function Ties({ needs, beside }: { needs: MatchCombinations; beside: boolean }) {
  if (needs.ties.length === 0) return null;
  const lists =
    needs.ties_of_two.length > 0
      ? [
          { title: t("needs.ties.ofTwo"), of: needs.ties_of_two },
          { title: t("needs.ties.ofMore"), of: needs.ties },
        ]
      : [{ title: null, of: needs.ties }];
  return (
    <section
      className={cn("space-y-2.5", !beside && "border-t border-border/70 pt-4")}
      data-testid="needs-ties"
    >
      <h3 className="text-sm font-semibold leading-snug">{t("needs.ties.title")}</h3>
      {lists.map((l) => (
        <div key={l.title ?? ""} className="space-y-1">
          {l.title ? <p className="text-caption text-muted-foreground">{l.title}</p> : null}
          {l.of.length > 1 ? (
            <ol
              className={cn(
                "list-decimal gap-x-8 pl-6 text-small leading-relaxed text-muted-foreground marker:text-subtle-foreground",
                !beside && "@[44rem]:columns-2",
              )}
            >
              {l.of.map((c) => (
                <li key={c}>{criterion(c)}</li>
              ))}
            </ol>
          ) : (
            <p className="text-small text-muted-foreground">{criterion(l.of[0]!)}.</p>
          )}
        </div>
      ))}
    </section>
  );
}

/** The whole block: Análisis. */
export function NeedsBlock({ needs }: { needs: MatchCombinations }) {
  const sides = sidesOf(needs);
  if (sides.length === 0) return null;
  const alone = sides.length === 1;
  const ties = <Ties needs={needs} beside={alone} />;
  return (
    <Block title={titleOf(sides)} icon={<Calculator />}>
      <div className="@container space-y-4" data-testid="needs-block">
        <p className="text-caption text-muted-foreground">
          {t("needs.intro")} {t("needs.asOf", { date: formatDateTime(needs.computed_at) })}
        </p>
        <div className="grid grid-cols-1 items-start gap-x-8 gap-y-6 @[44rem]:grid-cols-2">
          {sides.map((side) => (
            <div
              key={side.team.id}
              className="min-w-0 space-y-4 not-first:border-t not-first:border-border/70 not-first:pt-5 @[44rem]:not-first:border-t-0 @[44rem]:not-first:pt-0"
              data-testid="needs-side"
            >
              <SideHead side={side} />
              {side.objectives.map((o) => (
                <Objective key={`${o.code}-${o.within}`} o={o} />
              ))}
            </div>
          ))}
          {alone ? ties : null}
        </div>
        {alone ? null : ties}
      </div>
    </Block>
  );
}

/** The short one: the Resumen before the kick-off. What each result gives, and the way to the whole. */
export function NeedsLead({
  needs,
  onMore,
}: {
  needs: MatchCombinations;
  /** Without it, no way to the whole of it: this match has no Análisis. */
  onMore?: (() => void) | undefined;
}) {
  const sides = sidesOf(needs);
  if (sides.length === 0) return null;
  const rows: Array<{ side: CombinationSide; body: ReactNode }> = sides.map((side) => ({
    side,
    body: side.objectives.map((o) => (
      <div key={`${o.code}-${o.within}`} className="space-y-1.5">
        <p className="text-small leading-snug">{headed(getLocale() === "en" ? o.en : o.es)}</p>
        <div className="grid grid-cols-3 gap-2">
          {o.results.map((r) => (
            <div key={r.result} className={cn(CELL, "border-border/70 bg-elevated/40")}>
              <Outcome r={r} />
            </div>
          ))}
        </div>
      </div>
    )),
  }));
  return (
    <Block title={titleOf(sides)} icon={<Calculator />}>
      <div className="space-y-4" data-testid="needs-lead">
        {rows.map(({ side, body }) => (
          <div key={side.team.id} className="space-y-3">
            <SideHead side={side} />
            {body}
          </div>
        ))}
        {onMore ? <MoreButton onClick={onMore}>{t("needs.see")}</MoreButton> : null}
      </div>
    </Block>
  );
}
