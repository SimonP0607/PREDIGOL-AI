/**
 * Evolución - the owner's decision center, as two views of Aprendizaje (plan F13, see adminAi.ts).
 * LO APRENDIDO (LearnedDay): EL DÍA EN PREDIGOL AI (what the AI did on a Bogotá day: matches, searches, news, injuries, line-ups,
 * candidates and decisions, post-mortems, findings, hypotheses, cost), QUÉ APRENDIÓ PREDIGOL HOY (the notes written that day, with
 * their evidence) and MEJORAS PROPUESTAS (the hypotheses waiting for the owner: RECHAZAR, INVESTIGAR or APROBAR EXPERIMENTO), with
 * the findings and the errors of the day. EXPERIMENTOS (ExperimentsView): every hypothesis by stage. An approved experiment goes
 * through backtest and shadow; only a DONE experiment whose gate passed can be PROMOTED, by the owner, typing the word. There is
 * no "activate automatically": nothing here changes a rule, a model or a pick. The last panel is the model code against its
 * promotions (plan F12). The close of the day is in its own tab (CloseTab) and the calibrators in Calibración.
 */
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { t, translateOr } from "./texts/ai";
import { DASH, localInt } from "@/lib/i18n/format";
import { int } from "@/lib/format";
import { todayKey } from "@/lib/time";
import { cn } from "@/lib/utils";
import { dueReason } from "./evolutionDue";
import { KeyValue, Panel } from "@/components/primitives/Panel";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { TableSkeleton } from "@/components/primitives/DataTable";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { ApiErrorNotice } from "@/components/system/LiveState";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { Hypothesis, HypothesisDecision, HypothesisTarget } from "@/lib/api/v1/types_ai";
import type { EvolutionDashboard } from "@/lib/api/v1/types_ai_layer";
import { scoreText } from "./evolutionDue";
import { DayInput, Note, NoteCard, ProposalCard, Stat, StatGrid } from "./AiBits";
import { CodePromotionsPanel } from "./CodePromotionsPanel";
import {
  agentName,
  AI_TZ,
  canPromote,
  DECISION_TONE,
  decisionsFor,
  entityText,
  gateTone,
  groupOf,
  HYPOTHESIS_TONE,
  type HypothesisGroup,
  PROMOTE_WORD,
  promoteUnlocked,
  selectionText,
  signalName,
  signalsInWords,
  usd,
} from "./aiModel";
import { utcDateTime } from "./format";

const STEPS = ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8"] as const;
const TARGETS: HypothesisTarget[] = [
  "models",
  "backtesting",
  "analytics",
  "features",
  "rankings",
  "pick_engine",
  "decision_rules",
  "data",
  "ai",
  "other",
];
const GROUPS: HypothesisGroup[] = ["pending", "promotable", "experiment", "closed"];
/** EL DÍA EN PREDIGOL AI, in the owner's order. */
const COUNT_KEYS = [
  "matches_analyzed",
  "with_market",
  "searches",
  "news",
  "injuries",
  "lineups",
  "candidates",
  "approved",
  "downgraded",
  "rejected",
  "postmortems",
  "losses_investigated",
  "findings",
  "hypotheses",
] as const;
/** Also reported, shown smaller when the API sends them. */
const MORE_KEYS = [
  "market_moves",
  "picks_evaluated",
  "abstained",
  "llm_reviews",
  "deep_reviews",
] as const;
// pointer-coarse:min-h-11: on a touch tablet the hypothesis form's fields measured 35 px (mobile UX audit).
const INPUT =
  "w-full rounded-md border border-border bg-card px-2 py-1.5 text-xs text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:min-h-11";
const DECISION_STYLE: Record<HypothesisDecision, string> = {
  reject: "border-border hover:bg-elevated",
  investigate: "border-warning/40 bg-warning-soft text-warning",
  approve_experiment: "border-positive/40 bg-positive-soft text-positive",
};

function invalidate(qc: ReturnType<typeof useQueryClient>) {
  void qc.invalidateQueries({ queryKey: ["v1", "evolution"] });
}

// ── the day ──────────────────────────────────────────────────────────────────

/** EL DÍA EN PREDIGOL AI: what the AI did on a Bogotá day, tile by tile, and its shadow gate. */
function DayDashboard({
  day,
  onDay,
  max,
}: {
  day: string;
  onDay: (d: string) => void;
  max: string;
}) {
  const q = useLiveQuery(live.evolutionDashboard(day));
  const d: EvolutionDashboard | null = q.data?.data ?? null;
  const combined = d?.shadow.find((s) => s.engine === "combined") ?? null;
  const more = d ? MORE_KEYS.filter((k) => d.counts[k] !== undefined) : [];
  return (
    <Panel
      title={t("ai.evolution.dashboard.title")}
      subtitle={t("ai.evolution.dashboard.subtitle")}
      actions={
        <DayInput value={day} onChange={onDay} max={max} label={t("ai.evolution.dashboard.day")} />
      }
    >
      {q.isError ? <ApiErrorNotice error={q.error} /> : null}
      {q.isLoading ? <TableSkeleton rows={2} cols={6} /> : null}
      {d ? (
        <div className="space-y-3">
          <StatGrid className="lg:grid-cols-5" testId="evolution-counts">
            {COUNT_KEYS.map((k) => (
              <Stat
                key={k}
                label={t(`ai.evolution.dashboard.counts.${k}`)}
                value={int(d.counts[k])}
              />
            ))}
            <Stat label={t("ai.evolution.dashboard.cost")} value={usd(d.cost_usd)} />
          </StatGrid>
          {more.length ? (
            <ul className="flex flex-wrap items-center gap-1.5 text-caption text-subtle-foreground">
              <li className="uppercase tracking-wider">{t("ai.evolution.dashboard.more")}</li>
              {more.map((k) => (
                <li key={k} className="rounded border border-border bg-elevated/50 px-1.5 py-0.5">
                  {t(`ai.evolution.dashboard.counts.${k}`)}{" "}
                  <span className="numeric text-foreground">{int(d.counts[k])}</span>
                </li>
              ))}
            </ul>
          ) : null}
          <div className="flex flex-wrap items-center gap-2 text-caption text-subtle-foreground">
            <span>{t("ai.evolution.dashboard.gate")}</span>
            <StatusBadge tone={gateTone(combined?.verdict)}>
              {translateOr(
                `ai.layer.gate.${combined?.verdict ?? "none"}`,
                combined?.verdict ?? "—",
              )}
            </StatusBadge>
            <span>{t("ai.evolution.dashboard.gateHelp")}</span>
          </div>
        </div>
      ) : null}
    </Panel>
  );
}

/** QUÉ APRENDIÓ PREDIGOL HOY: the notes written that day, each with its evidence. */
function Learned({ day }: { day: string }) {
  const q = useLiveQuery(live.evolutionDashboard(day));
  if (!q.isSuccess) return null;
  const notes = q.data.data?.learned ?? [];
  return (
    <Panel title={t("ai.evolution.learned.title")} subtitle={t("ai.evolution.learned.subtitle")}>
      {notes.length === 0 ? (
        <Note>{t("ai.evolution.learned.empty")}</Note>
      ) : (
        <ul className="space-y-2" data-testid="evolution-learned">
          {notes.map((n) => (
            <NoteCard key={n.id} note={n} />
          ))}
        </ul>
      )}
    </Panel>
  );
}

/** MEJORAS PROPUESTAS: what each would rest on and cost, and the owner's three answers. */
function Proposals({ day }: { day: string }) {
  const q = useLiveQuery(live.evolutionDashboard(day));
  if (!q.isSuccess) return null;
  const proposals = q.data.data?.proposals ?? [];
  return (
    <Panel
      title={t("ai.evolution.proposals.title")}
      subtitle={t("ai.evolution.proposals.subtitle")}
    >
      {proposals.length === 0 ? (
        <Note>{t("ai.evolution.proposals.empty")}</Note>
      ) : (
        <ul className="space-y-2" data-testid="evolution-proposals">
          {proposals.map((p) => (
            <ProposalCard key={p.id} p={p}>
              <Decide id={p.id} status={p.status} />
            </ProposalCard>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Findings({ day }: { day: string }) {
  const q = useLiveQuery(live.evolutionDashboard(day));
  const findings = q.data?.data?.findings ?? [];
  return (
    <Panel title={t("ai.evolution.findings.title")} subtitle={t("ai.evolution.findings.subtitle")}>
      {findings.length === 0 ? (
        <p className="text-xs text-subtle-foreground">{t("ai.evolution.findings.empty")}</p>
      ) : (
        <ul className="space-y-2" data-testid="evolution-findings">
          {findings.map((f) => (
            <li key={f.id} className="space-y-1 border-b border-border pb-2 last:border-0">
              <div className="flex flex-wrap items-center gap-1.5 text-caption text-subtle-foreground">
                <StatusBadge
                  tone={
                    f.kind.endsWith("failure") || f.kind === "context_error" ? "negative" : "info"
                  }
                >
                  {translateOr(`ai.layer.memoryKind.${f.kind}`, f.kind)}
                </StatusBadge>
                <span>{entityText(f.entity_type, f.entity_id)}</span>
                <span>· {utcDateTime(f.created_at)}</span>
              </div>
              {f.hypothesis ? (
                <p className="text-xs text-muted-foreground">{f.hypothesis}</p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Errors({ day }: { day: string }) {
  const q = useLiveQuery(live.evolutionDashboard(day));
  const errors = q.data?.data?.errors ?? [];
  return (
    <Panel title={t("ai.evolution.errors.title")} subtitle={t("ai.evolution.errors.subtitle")}>
      {errors.length === 0 ? (
        <p className="text-xs text-subtle-foreground">{t("ai.evolution.errors.empty")}</p>
      ) : (
        <ul className="space-y-2" data-testid="evolution-errors">
          {errors.map((e, i) => (
            <li
              key={`${e.fixture_id}-${i}`}
              className="space-y-1 rounded-md border border-border p-2.5"
            >
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span className="font-medium">{e.match}</span>
                {scoreText(e.score) ? <span className="numeric">{scoreText(e.score)}</span> : null}
                {e.decision ? (
                  <StatusBadge tone={DECISION_TONE[e.decision]}>
                    {t(`ai.layer.decision.${e.decision}`)}
                  </StatusBadge>
                ) : null}
                <StatusBadge tone={e.settled === "win" ? "positive" : "negative"}>
                  {t(`ai.evolution.errors.settled.${e.settled === "win" ? "win" : "loss"}`)}
                </StatusBadge>
              </div>
              <p className="text-caption text-subtle-foreground">
                {e.market && e.selection
                  ? selectionText(e.market, e.selection, e.line, e.match)
                  : DASH}
                {e.signals.length ? ` · ${e.signals.map(signalName).join(", ")}` : ""}
              </p>
              {e.narrative ? <p className="text-xs text-muted-foreground">{e.narrative}</p> : null}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

// ── hypotheses ──────────────────────────────────────────────────────────────

/** RECHAZAR, INVESTIGAR or APROBAR EXPERIMENTO for a hypothesis or a proposal - none changes a rule or a model. */
function Decide({ id, status }: { id: number; status: string }) {
  const [note, setNote] = useState("");
  const qc = useQueryClient();
  const decide = useMutation({
    mutationFn: (decision: HypothesisDecision) => v1.decideHypothesis(id, decision, note),
    onSuccess: () => invalidate(qc),
  });
  const options = decisionsFor(status);
  if (!options.length) return null;
  return (
    <div className="space-y-2">
      <input
        value={note}
        onChange={(e) => setNote(e.target.value)}
        maxLength={500}
        placeholder={t("ai.evolution.note")}
        aria-label={t("ai.evolution.note")}
        className={INPUT}
      />
      <div className="flex flex-wrap gap-2">
        {options.map((d) => (
          <button
            key={d}
            type="button"
            data-decision={d}
            disabled={decide.isPending}
            onClick={() => decide.mutate(d)}
            className={`h-7 rounded-md border px-2.5 text-xs font-medium uppercase tracking-wide disabled:opacity-50 ${DECISION_STYLE[d]}`}
          >
            {t(`ai.evolution.decide.${d}`)}
          </button>
        ))}
      </div>
      {decide.isError ? <ApiErrorNotice error={decide.error} /> : null}
    </div>
  );
}

function Promote({ h }: { h: Hypothesis }) {
  const [typed, setTyped] = useState("");
  const [note, setNote] = useState("");
  const qc = useQueryClient();
  const promote = useMutation({
    mutationFn: () => v1.promoteHypothesis(h.id, note),
    onSuccess: () => invalidate(qc),
  });
  if (!canPromote(h)) return null;
  return (
    <div className="space-y-2 rounded-md border border-positive/30 bg-positive-soft/40 p-2.5">
      <p className="text-caption text-muted-foreground">
        {t("ai.evolution.promote.help", { word: PROMOTE_WORD })}
      </p>
      <input
        value={typed}
        onChange={(e) => setTyped(e.target.value)}
        aria-label={t("ai.evolution.promote.type", { word: PROMOTE_WORD })}
        placeholder={PROMOTE_WORD}
        className={INPUT}
      />
      <input
        value={note}
        onChange={(e) => setNote(e.target.value)}
        maxLength={500}
        placeholder={t("ai.evolution.note")}
        aria-label={t("ai.evolution.note")}
        className={INPUT}
      />
      <button
        type="button"
        disabled={!promoteUnlocked(typed) || promote.isPending}
        onClick={() => promote.mutate()}
        className="h-7 rounded-md bg-positive px-2.5 text-xs font-medium uppercase text-positive-foreground disabled:opacity-50"
      >
        {t("ai.evolution.promote.button")}
      </button>
      {promote.isError ? <ApiErrorNotice error={promote.error} /> : null}
    </div>
  );
}

/** A state in words; one that has none yet shows its own name, as in «Atribución», never the key of a text. */
const stageName = (status: string): string => translateOr(`ai.evolution.status.${status}`, status);

function HypothesisCard({ h }: { h: Hypothesis }) {
  // the calibration adds a step every day that moves nothing: only the changes of state make the history (UX-375)
  const moves = (h.stage_history ?? []).filter((s) => s.to);
  return (
    <li className="space-y-2 rounded-md border border-border p-3" data-testid="hypothesis">
      <div className="flex flex-wrap items-center gap-1.5">
        <StatusBadge tone={HYPOTHESIS_TONE[h.status]}>
          <span data-status={h.status}>{stageName(h.status)}</span>
        </StatusBadge>
        <StatusBadge tone={h.proposed_by === "ai" ? "brand" : "neutral"}>
          {t(`ai.evolution.by.${h.proposed_by}`)}
        </StatusBadge>
        {h.target ? (
          <StatusBadge tone="neutral">{t(`ai.evolution.target.${h.target}`)}</StatusBadge>
        ) : null}
        {h.agent && h.agent_version ? (
          <StatusBadge tone="info" dot={false}>
            <span data-testid="hypothesis-agent">
              {agentName(h.agent)} · {h.agent_version}
            </span>
          </StatusBadge>
        ) : null}
        <span className="text-caption text-subtle-foreground">{utcDateTime(h.created_at)}</span>
      </div>
      <p className="text-sm font-medium">{signalsInWords(h.title)}</p>
      <p className="text-xs text-muted-foreground">{signalsInWords(h.hypothesis)}</p>
      <p className="text-caption text-subtle-foreground">
        <span className="font-medium">{t("ai.evolution.rationale")}:</span>{" "}
        {signalsInWords(h.rationale)}
      </p>
      {Object.keys(h.evidence).length ? (
        <details className="text-caption text-subtle-foreground">
          <summary className="tap relative cursor-pointer">{t("ai.evolution.evidence")}</summary>
          <pre className="mt-1 max-h-48 overflow-auto rounded border border-border bg-card p-2">
            {JSON.stringify(h.evidence, null, 2)}
          </pre>
        </details>
      ) : null}
      {moves.length ? (
        <ol
          className="flex flex-wrap gap-1 text-caption text-subtle-foreground"
          aria-label={t("ai.evolution.history")}
        >
          {moves.map((s, i) => (
            <li key={i}>
              {i ? "→ " : ""}
              {stageName(s.to ?? "")} · {utcDateTime(s.at)}
            </li>
          ))}
        </ol>
      ) : null}
      {h.outcome ? (
        <p className="text-caption text-subtle-foreground">
          {t("ai.evolution.outcome", {
            verdict:
              h.outcome["gate_passed"] === true ? t("ai.layer.gate.pass") : t("ai.layer.gate.fail"),
          })}
        </p>
      ) : null}
      <Decide id={h.id} status={h.status} />
      <Promote h={h} />
      {h.decided_at && !decisionsFor(h.status).length ? (
        <p className="text-caption text-subtle-foreground">
          {t("ai.evolution.decided", {
            who: h.decided_by ? translateOr(`ai.evolution.by.${h.decided_by}`, h.decided_by) : "—",
            when: utcDateTime(h.decided_at),
          })}
          {h.decision_note ? ` · ${h.decision_note}` : ""}
        </p>
      ) : null}
    </li>
  );
}

/** One group of hypotheses. The closed ones, more than a hundred, wait folded under their count. */
function HypothesisGroupList({ group, items }: { group: HypothesisGroup; items: Hypothesis[] }) {
  const [open, setOpen] = useState(group !== "closed");
  const title = `${t(`ai.evolution.groups.${group}`)} · ${localInt(items.length)}`;
  const heading = "text-caption font-medium uppercase tracking-wider text-subtle-foreground";
  const list = (
    <ul className="space-y-2">
      {items.map((h) => (
        <HypothesisCard key={h.id} h={h} />
      ))}
    </ul>
  );
  if (group !== "closed")
    return (
      <section className="space-y-2" data-group={group}>
        <h3 className={heading}>{title}</h3>
        {list}
      </section>
    );
  return (
    <details
      className="space-y-2"
      data-group={group}
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className={cn(heading, "tap relative cursor-pointer")}>{title}</summary>
      {open ? list : null}
    </details>
  );
}

export function HypothesesBoard({ hypotheses }: { hypotheses: Hypothesis[] }) {
  const by = new Map<HypothesisGroup, Hypothesis[]>(GROUPS.map((g) => [g, []]));
  for (const h of hypotheses) by.get(groupOf(h))?.push(h);
  return (
    <Panel
      title={t("ai.evolution.hypotheses")}
      subtitle={t("ai.evolution.hypothesesHelp")}
      actions={
        <span className="text-caption text-subtle-foreground">
          {t("ai.evolution.counts", {
            proposed: localInt(by.get("pending")?.length ?? 0),
            decided: localInt(hypotheses.length - (by.get("pending")?.length ?? 0)),
          })}
        </span>
      }
    >
      {hypotheses.length === 0 ? (
        <p className="text-xs text-subtle-foreground">{t("ai.evolution.empty")}</p>
      ) : (
        <div className="space-y-4">
          {GROUPS.map((g) => {
            const items = by.get(g) ?? [];
            return items.length ? <HypothesisGroupList key={g} group={g} items={items} /> : null;
          })}
        </div>
      )}
    </Panel>
  );
}

function Propose() {
  const [title, setTitle] = useState("");
  const [hypothesis, setHypothesis] = useState("");
  const [rationale, setRationale] = useState("");
  const [target, setTarget] = useState<HypothesisTarget>("other");
  const qc = useQueryClient();
  const make = useMutation({
    mutationFn: () => v1.proposeHypothesis({ title, hypothesis, rationale, target }),
    onSuccess: () => {
      setTitle("");
      setHypothesis("");
      setRationale("");
      invalidate(qc);
    },
  });
  const ready =
    title.trim().length >= 5 && hypothesis.trim().length >= 5 && rationale.trim().length >= 5;
  return (
    <Panel title={t("ai.evolution.propose.title")} subtitle={t("ai.evolution.propose.subtitle")}>
      <form
        className="space-y-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (ready) make.mutate();
        }}
      >
        <label className="block space-y-1 text-caption text-subtle-foreground">
          {t("ai.evolution.propose.fieldTitle")}
          <input
            value={title}
            maxLength={160}
            onChange={(e) => setTitle(e.target.value)}
            className={INPUT}
          />
        </label>
        <label className="block space-y-1 text-caption text-subtle-foreground">
          {t("ai.evolution.propose.fieldHypothesis")}
          <textarea
            value={hypothesis}
            maxLength={600}
            rows={2}
            onChange={(e) => setHypothesis(e.target.value)}
            className={INPUT}
          />
        </label>
        <label className="block space-y-1 text-caption text-subtle-foreground">
          {t("ai.evolution.propose.fieldRationale")}
          <textarea
            value={rationale}
            maxLength={1000}
            rows={2}
            onChange={(e) => setRationale(e.target.value)}
            className={INPUT}
          />
        </label>
        <label className="block space-y-1 text-caption text-subtle-foreground">
          {t("ai.evolution.propose.fieldTarget")}
          <select
            value={target}
            onChange={(e) => setTarget(e.target.value as HypothesisTarget)}
            className={INPUT}
          >
            {TARGETS.map((x) => (
              <option key={x} value={x}>
                {t(`ai.evolution.target.${x}`)}
              </option>
            ))}
          </select>
        </label>
        <button
          type="submit"
          disabled={!ready || make.isPending}
          className="h-8 rounded-md bg-primary px-3 text-xs font-medium text-primary-foreground disabled:opacity-50"
        >
          {t("ai.evolution.propose.submit")}
        </button>
        {make.isSuccess ? (
          <p className="text-caption text-positive">{t("ai.evolution.propose.done")}</p>
        ) : null}
        {make.isError ? <ApiErrorNotice error={make.error} /> : null}
      </form>
    </Panel>
  );
}

/** What this page is today, in plain words: a shadow layer that proposes; the owner decides. */
function Honesty() {
  return (
    <Panel title={t("ai.evolution.today.title")} bodyClassName="p-4 space-y-3">
      <p className="text-xs text-muted-foreground" data-testid="evolution-today">
        {t("ai.evolution.today.body")}
      </p>
      <p className="text-xs text-muted-foreground">{t("ai.evolution.today.never")}</p>
    </Panel>
  );
}

/** LO APRENDIDO: a Bogotá day of PrediGol AI - the day's tiles, what it learned, the improvements proposed, the findings and the errors. */
export function LearnedDay() {
  // The AI's day is Bogotá's (the API's default "today" too), not the browser's UTC date.
  const today = todayKey(AI_TZ);
  const [day, setDay] = useState(today);
  return (
    <div className="space-y-4" data-testid="evolution-day">
      <DayDashboard day={day} onDay={setDay} max={today} />
      <div className="grid gap-4 xl:grid-cols-2">
        <Learned day={day} />
        <Proposals day={day} />
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <Findings day={day} />
        <Errors day={day} />
      </div>
    </div>
  );
}

/** EXPERIMENTOS: every hypothesis by stage, the honesty rules, the loop, the last monitor and research, the owner's proposals, and the model code against its promotions. */
export function ExperimentsView() {
  const q = useLiveQuery(live.evolution);
  const d = q.data?.data ?? null;
  return (
    <div className="space-y-4" data-testid="evolution-experiments">
      {q.isError ? <ApiErrorNotice error={q.error} /> : null}
      {q.isLoading ? <TableSkeleton rows={5} cols={3} /> : null}
      {d ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <HypothesesBoard hypotheses={d.hypotheses} />
          <div className="space-y-4">
            <Honesty />
            <Panel title={t("ai.evolution.loopTitle")}>
              <ol className="list-decimal space-y-1.5 pl-4 text-xs text-muted-foreground">
                {STEPS.map((s) => (
                  <li key={s}>{t(`ai.evolution.loop.${s}`)}</li>
                ))}
              </ol>
            </Panel>
            <Panel bodyClassName="p-4 space-y-1">
              <KeyValue
                label={t("ai.evolution.lastMonitor")}
                value={d.last_monitor ? utcDateTime(d.last_monitor) : t("ai.evolution.never")}
              />
              <KeyValue
                label={t("ai.evolution.lastV2")}
                value={
                  d.last_v2 ? (
                    <span title={d.last_v2.name} className="block max-w-[14rem] truncate">
                      {d.last_v2.finished_at ? utcDateTime(d.last_v2.finished_at) : d.last_v2.name}
                    </span>
                  ) : (
                    t("ai.evolution.never")
                  )
                }
              />
              {d.research_frozen ? (
                <p className="pt-1 text-caption text-warning">
                  {t("ai.evolution.frozen", { reason: d.research_frozen })}
                </p>
              ) : null}
              <p className="pt-1 text-caption text-subtle-foreground">
                {d.v2_due
                  ? t(d.research_frozen ? "ai.evolution.dueWhenUnfrozen" : "ai.evolution.due", {
                      reason: dueReason(d),
                    })
                  : t("ai.evolution.notDue")}
              </p>
            </Panel>
            <Propose />
          </div>
        </div>
      ) : null}
      <CodePromotionsPanel />
    </div>
  );
}
