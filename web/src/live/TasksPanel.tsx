/**
 * The engine's tasks on «Estado del sistema» (UX-518): first the ones that ask for a look, each with what happened and, folded, the words of
 * the machine; then all of them by what they do, found by their name. When every one is well, one line says so.
 */
import { Check, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import { StatusBadge, type BadgeTone } from "@/components/primitives/StatusBadge";
import { Input } from "@/components/ui/input";
import { Fold } from "@/admin/Fold";
import { holds } from "@/lib/fold";
import { relative, utcDateTime } from "./format";
import { jobLabel } from "./labels";
import { AREAS, type TaskRow, type TaskState } from "./tasks";
import { t } from "./texts/system";

const TONE: Readonly<Record<TaskState, BadgeTone>> = {
  failed: "negative",
  overdue: "warning",
  cut: "warning",
  ok: "positive",
};

function stateText(task: TaskRow): string {
  if (task.state === "overdue")
    return t("system.tasks.state.overdue", { when: relative(task.nextAt) });
  return t(`system.tasks.state.${task.state === "cut" ? "cut" : "failed"}`);
}

/** «última vez hace 4 min · próxima en 6 min»; a due one whose hour is this minute is not announced twice. */
function whenText(task: TaskRow, now: number): string {
  const due = task.nextAt !== null && Date.parse(task.nextAt) - now < 45_000;
  return [
    task.lastAt ? t("system.tasks.last", { when: relative(task.lastAt, now) }) : null,
    task.nextAt
      ? due
        ? t("system.tasks.dueNow")
        : t("system.tasks.next", { when: relative(task.nextAt, now) })
      : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function Attention({ task }: { task: TaskRow }) {
  return (
    <li className="px-4 py-3" data-testid={`task-${task.type}`} data-state={task.state}>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <span className="min-w-0 break-words text-sm font-semibold">{jobLabel(task.type)}</span>
        <StatusBadge tone={TONE[task.state]}>{stateText(task)}</StatusBadge>
      </div>
      <p className="mt-0.5 text-caption text-muted-foreground">
        {task.lastGoodAt
          ? t("system.tasks.lastGood", { when: relative(task.lastGoodAt) })
          : t("system.tasks.never")}
        {task.nextAt && task.state !== "overdue"
          ? ` · ${t("system.tasks.next", { when: relative(task.nextAt) })}`
          : ""}
      </p>
      {task.error ? (
        <details className="mt-1 text-caption">
          <summary className="tap-y relative w-fit cursor-pointer text-primary hover:underline">
            {t("system.tasks.technical")}
          </summary>
          <p className="mt-1 break-words text-muted-foreground">{task.error}</p>
        </details>
      ) : null}
    </li>
  );
}

/** Every task by what it does; the search leaves the ones whose name holds what is written. */
function AllTasks({ tasks }: { tasks: readonly TaskRow[] }) {
  const [text, setText] = useState("");
  const now = Date.now();
  const groups = useMemo(() => {
    const named = tasks
      .map((task) => ({ task, name: jobLabel(task.type) }))
      .filter((x) => holds(x.name, text))
      .sort((a, b) => a.name.localeCompare(b.name));
    return AREAS.map((area) => ({ area, rows: named.filter((x) => x.task.area === area) })).filter(
      (g) => g.rows.length > 0,
    );
  }, [tasks, text]);
  return (
    <div className="p-4">
      <label className="relative block sm:max-w-sm">
        <span className="sr-only">{t("system.tasks.search")}</span>
        <Search
          aria-hidden
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-subtle-foreground"
        />
        <Input
          type="search"
          fieldSize="sm"
          className="pl-9"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={t("system.tasks.search")}
          data-testid="tasks-search"
        />
      </label>
      {groups.length === 0 ? (
        <p className="mt-4 text-sm text-muted-foreground" role="status">
          {t("system.tasks.noMatch")}
        </p>
      ) : (
        <div className="mt-4 columns-1 gap-8 lg:columns-2">
          {groups.map(({ area, rows }) => (
            <section key={area} className="mb-5 break-inside-avoid-column">
              <h3 className="text-label text-subtle-foreground">
                {t(`system.tasks.areas.${area}`)}
              </h3>
              <ul className="mt-1 divide-y divide-border">
                {rows.map(({ task, name }) => (
                  <li key={task.type} className="py-2">
                    <div className="flex items-baseline justify-between gap-3">
                      <span className="min-w-0 break-words text-sm">{name}</span>
                      {task.failed24h > 0 ? (
                        <span className="shrink-0 text-caption text-warning">
                          {t("system.tasks.failedToday", { count: task.failed24h })}
                        </span>
                      ) : null}
                    </div>
                    <p
                      className="text-caption text-muted-foreground"
                      title={task.lastAt ? utcDateTime(task.lastAt) : undefined}
                    >
                      {whenText(task, now)}
                    </p>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      <Link
        to="/admin/data-quality"
        className="tap-y relative text-caption font-semibold text-primary hover:underline"
      >
        {t("system.tasks.more")}
      </Link>
    </div>
  );
}

export function TasksPanel({ tasks }: { tasks: readonly TaskRow[] }) {
  const attention = tasks.filter((task) => task.state !== "ok");
  return (
    <section className="space-y-3" aria-labelledby="system-tasks" data-testid="tasks-panel">
      <h2 id="system-tasks" className="text-title">
        {attention.length
          ? t("system.tasks.attention", { count: attention.length })
          : t("system.tasks.title")}
      </h2>
      <div className="surface-panel overflow-hidden rounded-card">
        {attention.length ? (
          <ul className="divide-y divide-border">
            {attention.map((task) => (
              <Attention key={task.type} task={task} />
            ))}
          </ul>
        ) : (
          <p
            className="flex min-h-14 items-center gap-3 px-4 py-3 text-sm"
            data-testid="tasks-all-good"
          >
            <Check aria-hidden className="h-5 w-5 shrink-0 text-positive" />
            {t("system.tasks.allGood", { count: tasks.length })}
          </p>
        )}
      </div>
      <Fold title={t("system.tasks.all", { count: tasks.length })} testId="tasks-all">
        <AllTasks tasks={tasks} />
      </Fold>
    </section>
  );
}
