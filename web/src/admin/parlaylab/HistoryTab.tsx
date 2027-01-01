/**
 * HISTORIAL: the newest registered combinations as they were taken before their matches, one by one, with the individual analysis
 * a row opens. Never sorted by performance; a joint probability appears only when the laboratory computed one.
 */
import { useState } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { TD, TH, THead, TRow, TableShell } from "@/components/primitives/DataTable";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { ApiErrorNotice } from "@/components/system/LiveState";
import { live } from "@/lib/api/v1/queries";
import { v1 } from "@/lib/api/v1/client";
import { DASH, formatOdds, fmtPct, fmtSignedPct, localInt } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import { Choice, Fact, Note, SubTitle, Toolbar } from "@/live/AiBits";
import type { LabComboRow } from "@/lib/api/v1/types_parlaylab";
import { SkeletonBlock } from "@/product/shared/States";
import { LabEmpty, LabPanel, LabQuery } from "./LabShell";
import { t } from "./labText";
import {
  bandName,
  jointText,
  methodName,
  resultName,
  scopeName,
  structureName,
  unitsText,
} from "./labFormat";
import { selectionText } from "@/live/aiModel";

const PAGE = 50;

function Detail({ id, onClose }: { id: number; onClose: () => void }) {
  const q = useLiveQuery(live.parlayLabCombo(id));
  return (
    <div data-testid="lab-combo-detail">
      <LabPanel title={t("parlaylab.history.detail.title", { id })}>
        <div className="space-y-4">
          <button
            type="button"
            onClick={onClose}
            className="min-h-9 rounded-md border border-border px-3 text-xs hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            {t("parlaylab.history.close")}
          </button>
          <LabQuery query={q} skeleton="h-56" emptyWhen={(d) => !d?.combo}>
            {(d) => {
              const c = d.combo;
              if (!c) return null;
              const joint = jointText(c.p_joint, c.p_joint_method);
              return (
                <div className="space-y-4">
                  <div className="flex flex-wrap gap-1.5">
                    <StatusBadge tone={c.eligible ? "brand" : "neutral"}>
                      {c.eligible
                        ? t("parlaylab.group.eligible")
                        : t("parlaylab.group.exploratory")}
                    </StatusBadge>
                    <StatusBadge tone="neutral" dot={false}>
                      {t("parlaylab.group.legs", { count: c.n_legs })}
                    </StatusBadge>
                    <StatusBadge tone="neutral" dot={false}>
                      {structureName(c.structure)} · {scopeName(c.scope)}
                    </StatusBadge>
                    <StatusBadge tone="neutral" dot={false}>
                      {d.registered_before_kickoff
                        ? t("parlaylab.history.detail.registered")
                        : t("parlaylab.history.detail.notRegistered")}
                    </StatusBadge>
                  </div>
                  <div>
                    <Fact label={t("parlaylab.history.odds")} value={formatOdds(c.combined_odds)} />
                    <Fact
                      label={t("parlaylab.history.ev")}
                      value={c.ev === null ? DASH : fmtSignedPct(c.ev)}
                    />
                    <Fact
                      label={t("parlaylab.history.pJoint")}
                      value={joint ?? t("parlaylab.noJoint.notComputed")}
                    />
                    <Fact
                      label={t("parlaylab.history.method")}
                      value={methodName(c.p_joint_method)}
                    />
                    {joint && c.p_joint_low !== null ? (
                      <Fact
                        label={t("parlaylab.history.detail.pLow", { low: fmtPct(c.p_joint_low) })}
                        value={DASH}
                      />
                    ) : null}
                    {d.reading ? (
                      <Fact
                        label={t("parlaylab.history.detail.reading")}
                        value={
                          d.reading === "independiente_supuesto"
                            ? t("parlaylab.history.detail.reading_independiente_supuesto")
                            : d.reading
                        }
                      />
                    ) : null}
                  </div>
                  {!joint ? <Note>{t("parlaylab.noJoint.reason")}</Note> : null}
                  {c.exploratory_reasons.length > 0 ? (
                    <div>
                      <SubTitle>{t("parlaylab.history.detail.exploratory")}</SubTitle>
                      <ul className="mt-1 list-disc pl-5 text-xs text-muted-foreground">
                        {c.exploratory_reasons.map((r) => (
                          <li key={r}>{r}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                  <div className="space-y-2">
                    {(d.legs ?? []).map((l) => (
                      <div
                        key={l.leg_no}
                        className="rounded-md border border-border bg-card p-3"
                        data-testid="lab-leg"
                      >
                        <p className="text-sm font-medium">
                          {l.home} – {l.away}
                        </p>
                        <p className="text-caption text-muted-foreground">
                          {t("parlaylab.history.detail.leg", { n: l.leg_no })} ·{" "}
                          {selectionText(
                            l.market_key,
                            l.selection,
                            l.line,
                            `${l.home} - ${l.away}`,
                          )}{" "}
                          · {formatOdds(l.odds)}
                          {l.bookmaker
                            ? ` · ${t("parlaylab.history.detail.book", { book: l.bookmaker, count: l.n_bookmakers ?? 1 })}`
                            : ""}
                        </p>
                        <p className="text-caption text-subtle-foreground">
                          {l.p_model !== null
                            ? `${t("parlaylab.history.detail.pModel", { model: fmtPct(l.p_model) })} · `
                            : ""}
                          {l.p_low !== null
                            ? `${t("parlaylab.history.detail.pLow", { low: fmtPct(l.p_low) })} · `
                            : ""}
                          {l.p_market !== null
                            ? t("parlaylab.history.detail.pMarket", { market: fmtPct(l.p_market) })
                            : ""}
                          {l.result ? ` · ${l.result}` : ""}
                        </p>
                      </div>
                    ))}
                  </div>
                  <div>
                    <SubTitle>{t("parlaylab.history.detail.dependence")}</SubTitle>
                    {c.dependence.length === 0 ? (
                      <Note>{t("parlaylab.history.detail.noDependence")}</Note>
                    ) : (
                      <ul className="mt-1 list-disc pl-5 text-xs text-muted-foreground">
                        {c.dependence.map((x, i) => (
                          <li key={`${x.kind}-${i}`}>
                            {x.kind === "same_competition_day" ||
                            x.kind === "same_team" ||
                            x.kind === "same_match"
                              ? t(`parlaylab.history.detail.dep.${x.kind}`)
                              : x.kind}{" "}
                            ({x.pair.join(" · ")})
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                  {d.settlement ? (
                    <div>
                      <SubTitle>{t("parlaylab.history.detail.settlement")}</SubTitle>
                      <Fact
                        label={t("parlaylab.history.result")}
                        value={resultName(d.settlement.result)}
                      />
                      <Note>
                        {t("parlaylab.history.detail.profit", {
                          units: unitsText(d.settlement.profit_units),
                        })}{" "}
                        · {t("parlaylab.hypo.note")}
                      </Note>
                    </div>
                  ) : null}
                </div>
              );
            }}
          </LabQuery>
        </div>
      </LabPanel>
    </div>
  );
}

function Row({ c, onOpen }: { c: LabComboRow; onOpen: () => void }) {
  const joint = jointText(c.p_joint, c.p_joint_method);
  return (
    <TRow>
      <TD>
        <button
          type="button"
          onClick={onOpen}
          data-testid="lab-combo-open"
          className="tap-y relative min-h-9 text-left font-medium text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          #{c.id}
        </button>
      </TD>
      <TD>{`${formatDateTime(c.known_at, "UTC")} UTC`}</TD>
      <TD>
        <StatusBadge tone={c.eligible ? "brand" : "neutral"} dot={false}>
          {c.eligible ? t("parlaylab.group.eligible") : t("parlaylab.group.exploratory")}
        </StatusBadge>
      </TD>
      <TD align="right">{c.n_legs}</TD>
      <TD>{bandName(c.band)}</TD>
      <TD align="right">{formatOdds(c.combined_odds)}</TD>
      <TD align="right">{joint ?? t("parlaylab.noJoint.notComputed")}</TD>
      <TD>
        <StatusBadge tone="neutral" dot={false}>
          {resultName(c.result)}
        </StatusBadge>
      </TD>
    </TRow>
  );
}

export function HistoryTab() {
  const [eligible, setEligible] = useState("");
  const [legs, setLegs] = useState("");
  const [open, setOpen] = useState(0);
  const filters = {
    eligible: eligible === "" ? undefined : eligible === "yes",
    n_legs: legs === "" ? undefined : Number(legs),
  };
  const q = useInfiniteQuery({
    queryKey: ["v1", "parlay-lab", "history", filters],
    initialPageParam: undefined as number | undefined,
    queryFn: ({ pageParam }) => v1.parlayLabCombos({ ...filters, cursor: pageParam, limit: PAGE }),
    getNextPageParam: (last) => last.data.next_cursor ?? undefined,
  });
  const items = q.data?.pages.flatMap((p) => p.data.items) ?? [];
  const first = q.data?.pages[0]?.data;
  return (
    <div className="space-y-4" data-testid="lab-history">
      {open > 0 ? <Detail id={open} onClose={() => setOpen(0)} /> : null}
      <LabPanel title={t("parlaylab.history.title")} subtitle={t("parlaylab.history.hint")}>
        <div className="space-y-4">
          <Toolbar>
            <Choice
              label={t("parlaylab.summary.filters.eligible")}
              value={eligible}
              onChange={setEligible}
            >
              <option value="">{t("parlaylab.summary.filters.all")}</option>
              <option value="yes">{t("parlaylab.summary.filters.yes")}</option>
              <option value="no">{t("parlaylab.summary.filters.no")}</option>
            </Choice>
            <Choice label={t("parlaylab.history.filters.legs")} value={legs} onChange={setLegs}>
              <option value="">{t("parlaylab.history.filters.any")}</option>
              {[2, 3, 4, 5].map((n) => (
                <option key={n} value={String(n)}>
                  {n}
                </option>
              ))}
            </Choice>
          </Toolbar>
          {q.isPending ? (
            <SkeletonBlock className="h-56 rounded-md" />
          ) : q.isError ? (
            <ApiErrorNotice
              error={q.error}
              onRetry={() => void q.refetch()}
              retrying={q.isFetching}
            />
          ) : first?.available === false ? (
            <LabEmpty reason={null} />
          ) : items.length === 0 ? (
            <p className="text-sm text-muted-foreground" data-testid="lab-history-none">
              {t("parlaylab.history.none")}
            </p>
          ) : (
            <>
              <TableShell>
                <THead>
                  <TH>{t("parlaylab.history.id")}</TH>
                  <TH>{t("parlaylab.history.known")}</TH>
                  <TH>{t("parlaylab.history.kind")}</TH>
                  <TH align="right">{t("parlaylab.history.legs")}</TH>
                  <TH>{t("parlaylab.history.band")}</TH>
                  <TH align="right">{t("parlaylab.history.odds")}</TH>
                  <TH align="right">{t("parlaylab.history.pJoint")}</TH>
                  <TH>{t("parlaylab.history.result")}</TH>
                </THead>
                <tbody>
                  {items.map((c) => (
                    <Row key={c.id} c={c} onOpen={() => setOpen(c.id)} />
                  ))}
                </tbody>
              </TableShell>
              <p className="text-caption text-subtle-foreground">{localInt(items.length)}</p>
              {q.hasNextPage ? (
                <button
                  type="button"
                  onClick={() => void q.fetchNextPage()}
                  disabled={q.isFetchingNextPage}
                  className="min-h-11 rounded-md border border-border px-4 text-sm hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                >
                  {t("parlaylab.history.more")}
                </button>
              ) : null}
            </>
          )}
        </div>
      </LabPanel>
    </div>
  );
}
