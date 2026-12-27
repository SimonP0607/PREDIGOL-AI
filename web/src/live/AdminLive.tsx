/**
 * «Estado del sistema» (UX-518): is everything working, which tasks ask for a look, when the last backup was made - and, folded, the figures
 * and the versions that are read when something is wrong. Everything here is read; only the tests of the end cause something, an error.
 */
import { useMemo } from "react";
import { hasKey, t, translateOr } from "./texts/system";
import { Fold, LinkRow } from "@/admin/Fold";
import { PageHeader } from "@/components/layout/PageHeader";
import { KeyValue, MetricCard, Panel } from "@/components/primitives/Panel";
import { TableShell, THead, TH, TRow, TD, TableSkeleton } from "@/components/primitives/DataTable";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import { Numeric } from "@/components/primitives/Indicators";
import { useLiveQuery } from "@/components/system/dataSourcesContext";
import { ApiErrorNotice, SectionView } from "@/components/system/LiveState";
import { live } from "@/lib/api/v1/queries";
import type { ComponentHealth, ComponentStatus, RunSummary, Section } from "@/lib/api/v1/types";
import type {
  AdminCount,
  AdminOverview,
  BackfillProgress,
  BackupFile,
} from "@/lib/api/v1/types_center";
import { int } from "@/lib/format";
import { relative, utcDateTime } from "./format";
import { healthReason, jobLabel } from "./labels";
import { ObservabilityTestPanel, SyntheticPanel } from "./ObservabilityPanels";
import { RunStatusBadge } from "./shared";
import { TasksPanel } from "./TasksPanel";
import { taskRows } from "./tasks";
import { localFixed } from "@/lib/i18n/format";

const FRONTEND_VERSION = (import.meta.env["VITE_APP_VERSION"] as string | undefined) ?? "dev";

function bytes(n: number | null | undefined): string {
  if (n === null || n === undefined) return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let v = n;
  let i = 0;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${localFixed(v, i === 0 ? 0 : 1)} ${units[i]}`;
}

/** A count from the API, named in the reader's language when its key is known (else the API's label). */
function countLabel(c: AdminCount): string {
  return c.key ? translateOr(`system.captures.labels.${c.key}`, c.label) : c.label;
}

function countNote(c: AdminCount): string | undefined {
  if (!c.note) return undefined;
  return c.key ? translateOr(`system.captures.notes.${c.key}`, c.note) : c.note;
}

const TONE: Readonly<Record<ComponentStatus, "positive" | "warning" | "negative" | "muted">> = {
  ok: "positive",
  degraded: "warning",
  down: "negative",
  unknown: "muted",
};

/** How a part of the system is, in a word, and why. */
function PartCard({ label, health }: { label: string; health: ComponentHealth }) {
  const word = translateOr(`admin.status.component.${health.status}`, health.status);
  return (
    <MetricCard
      label={label}
      value={word.charAt(0).toUpperCase() + word.slice(1)}
      tone={TONE[health.status]}
      hint={healthReason(health)}
    />
  );
}

/** The backups by the day each was made, never by the path it is kept in; the last one is a card above. */
function BackupsFold({ rows }: { rows: readonly BackupFile[] }) {
  return (
    <Fold title={t("system.backups.title")} count={rows.length} testId="system-backups">
      <TableShell compact>
        <THead>
          <TH>{t("system.backups.headers.written")}</TH>
          <TH align="right">{t("system.backups.headers.size")}</TH>
        </THead>
        <tbody>
          {rows.map((b) => (
            <TRow key={`${b.location}/${b.name}`}>
              <TD className="text-sm">
                <span title={b.name}>{utcDateTime(b.modified_at)}</span>
              </TD>
              <TD align="right">
                <Numeric className={b.bytes === 0 ? "text-xs text-negative" : "text-xs"}>
                  {bytes(b.bytes)}
                </Numeric>
              </TD>
            </TRow>
          ))}
        </tbody>
      </TableShell>
    </Fold>
  );
}

/** A day without a new backup is one to look at: one is made every night. */
const BACKUP_HOURS = 30;

function LastBackupCard({ section }: { section: Section<BackupFile[]> }) {
  const last = section.data?.[0];
  const old = last ? Date.now() - Date.parse(last.modified_at) > BACKUP_HOURS * 3_600_000 : true;
  return (
    <MetricCard
      label={t("system.backups.last")}
      value={last ? relative(last.modified_at) : t("system.backups.none")}
      tone={!last || last.bytes === 0 ? "negative" : old ? "warning" : "positive"}
      {...(last ? { hint: `${utcDateTime(last.modified_at)} · ${bytes(last.bytes)}` } : {})}
    />
  );
}

/** «6 errores · 5357 avisos · 153.751 para saber»: what is still to be reviewed in the data, and the way to each one. */
function QualityRow({ counts }: { counts: readonly AdminCount[] }) {
  const open = counts.filter((c) => (c.value ?? 0) > 0);
  return (
    <LinkRow
      to="/admin/data-quality"
      title={t("system.quality.title")}
      note={
        open.length
          ? open
              .map((c) =>
                c.key && hasKey(`system.quality.labels.${c.key}_other`)
                  ? t(`system.quality.labels.${c.key}`, { count: c.value ?? 0, n: int(c.value) })
                  : `${int(c.value)} ${c.label}`,
              )
              .join(" · ")
          : t("system.quality.empty")
      }
      testId="system-quality"
    />
  );
}

/** The same failure of the same task is one line, with its last time and how many there were: 28 equal rows hid the other two. */
export function failuresOf<
  T extends { job_type: string; status: string; started_at: string; error: string | null },
>(rows: readonly T[]): Array<{ last: T; count: number }> {
  const groups = new Map<string, { last: T; count: number }>();
  for (const e of rows) {
    // the numbers of a failure change from one time to the next («39 fixtures», «41 fixtures»): it is the same one
    const key = `${e.job_type}|${e.status}|${(e.error ?? "").replace(/\d+/g, "#")}`;
    const group = groups.get(key);
    if (!group) groups.set(key, { last: e, count: 1 });
    else {
      group.count += 1;
      if (Date.parse(e.started_at) > Date.parse(group.last.started_at)) group.last = e;
    }
  }
  return [...groups.values()].sort(
    (a, b) => Date.parse(b.last.started_at) - Date.parse(a.last.started_at),
  );
}

function ErrorsFold({ section }: { section: AdminOverview["errors"] }) {
  const rows = section.status === "ok" ? (section.data ?? []) : [];
  if (rows.length === 0) return null;
  return (
    <Fold title={t("system.errors.title")} count={rows.length} testId="system-errors">
      <ul className="divide-y divide-border">
        {failuresOf(rows).map(({ last, count }) => (
          <li key={last.run_id} className="px-4 py-3">
            <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
              <span className="min-w-0 break-words text-sm font-medium">
                {jobLabel(last.job_type)}
              </span>
              <RunStatusBadge status={last.status as RunSummary["status"]} />
            </div>
            <p className="numeric mt-0.5 text-caption text-muted-foreground">
              {t("system.errors.times", { count, date: utcDateTime(last.started_at) })}
            </p>
            {last.error ? (
              <p className="mt-0.5 text-caption text-subtle-foreground [overflow-wrap:anywhere]">
                {last.error}
              </p>
            ) : null}
          </li>
        ))}
      </ul>
    </Fold>
  );
}

function CapturesFold({ counts }: { counts: readonly AdminCount[] }) {
  return (
    <Fold
      title={t("system.captures.title")}
      note={t("system.captures.subtitle")}
      testId="system-captures"
    >
      <div className="grid gap-x-8 p-4 sm:grid-cols-2">
        {counts.map((c) => (
          <KeyValue
            key={c.key ?? c.label}
            label={countLabel(c)}
            value={
              <span title={countNote(c)}>
                {int(c.value)}
                {c.at ? (
                  <span className="ml-1.5 font-normal text-subtle-foreground">
                    · {relative(c.at)}
                  </span>
                ) : null}
              </span>
            }
          />
        ))}
      </div>
    </Fold>
  );
}

/** The version of a part, or «—»: a server started by hand says «unknown». */
function versionOf(value: unknown): string {
  return typeof value === "string" && value && value !== "unknown" ? value : "—";
}

function VersionsFold({ data: d }: { data: AdminOverview }) {
  const beat = d.worker.data["heartbeat"] as Record<string, unknown> | undefined;
  return (
    <Fold title={t("system.versions.title")} testId="system-versions">
      <div className="grid gap-x-8 p-4 sm:grid-cols-2">
        <KeyValue label={t("system.versions.frontend")} value={FRONTEND_VERSION} />
        <KeyValue label={t("system.versions.backend")} value={d.backend_version} />
        <KeyValue label={t("system.versions.backendCode")} value={versionOf(d.code_version)} />
        <KeyValue
          label={t("system.versions.workerBuild")}
          value={versionOf(beat?.["code_version"])}
        />
        <KeyValue label={t("system.versions.schema")} value={d.schema_revision ?? "—"} />
      </div>
    </Fold>
  );
}

export function AdminLive() {
  const q = useLiveQuery(live.admin);
  const jobs = useLiveQuery(live.jobs);
  const d = q.data?.data;
  const tasks = useMemo(
    () => (d && jobs.data ? taskRows(jobs.data.data, d.jobs_next, Date.now()) : null),
    [d, jobs.data],
  );
  return (
    <div className="space-y-5">
      <PageHeader
        title={t("admin.pages.system.title")}
        description={t("admin.pages.system.description")}
      />
      {q.isError ? <ApiErrorNotice error={q.error} /> : null}
      {q.isLoading ? <TableSkeleton rows={6} cols={4} /> : null}
      {d ? (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <PartCard label={t("system.metrics.worker")} health={d.worker} />
            <PartCard label={t("system.metrics.provider")} health={d.quota.provider_status} />
            <MetricCard
              label={t("system.metrics.database")}
              value={bytes(d.database_bytes)}
              hint={t("system.metrics.databaseHint")}
            />
            <LastBackupCard section={d.backups} />
          </div>

          {jobs.isError ? <ApiErrorNotice error={jobs.error} /> : null}
          {tasks ? (
            <TasksPanel tasks={tasks} />
          ) : jobs.isError ? null : (
            <TableSkeleton rows={3} cols={2} />
          )}

          <div className="space-y-3">
            <QualityRow counts={d.quality} />
            <ErrorsFold section={d.errors} />
            {d.backups.data?.length ? <BackupsFold rows={d.backups.data} /> : null}
            <CapturesFold counts={d.captures} />
            <VersionsFold data={d} />
            <Fold title={t("system.tests.title")} testId="system-tests" lazy>
              <div className="grid items-start gap-4 p-4 lg:grid-cols-2">
                <SyntheticPanel />
                <ObservabilityTestPanel />
              </div>
            </Fold>
          </div>
        </>
      ) : null}
    </div>
  );
}

/** What a kind of the history load brings in ("season_stats"), in the reader's language when it is known. */
function backfillKind(kind: string): string {
  return translateOr(`system.backfill.kinds.${kind}`, kind.replace(/_/g, " "));
}

/** The history load by what it brings in: the page «Carga del histórico». */
export function BackfillPanel({ section }: { section: Section<BackfillProgress[]> }) {
  return (
    <Panel
      title={t("system.backfill.title")}
      subtitle={t("system.backfill.subtitle")}
      bodyClassName=""
    >
      <SectionView section={section}>
        {(rows) => {
          const total = rows.reduce((s, r) => s + r.total, 0);
          const done = rows.reduce((s, r) => s + r.done, 0);
          return (
            <>
              <div className="px-4 pt-3">
                <div className="flex items-baseline justify-between text-xs">
                  <span>
                    {t("system.backfill.progress", { done: int(done), total: int(total) })}
                  </span>
                  <StatusBadge tone={done === total ? "positive" : "info"}>
                    {done === total ? t("system.backfill.complete") : t("system.backfill.running")}
                  </StatusBadge>
                </div>
                <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full bg-primary"
                    style={{ width: `${total ? (done / total) * 100 : 0}%` }}
                  />
                </div>
              </div>
              <TableShell>
                <THead>
                  <TH>{t("system.backfill.headers.kind")}</TH>
                  <TH align="right">{t("system.backfill.headers.done")}</TH>
                  <TH align="right">{t("system.backfill.headers.pending")}</TH>
                  <TH align="right">{t("system.backfill.headers.running")}</TH>
                  <TH align="right">{t("system.backfill.headers.failed")}</TH>
                  <TH>{t("system.backfill.headers.lastCompleted")}</TH>
                </THead>
                <tbody>
                  {rows.map((r) => (
                    <TRow key={r.kind}>
                      <TD className="text-sm">{backfillKind(r.kind)}</TD>
                      <TD align="right">
                        <Numeric className="text-xs">
                          {int(r.done)} / {int(r.total)}
                        </Numeric>
                      </TD>
                      <TD align="right">
                        <Numeric muted={!r.pending} className="text-xs">
                          {int(r.pending)}
                        </Numeric>
                      </TD>
                      <TD align="right">
                        <Numeric muted={!r.running} className="text-xs">
                          {int(r.running)}
                        </Numeric>
                      </TD>
                      <TD align="right">
                        <Numeric
                          className={r.failed ? "text-xs text-negative" : "text-xs"}
                          muted={!r.failed}
                        >
                          {int(r.failed)}
                        </Numeric>
                      </TD>
                      <TD className="text-xs text-muted-foreground">
                        {r.last_completed_at ? utcDateTime(r.last_completed_at) : "—"}
                      </TD>
                    </TRow>
                  ))}
                </tbody>
              </TableShell>
            </>
          );
        }}
      </SectionView>
    </Panel>
  );
}
