/**
 * «Otros picks que ya empezaron» (UX-510; REVIEW point 14; plan PICKS, F6): today's other picks whose match kicked off, by match, one
 * line each with its result; the day's own stay on their cards, over it, and are not said again. Each keeps the odds and the
 * probability it was taken with - a line opens to them. Nothing started, no block.
 */
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { History } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import type { CompetitionBadge } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { ShadowBadge } from "@/product/shared/Bits";
import { FilterSheet } from "@/product/shared/FilterSheet";
import { MARKETS, marketShort } from "@/product/shared/markets";
import { Pager } from "@/product/shared/Pager";
import { usePaged } from "@/product/shared/paging";
import { StartedMatchCard } from "@/product/shared/StartedMatchCard";
import { Card, EmptyState, ErrorState, SectionHeader } from "@/product/shared/States";
import { ChipGroup } from "./Controls";
import { CompetitionSelect, Field } from "./Field";
import { FILTERS_FROM } from "./MorePicks";
import { keyOfPick } from "./samePick";
import { groupByMatch, lineOfStarted, startedState, type StartedState } from "./started";

const STATES: readonly StartedState[] = ["all", "live", "won", "lost", "other"];

export function StartedPicks({ ofDay }: { ofDay: ReadonlySet<string> }) {
  const preview = usePreviewParam();
  const q = useQuery(live.startedPicks(preview));
  const all = useMemo(
    () => (q.data?.data ?? []).filter((p) => !ofDay.has(keyOfPick(p))),
    [q.data, ofDay],
  );
  const [competition, setCompetition] = useState<{ id: number; name: string } | null>(null);
  const [market, setMarket] = useState<string | null>(null);
  const [state, setState] = useState<StartedState>("all");
  const competitions = useMemo(() => {
    const seen = new Map<number, CompetitionBadge>();
    for (const p of all) seen.set(p.competition.id, p.competition);
    return [...seen.values()].sort((a, b) => a.name.localeCompare(b.name));
  }, [all]);
  const markets = [...new Set(all.map((p) => p.market_key))];
  const shown = all.filter(
    (p) =>
      (competition === null || p.competition.id === competition.id) &&
      (market === null || p.market_key === market) &&
      (state === "all" || startedState(p) === state),
  );
  // Pages are of matches, not of lines: a match is never split between two pages (plan PICKS, F6 / L2).
  const groups = groupByMatch(shown.map(lineOfStarted));
  const paged = usePaged(groups, `${competition?.id ?? ""}|${market ?? ""}|${state}|${all.length}`);
  if (q.isPending || (q.isSuccess && all.length === 0)) return null;
  const active =
    (competition !== null ? 1 : 0) + (market !== null ? 1 : 0) + (state !== "all" ? 1 : 0);
  return (
    <section className="space-y-3" data-testid="picks-started">
      <div className="flex flex-wrap items-end justify-between gap-x-3 gap-y-2">
        <SectionHeader
          className="min-w-0 flex-1 basis-60"
          title={t(ofDay.size > 0 ? "picks.started.others" : "picks.started.title")}
          subtitle={t("picks.started.subtitle")}
          icon={<History aria-hidden className="h-4 w-4 text-gold" />}
        />
        <div className="flex flex-wrap items-center gap-2">
          {preview === "shadow" ? <ShadowBadge /> : null}
          {active > 0 || all.length >= FILTERS_FROM ? (
            <FilterSheet
              testId="started-filters-sheet"
              title={t("picks.started.filtersTitle")}
              everywhere
              active={active}
              onReset={() => {
                setCompetition(null);
                setMarket(null);
                setState("all");
              }}
              showLabel={t("picks.started.show", { count: shown.length })}
            >
              <CompetitionSelect
                value={competition}
                competitions={competitions}
                onChange={setCompetition}
                testId="started-competition"
              />
              <Field label={t("picks.filters.market")}>
                <ChipGroup
                  label={t("picks.filters.market")}
                  value={market ?? "all"}
                  options={[
                    { value: "all", label: t("common.all") },
                    ...MARKETS.filter((m) => markets.includes(m)).map((m) => ({
                      value: m as string,
                      label: marketShort(m),
                    })),
                  ]}
                  onChange={(m) => setMarket(m === "all" ? null : m)}
                  testId="started-market"
                />
              </Field>
              <Field label={t("picks.started.state")}>
                <ChipGroup
                  label={t("picks.started.state")}
                  value={state}
                  options={STATES.map((s) => ({
                    value: s,
                    label: t(`picks.started.states.${s}`),
                  }))}
                  onChange={setState}
                  testId="started-state"
                />
              </Field>
            </FilterSheet>
          ) : null}
        </div>
      </div>
      {q.isError ? (
        <Card>
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        </Card>
      ) : shown.length === 0 ? (
        <Card>
          <EmptyState
            compact
            icon={<History aria-hidden className="h-5 w-5" />}
            title={t("picks.started.emptyFiltered")}
          />
        </Card>
      ) : (
        <>
          <p className="sr-only" aria-live="polite" data-testid="started-count">
            {t("picks.started.count", { count: shown.length })} ·{" "}
            {t("picks.started.matches", { count: groups.length })}
          </p>
          <div className="grid grid-cols-1 items-start gap-3 @3xl:grid-cols-2 @3xl:[&>*:last-child:nth-child(odd)]:col-span-2">
            {paged.items.map((g) => (
              <StartedMatchCard key={g.fixtureId} group={g} />
            ))}
          </div>
        </>
      )}
      <Pager paged={paged} />
    </section>
  );
}
