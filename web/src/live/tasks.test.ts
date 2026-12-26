/// <reference types="bun" />
/** UX-518: the tasks of «Estado del sistema» - each one of the worker has a name and a place, and the ones that ask for a look come first. */
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import en from "@/locales/en/admin.json";
import es from "@/locales/es/admin.json";
import type { JobHealth } from "@/lib/api/v1/types";
import { AREA_TASKS, areaOf, nextRuns, taskRows, taskState, typeOf } from "./tasks";

const NOW = Date.parse("2026-12-26T15:00:00Z");
const job = (job_type: string, over: Partial<JobHealth> = {}): JobHealth => ({
  job_type,
  runs_24h: 10,
  failed_24h: 0,
  partial_24h: 0,
  api_calls_24h: 0,
  last_status: "completed",
  last_started_at: "2026-12-26T14:50:00Z",
  last_success_at: "2026-12-26T14:50:00Z",
  last_error: null,
  mean_duration_ms: 1000,
  next_run_at: null,
  ...over,
});

describe("the name and the place of each task", () => {
  const BACKEND = join(import.meta.dir, "..", "..", "..", "backend");
  const scheduler = readFileSync(join(BACKEND, "apps", "worker", "scheduler.py"), "utf8");
  const scheduled = [...scheduler.matchAll(/\bid="([a-z0-9_]+)"/g)].map((m) => typeOf(m[1]!));

  test("every task the worker schedules has both, in the two languages", () => {
    const types = [...new Set(scheduled)];
    expect(types.length).toBeGreaterThan(70);
    expect(types.filter((x) => areaOf(x) === "other")).toEqual([]);
    for (const names of [es.jobs, en.jobs] as Array<Record<string, string>>)
      expect(types.filter((x) => !names[x])).toEqual([]);
  });

  test("a task is in one place, and every one placed has its name", () => {
    const placed = Object.values(AREA_TASKS).flat();
    expect(new Set(placed).size).toBe(placed.length);
    for (const names of [es.jobs, en.jobs] as Array<Record<string, string>>) {
      expect(placed.filter((x) => !names[x])).toEqual([]);
      // two tasks with one name could not be told apart in the list
      const said = placed.map((x) => names[x]!);
      expect(said.filter((name, i) => said.indexOf(name) !== i)).toEqual([]);
    }
  });

  test("the daily review, the retry, the catch-up and the nightly fill are runs of the same task", () => {
    expect(typeOf("player_history_sweep")).toBe("player_history");
    expect(typeOf("availability_refresh_retry_0840")).toBe("availability_refresh");
    expect(typeOf("intel_nightly_catch_up")).toBe("intel_nightly");
    expect(typeOf("period_backfill_2230")).toBe("period_backfill");
    expect(typeOf("period_backfill_resume")).toBe("period_backfill");
    expect(typeOf("live_odds")).toBe("live_odds_capture");
    expect(typeOf("research_v2_weekly")).toBe("research_v2_weekly");
  });
});

describe("how a task is", () => {
  test("by its last run, then by the hour it was due", () => {
    const at = (minutes: number): string => new Date(NOW + minutes * 60_000).toISOString();
    expect(taskState(job("x"), at(5), NOW)).toBe("ok");
    expect(taskState(job("x", { last_status: "failed" }), at(5), NOW)).toBe("failed");
    expect(taskState(job("x", { last_status: "stale" }), at(5), NOW)).toBe("failed");
    expect(taskState(job("x"), at(-10), NOW)).toBe("ok");
    expect(taskState(job("x"), at(-16), NOW)).toBe("overdue");
    expect(taskState(job("x", { last_status: "interrupted" }), at(5), NOW)).toBe("cut");
    // at its cap, or done in part: what is left goes in the next run, and nobody has to do anything
    expect(taskState(job("x", { last_status: "aborted" }), at(5), NOW)).toBe("ok");
    expect(taskState(job("x", { last_status: "partial" }), at(5), NOW)).toBe("ok");
    expect(taskState(undefined, at(5), NOW)).toBe("ok");
  });

  test("the next run of a task is the soonest of its hours", () => {
    const next = nextRuns({
      period_backfill_2230: "2026-12-26T22:30:00Z",
      period_backfill_0050: "2026-12-27T00:50:00Z",
      live_odds: "2026-12-26T15:00:20Z",
      channel_daily: null,
    });
    expect(next.get("period_backfill")).toBe("2026-12-26T22:30:00Z");
    expect(next.get("live_odds_capture")).toBe("2026-12-26T15:00:20Z");
    expect(next.has("channel_daily")).toBe(false);
  });

  test("the ones that ask for a look first; an import of last month that failed is history", () => {
    const rows = taskRows(
      [
        job("odds_capture"),
        job("news_stories", { last_status: "interrupted", last_error: "restart" }),
        job("fixtures_sync", { last_status: "failed", last_error: "HTTP 503" }),
        job("raw_replay", { last_status: "failed", last_started_at: "2026-11-20T10:00:00Z" }),
        job("backtest", { last_status: "completed", last_error: "an old one" }),
      ],
      {
        odds_capture: "2026-12-26T15:01:00Z",
        news_stories: "2026-12-26T15:20:00Z",
        fixtures_sync: "2026-12-26T18:00:00Z",
        elo_refresh: "2026-12-26T13:00:00Z",
      },
      NOW,
    );
    expect(rows.map((r) => [r.type, r.state])).toEqual([
      ["fixtures_sync", "failed"],
      ["elo_refresh", "overdue"],
      ["news_stories", "cut"],
      ["backtest", "ok"],
      ["odds_capture", "ok"],
    ]);
    expect(rows[0]!.error).toBe("HTTP 503");
    expect(rows.find((r) => r.type === "backtest")!.error).toBeNull();
    expect(rows.find((r) => r.type === "elo_refresh")!.lastAt).toBeNull();
  });
});
