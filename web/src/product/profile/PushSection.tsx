/**
 * The notices on the reader's devices (plan UX, B7; sections 21, 34 and 35; UX-594), the first of «Avisos y correos» (UX-515).
 *
 * Only while the owner made notices available (FBI_PUSH and PrediGol's key, P12): until then nothing here says they exist. In the order of
 * the owner's board: this device - receiving, not yet, blocked (and how to fix it), cannot, or an iPhone in Safari (how to install
 * PrediGol) -; how much («Lo importante», «Todo», «Elijo yo»); what, in three groups - their teams, with the way to choose for one of them,
 * what they save and PrediGol's -; the hours in which nothing arrives; the account's devices with «Quitar»; and the way to find out why
 * they do not arrive. A switch turned on «Lo importante» or «Todo» is a choice: from then on, «Elijo yo».
 *
 * PushSectionView draws it from what it is given (a test renders it without a browser); PushSection acts.
 */
import { useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BellOff, CheckCircle2, ChevronRight, Loader2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { buttonVariants } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PushDevice, PushLevel, PushState, PushSystem } from "@/lib/api/v1/types_push";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import type { DeviceStatus } from "@/lib/push";
import { formatRelative, wallClock } from "@/lib/time";
import { track } from "@/lib/track";
import { InstallGuide } from "@/product/push/InstallGuide";
import { NoticesCheck } from "@/product/push/NoticesCheck";
import { TeamsNotices, type NoticeTeam } from "@/product/push/TeamNotices";
import {
  flipped,
  OUR_ROWS,
  rowOn,
  SAVED_ROWS,
  TEAM_ROWS,
  type NoticeRow,
} from "@/product/push/topics";
import { usePush } from "@/product/push/usePush";
import { dayAndHour, placeOf, placeText, thisSystem } from "@/product/push/words";
import { errorMessage } from "@/product/shared/States";
import { Group } from "./Block";
import { SwitchRow } from "./SwitchRow";

const LEVELS: readonly PushLevel[] = ["important", "all", "mine"];

function deviceName(d: PushDevice): string {
  return t("push.profile.device", {
    browser: t(`push.profile.families.${d.family}`),
    system: t(`push.profile.systems.${d.system}`),
  });
}

function Spin({ on }: { on: boolean }) {
  return on ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null;
}

/** The hour «22:00» as the reader's clock says it, in a list of the day's twenty-four. */
function Hour({
  id,
  label,
  value,
  onChange,
}: {
  id: string;
  label: string;
  value: number;
  onChange: (hour: number) => void;
}) {
  return (
    <label htmlFor={id} className="min-w-0 flex-1 space-y-1">
      <span className="block text-xs text-muted-foreground">{label}</span>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        data-testid={id}
        className="h-11 w-full rounded-field border border-border-strong bg-card px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {Array.from({ length: 24 }, (_, hour) => (
          <option key={hour} value={hour}>
            {wallClock(`${String(hour).padStart(2, "0")}:00`)}
          </option>
        ))}
      </select>
    </label>
  );
}

const hourOf = (hhmm: string) => Number(hhmm.slice(0, 2));

/** «No molestar»: the hours in a line, and changed in the same card. */
function QuietHours({
  state,
  busy,
  onSave,
}: {
  state: Pick<PushState, "quiet_start" | "quiet_end">;
  busy: boolean;
  onSave: (start: number, end: number) => Promise<void>;
}) {
  const [editing, setEditing] = useState<{ start: number; end: number } | null>(null);
  const none = state.quiet_start === state.quiet_end;
  if (!editing) {
    return (
      <div className="flex items-center justify-between gap-4" data-testid="push-quiet">
        <div className="min-w-0">
          <p className="text-sm font-medium" data-testid="push-quiet-hours">
            {none
              ? t("push.profile.quietNone")
              : t("push.profile.quietHours", {
                  from: wallClock(state.quiet_start),
                  to: wallClock(state.quiet_end),
                })}
          </p>
          <p className="text-xs text-muted-foreground">
            {t(none ? "push.profile.quietNoneHelp" : "push.profile.quietHelp")}
          </p>
        </div>
        <button
          type="button"
          onClick={() =>
            // with none, the hours of a night: what they would choose first
            setEditing(
              none
                ? { start: 22, end: 7 }
                : { start: hourOf(state.quiet_start), end: hourOf(state.quiet_end) },
            )
          }
          data-testid="push-quiet-change"
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          {t("push.profile.change")}
        </button>
      </div>
    );
  }
  const send = (start: number, end: number) => void onSave(start, end).then(() => setEditing(null));
  return (
    <div className="space-y-3" data-testid="push-quiet-form">
      <div className="flex gap-3">
        <Hour
          id="push-quiet-from"
          label={t("push.profile.from")}
          value={editing.start}
          onChange={(start) => setEditing({ ...editing, start })}
        />
        <Hour
          id="push-quiet-to"
          label={t("push.profile.to")}
          value={editing.end}
          onChange={(end) => setEditing({ ...editing, end })}
        />
      </div>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => send(editing.start, editing.end)}
          disabled={busy}
          data-testid="push-quiet-save"
          className={buttonVariants({ variant: "primary", size: "sm" })}
        >
          <Spin on={busy} />
          {t("push.profile.saveQuiet")}
        </button>
        <button
          type="button"
          onClick={() => setEditing(null)}
          disabled={busy}
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          {t("push.profile.cancel")}
        </button>
      </div>
      {none ? null : (
        <button
          type="button"
          onClick={() => send(0, 0)}
          disabled={busy}
          data-testid="push-quiet-none"
          className="tap-y relative text-sm font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
        >
          {t("push.profile.anyHour")}
        </button>
      )}
    </div>
  );
}

export function PushSectionView({
  state,
  here,
  hereId,
  system,
  busy,
  failure,
  teamsAside = null,
  noTeams,
  onEnable,
  onDisable,
  onLevel,
  onRow,
  onQuiet,
  onRemove,
  onTest,
  onCheck,
  beside = null,
}: {
  state: PushState;
  /** This browser; null while it is being found out. */
  here: DeviceStatus | null;
  /** The account's device this browser is. */
  hereId: number | null;
  system: PushSystem;
  /** What is being done: "enable", "disable", "test", "quiet", a level, a row or "device:<id>". */
  busy: string | null;
  failure: string | null;
  /** The way to choose for one team, in the line of «Tus equipos». */
  teamsAside?: ReactNode;
  /** They follow nobody: nothing of a team would be told. */
  noTeams: boolean;
  onEnable: () => void;
  onDisable: () => void;
  onLevel: (level: PushLevel) => void;
  onRow: (row: NoticeRow) => void;
  onQuiet: (start: number, end: number) => Promise<void>;
  onRemove: (device: PushDevice) => void;
  onTest: () => void;
  onCheck: () => void;
  /** What goes after the devices: the bot, to ask it (UX-605). */
  beside?: ReactNode;
}) {
  const on = here === "on";
  const place = placeText(placeOf(system));
  // not for who chose to see no picks: nothing here speaks of one
  const noPicks = useNoPrices();
  const last = state.devices.find((d) => d.id === hereId)?.last_ok_at ?? null;
  const rows = (all: readonly NoticeRow[]) => (
    <ul className="divide-y divide-border">
      {all
        .filter((row) => !(noPicks && row.picks) && !(row.extra && state.level === "important"))
        .map((row) => (
          <li key={row.key} data-testid={`push-row-${row.key}`}>
            <SwitchRow
              on={rowOn(row, state.categories)}
              busy={busy === row.key}
              disabled={busy !== null}
              onToggle={() => onRow(row)}
              title={t(`push.profile.row.${row.key}.title`)}
              help={t(`push.profile.row.${row.key}.help`)}
            />
          </li>
        ))}
    </ul>
  );
  return (
    <div className="space-y-5" data-testid="push-section">
      <Group title={t("push.profile.thisDevice")}>
        <div className="space-y-3" data-testid="push-here" data-status={here ?? "loading"}>
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
            <div className="flex min-w-0 flex-1 basis-52 items-start gap-2.5 text-sm">
              {on ? (
                <CheckCircle2
                  aria-hidden
                  className="mt-0.5 h-[1.125rem] w-[1.125rem] shrink-0 text-primary"
                />
              ) : (
                <BellOff
                  aria-hidden
                  className="mt-0.5 h-[1.125rem] w-[1.125rem] shrink-0 text-muted-foreground"
                />
              )}
              {here === null ? (
                <Spin on />
              ) : (
                <div className="min-w-0">
                  <p data-testid="push-here-status" className={on ? "font-medium" : undefined}>
                    {t(`push.profile.status.${here}`, { place })}
                  </p>
                  {on ? (
                    <p className="text-xs text-muted-foreground" data-testid="push-here-last">
                      {last
                        ? t("push.profile.last", { when: dayAndHour(last) })
                        : t("push.profile.noLast")}
                    </p>
                  ) : null}
                </div>
              )}
            </div>
            {here === "off" ? (
              <button
                type="button"
                onClick={onEnable}
                disabled={busy !== null}
                data-testid="push-enable"
                className={buttonVariants({ variant: "primary", size: "sm" })}
              >
                <Spin on={busy === "enable"} />
                {t("push.profile.enable")}
              </button>
            ) : here === "denied" ? (
              <button
                type="button"
                onClick={onCheck}
                data-testid="push-fix"
                className={buttonVariants({ variant: "secondary", size: "sm" })}
              >
                {t("push.profile.how")}
              </button>
            ) : null}
            {on ? (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={onTest}
                  disabled={busy !== null}
                  data-testid="push-test"
                  className={buttonVariants({ variant: "secondary", size: "sm" })}
                >
                  <Spin on={busy === "test"} />
                  {t("push.profile.test")}
                </button>
                <button
                  type="button"
                  onClick={onDisable}
                  disabled={busy !== null}
                  data-testid="push-disable"
                  className={buttonVariants({ variant: "text", size: "sm" })}
                >
                  <Spin on={busy === "disable"} />
                  {t("push.profile.disable")}
                </button>
              </div>
            ) : null}
          </div>
          {here === "needs_install" ? <InstallGuide platform="ios" /> : null}
          {failure ? (
            <p role="alert" className="text-xs text-negative" data-testid="push-failure">
              {failure}
            </p>
          ) : null}
        </div>
      </Group>

      <Group title={t("push.profile.howMuch")} bare>
        <Segmented
          full
          size="lg"
          value={state.level}
          onChange={onLevel}
          label={t("push.profile.howMuch")}
          testId="push-level"
          options={LEVELS.map((level) => ({
            value: level,
            label: t(`push.profile.level.${level}`),
          }))}
        />
        <p className="text-xs text-muted-foreground" data-testid="push-level-help">
          {t(
            `push.profile.levelHelp.${noPicks && state.level === "important" ? "importantNoPicks" : state.level}`,
          )}
        </p>
      </Group>

      <Group title={t("push.profile.teams")} aside={teamsAside} className="space-y-0 py-1.5">
        {noTeams ? (
          <p className="flex flex-wrap items-center gap-x-2 border-b border-border py-3 text-sm text-muted-foreground">
            {t("push.profile.noTeams")}
            <Link
              to="/profile/$section"
              params={{ section: "football" }}
              data-testid="push-choose-teams"
              className="tap-y relative font-medium text-primary hover:underline"
            >
              {t("push.profile.chooseTeams")}
            </Link>
          </p>
        ) : null}
        {rows(TEAM_ROWS)}
      </Group>

      {noPicks ? null : (
        <Group title={t("push.profile.saved")} className="space-y-0 py-1.5">
          {rows(SAVED_ROWS)}
        </Group>
      )}

      <Group title={t("push.profile.ours")} className="space-y-0 py-1.5">
        {rows(OUR_ROWS)}
      </Group>

      <Group title={t("push.profile.quiet")}>
        <QuietHours state={state} busy={busy === "quiet"} onSave={onQuiet} />
      </Group>

      <Group title={t("push.profile.devices")} className="space-y-0 py-1.5">
        {state.devices.length === 0 ? (
          <p className="py-3 text-sm text-muted-foreground" data-testid="push-no-devices">
            {t("push.profile.noDevices")}
          </p>
        ) : (
          <ul className="divide-y divide-border" data-testid="push-devices">
            {state.devices.map((d) => {
              const name = deviceName(d);
              return (
                <li
                  key={d.id}
                  className="flex min-h-14 items-center justify-between gap-3 py-2"
                  data-testid="push-device"
                  data-id={d.id}
                >
                  <span className="min-w-0">
                    <span className="block text-sm font-medium">
                      {name}{" "}
                      {d.id === hereId ? (
                        <span className="ml-0.5 whitespace-nowrap rounded-full border border-primary/40 px-1.5 py-0.5 text-micro text-primary">
                          {t("push.profile.here")}
                        </span>
                      ) : null}
                    </span>
                    <span className="block text-xs text-muted-foreground">
                      {[
                        d.installed ? t("push.profile.installed") : null,
                        d.last_ok_at
                          ? t("push.profile.lastOk", { when: formatRelative(d.last_ok_at) })
                          : t("push.profile.never"),
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  </span>
                  <button
                    type="button"
                    onClick={() => onRemove(d)}
                    disabled={busy !== null}
                    aria-label={t("push.profile.removeLabel", { device: name })}
                    data-testid="push-device-remove"
                    className={buttonVariants({ variant: "secondary", size: "sm" })}
                  >
                    <Spin on={busy === `device:${d.id}`} />
                    {t("push.profile.remove")}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        <button
          type="button"
          onClick={onCheck}
          data-testid="push-check"
          className="flex min-h-12 w-full items-center justify-between gap-3 border-t border-border py-2.5 text-left text-sm font-medium text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t("push.profile.checkLink")}
          <ChevronRight aria-hidden className="h-4 w-4 shrink-0" />
        </button>
      </Group>

      {beside}
    </div>
  );
}

/** «Junior y 2 más ›»: the way to choose for one of them. */
function teamsText(teams: readonly NoticeTeam[]): string {
  const [first, ...rest] = teams;
  return rest.length === 0
    ? (first?.name ?? "")
    : t("push.profile.teamsAside", { team: first!.name, count: rest.length });
}

export function PushSection({ beside = null }: { beside?: ReactNode }) {
  const qc = useQueryClient();
  const push = usePush();
  const favorites = useQuery(live.favorites);
  const [busy, setBusy] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const state = push.state;
  if (!state || !push.available) return push.loading ? null : <>{beside}</>;
  const teams: NoticeTeam[] = (favorites.data?.teams ?? []).flatMap((team) =>
    state.teams.some((x) => x.team_id === team.id)
      ? [{ id: team.id, name: team.name, logo_url: team.logo_url ?? null }]
      : [],
  );

  function enable() {
    setBusy("enable");
    setFailure(null);
    // the browser's question first, from this tap
    void push.enable().then((result) => {
      setBusy(null);
      if (result.ok) toast(t("push.offer.done"));
      else if (result.reason === "denied") setFailure(t("push.offer.denied"));
      else if (result.reason === "failed") {
        setFailure(result.error ? errorMessage(result.error) : t("push.offer.failed"));
      }
    });
  }

  async function act(what: string, run: () => Promise<void>) {
    setBusy(what);
    setFailure(null);
    try {
      await run();
    } catch (err) {
      setFailure(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <PushSectionView
        beside={beside}
        state={state}
        here={push.device?.status ?? null}
        hereId={push.device?.deviceId ?? null}
        system={thisSystem()}
        busy={busy}
        failure={failure}
        noTeams={state.teams.length === 0}
        teamsAside={
          <TeamsNotices
            teams={teams}
            push={push}
            trigger={(open) => (
              <button
                type="button"
                onClick={open}
                data-testid="push-teams"
                className="tap-y relative inline-flex min-w-0 items-center gap-0.5 text-sm font-medium text-primary hover:underline"
              >
                <span className="truncate">{teamsText(teams)}</span>
                <ChevronRight aria-hidden className="h-4 w-4 shrink-0" />
              </button>
            )}
          />
        }
        onEnable={enable}
        onDisable={() => void act("disable", push.disable)}
        onLevel={(level) =>
          void act(level, async () => {
            qc.setQueryData(live.push.queryKey, await v1.updatePushLevel(level));
          })
        }
        onRow={(row) =>
          void act(row.key, async () => {
            const change = flipped(row, state.categories);
            await v1.updatePushCategories(change);
            // the level is theirs from now on, and what a team without its own choice gets has changed too
            await push.refresh();
            for (const category of row.categories) {
              track(change[category] ? "notification_enabled" : "notification_disabled", {
                channel: "push",
                category,
              });
            }
          })
        }
        onQuiet={(start, end) =>
          act("quiet", async () => {
            qc.setQueryData(live.push.queryKey, await v1.updatePushQuiet(start, end));
          })
        }
        onRemove={(device) =>
          void act(`device:${device.id}`, async () => {
            if (device.id === push.device?.deviceId) {
              await push.disable();
            } else {
              await v1.unsubscribePush({ device_id: device.id });
              track("notification_disabled", { channel: "push", category: "device" });
              await push.refresh();
            }
            toast(t("push.profile.removed"));
          })
        }
        onTest={() =>
          void act("test", async () => {
            await v1.sendTestPush();
            toast(t("push.profile.testSent"));
          })
        }
        onCheck={() => setChecking(true)}
      />
      <NoticesCheck push={push} open={checking} onOpenChange={setChecking} />
    </>
  );
}
