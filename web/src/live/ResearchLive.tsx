/**
 * Backtesting, live and read-only: the protocol and the hyper-parameter search
 * as they were run (validation season only); the results live in Models.
 */
import { textsOf } from "@/lib/i18n/texts";
import { RESEARCH_TEXTS } from "./texts/research";
import { CATALOG_TEXTS } from "./texts/catalog";
import { Link } from "@tanstack/react-router";
import { PageHeader } from "@/components/layout/PageHeader";
import { KeyValue, Panel, WarningBanner } from "@/components/primitives/Panel";
import {
  LimitedRows,
  TableShell,
  THead,
  TH,
  TRow,
  TD,
  TableSkeleton,
} from "@/components/primitives/DataTable";
import { StatusBadge, type BadgeTone } from "@/components/primitives/StatusBadge";
import { Numeric } from "@/components/primitives/Indicators";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { ApiErrorNotice, SectionView, StatusNotice } from "@/components/system/LiveState";
import { live } from "@/lib/api/v1/queries";
import type { BacktestSessionSummary, SelectionInfo } from "@/lib/api/v1/types";
import { int } from "@/lib/format";
import { shortHash, utcDate, utcDateTime } from "./format";
import { baselineLabel, seasonLabel } from "./labels";
import { Fact } from "./shared";
import { CompetitionLogo, CountryFlag } from "@/components/football/Logos";
import { countryLabel } from "@/product/matches/country";
import type { CompetitionSummary } from "@/lib/api/v1/types";
import { localFixed } from "@/lib/i18n/format";

const { t } = textsOf({ ...RESEARCH_TEXTS, ...CATALOG_TEXTS });

const MODEL_LABEL: Record<string, string> = {
  poisson: "Poisson (Maher)",
  dixon_coles: "Dixon-Coles",
};

export function BacktestingLive() {
  const q = useLiveQuery(live.models);
  const d = q.data?.data;
  return (
    <div className="space-y-4">
      <PageHeader
        title={t("admin.pages.backtesting.title")}
        description={t("admin.pages.backtesting.description")}
      />
      <BacktestGuide />
      {q.isError ? <ApiErrorNotice error={q.error} /> : null}
      {!d ? (
        <TableSkeleton rows={5} cols={4} />
      ) : (
        <SectionView section={d.backtest}>{(s) => (s ? <SessionView s={s} /> : null)}</SectionView>
      )}
    </div>
  );
}

/** Three lines on top (AP-A05): what the screen is, how to read it and what it decides. */
export function BacktestGuide() {
  const lines = ["what", "how", "decides"] as const;
  return (
    <div data-testid="backtest-guide">
      <Panel title={t("research.backtesting.guide.title")}>
        <dl className="grid gap-x-8 gap-y-3 lg:grid-cols-3">
          {lines.map((k) => (
            <div key={k}>
              <dt className="text-label text-subtle-foreground">
                {t(`research.backtesting.guide.${k}`)}
              </dt>
              <dd className="mt-1 text-sm text-muted-foreground">
                {t(`research.backtesting.guide.${k}Body`)}
              </dd>
            </div>
          ))}
        </dl>
      </Panel>
    </div>
  );
}

function SessionView({ s }: { s: BacktestSessionSummary }) {
  const cfg = s.config as Record<string, unknown>;
  return (
    <>
      <Panel
        title={t("research.common.protocol")}
        subtitle={t("research.backtesting.protocol.subtitle")}
      >
        <dl className="grid gap-x-8 sm:grid-cols-2 xl:grid-cols-3">
          <Fact
            label={t("research.common.competitions")}
            value={s.competitions.map((c) => c.name).join(", ")}
          />
          <Fact
            label={t("research.backtesting.protocol.validationSeason")}
            value={t("research.backtesting.protocol.validationValue", {
              season: seasonLabel(s.validation_season),
            })}
          />
          <Fact
            label={t("research.common.testSeason")}
            value={`${seasonLabel(s.test_season)} · ${utcDate(s.test_from)} – ${utcDate(s.test_to)}`}
          />
          <Fact label={t("research.backtesting.protocol.testFixtures")} value={int(s.n_targets)} />
          <Fact
            label={t("research.backtesting.protocol.refit")}
            value={t("research.backtesting.protocol.refitValue", {
              days: String(cfg["refit_days"] ?? "?"),
            })}
          />
          <Fact
            label={t("research.backtesting.protocol.cutoff")}
            value={t("research.backtesting.protocol.cutoffValue", {
              minutes: String(cfg["cutoff_offset_minutes"] ?? "?"),
            })}
          />
          <Fact
            label={t("research.backtesting.protocol.trainingWindow")}
            value={t("research.backtesting.protocol.trainingWindowValue", {
              days: String(cfg["history_days"] ?? "?"),
            })}
          />
          <Fact
            label={t("research.common.primaryBaseline")}
            value={baselineLabel(s.primary_baseline)}
          />
          <Fact label={t("research.common.finished")} value={utcDateTime(s.finished_at)} />
          <Fact label={t("research.common.codeVersion")} value={shortHash(s.code_version)} />
          <Fact label={t("research.common.datasetHash")} value={shortHash(s.dataset_hash)} />
          <Fact label={t("research.common.session")} value={shortHash(s.session_uuid, 8)} />
        </dl>
        <p className="mt-3 text-caption text-muted-foreground">
          {t("research.backtesting.protocol.checks")}{" "}
          <Link to="/admin/models" className="text-primary hover:underline">
            {t("research.backtesting.protocol.resultsLink")}
          </Link>
        </p>
      </Panel>
      {Object.entries(s.selection).map(([kind, sel]) => (
        <SearchGrid key={kind} kind={kind} sel={sel} />
      ))}
    </>
  );
}

function SearchGrid({ kind, sel }: { kind: string; sel: SelectionInfo }) {
  const scores = sel.validation_logloss ?? {};
  if (Object.keys(scores).length === 0) {
    return (
      <Panel
        title={t("research.backtesting.search.titleChosen", { model: MODEL_LABEL[kind] ?? kind })}
        subtitle={t("research.backtesting.search.subtitleChosen", {
          season: seasonLabel(sel.validation_season ?? null),
          xi: sel.chosen.xi,
          penalty: sel.chosen.penalty,
        })}
      >
        <p className="text-caption text-muted-foreground">
          {t("research.backtesting.search.notStored")}
        </p>
      </Panel>
    );
  }
  const xis = sel.final_grid?.xi ?? [
    ...new Set(Object.keys(scores).map((k) => Number(k.split(",")[0]!.split("=")[1]))),
  ];
  const pens = sel.final_grid?.penalty ?? [
    ...new Set(Object.keys(scores).map((k) => Number(k.split(",")[1]!.split("=")[1]))),
  ];
  const score = (xi: number, pen: number) => scores[`xi=${xi},penalty=${pen}`] ?? null;
  const best = Math.min(...Object.values(scores));
  const extended =
    sel.initial_grid !== undefined &&
    (sel.final_grid?.xi.length !== sel.initial_grid.xi.length ||
      sel.final_grid?.penalty.length !== sel.initial_grid.penalty.length);
  return (
    <Panel
      title={t("research.backtesting.search.title", { model: MODEL_LABEL[kind] ?? kind })}
      subtitle={t("research.backtesting.search.subtitle", {
        season: seasonLabel(sel.validation_season ?? null),
        xi: sel.chosen.xi,
        penalty: sel.chosen.penalty,
      })}
      bodyClassName=""
    >
      {extended ? (
        <p className="border-b border-border px-4 py-2 text-caption text-muted-foreground">
          {t("research.backtesting.search.extended")}
        </p>
      ) : null}
      <TableShell>
        <THead>
          <TH>{t("research.backtesting.search.corner")}</TH>
          {pens.map((p) => (
            <TH key={p} align="right">
              {p}
            </TH>
          ))}
        </THead>
        <tbody>
          {xis.map((xi) => (
            <TRow key={xi}>
              <TD className="numeric text-xs">{xi}</TD>
              {pens.map((p) => {
                const v = score(xi, p);
                const chosen = xi === sel.chosen.xi && p === sel.chosen.penalty;
                return (
                  <TD key={p} align="right">
                    {v === null ? (
                      <span className="text-subtle-foreground">—</span>
                    ) : (
                      <span
                        className={
                          chosen
                            ? "numeric font-semibold text-positive"
                            : v === best
                              ? "numeric text-positive"
                              : "numeric"
                        }
                      >
                        {localFixed(v, 5)}
                      </span>
                    )}
                  </TD>
                );
              })}
            </TRow>
          ))}
        </tbody>
      </TableShell>
    </Panel>
  );
}
