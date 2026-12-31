/**
 * The notices on the reader's devices (plan UX, B7; sections 21, 34 and 35: «email y push por categoría, horas silenciosas y
 * estado del permiso por dispositivo»; «se apagan en un toque desde el perfil»), the first of «Avisos y correos» (UX-515).
 *
 * Only while the owner made notices available (FBI_PUSH and PrediGol's key, P12): until then nothing here says they
 * exist. This browser first - receiving, not yet, blocked (and how to allow it), cannot, or an iPhone in Safari (how to
 * install PrediGol) -; then what PrediGol warns about, with its rules (quiet hours and the daily ceiling); then the account's
 * devices with «Quitar», and a test notice.
 *
 * PushSectionView draws it from what it is given (a test renders it without a browser); PushSection acts.
 */
import { useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { BellOff, BellRing, Loader2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { buttonVariants } from "@/components/ui/button";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PushCategory, PushDevice, PushState } from "@/lib/api/v1/types_push";
import { t } from "@/lib/i18n";
import type { DeviceStatus } from "@/lib/push";
import { formatRelative, wallClock } from "@/lib/time";
import { track } from "@/lib/track";
import { InstallGuide } from "@/product/push/InstallGuide";
import { arrives, usePush } from "@/product/push/usePush";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { errorMessage } from "@/product/shared/States";
import { Group } from "./Block";
import { SwitchRow } from "./SwitchRow";

const CATEGORIES: readonly PushCategory[] = [
  "result",
  "picks",
  "pools",
  "lineup",
  "digest",
  "account",
];

function deviceName(d: PushDevice): string {
  return t("push.profile.device", {
    browser: t(`push.profile.families.${d.family}`),
    system: t(`push.profile.systems.${d.system}`),
  });
}

function Spin({ on }: { on: boolean }) {
  return on ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null;
}

export function PushSectionView({
  state,
  here,
  hereId,
  busy,
  failure,
  onEnable,
  onDisable,
  onToggle,
  onRemove,
  onTest,
  beside = null,
}: {
  state: PushState;
  /** This browser; null while it is being found out. */
  here: DeviceStatus | null;
  /** The account's device this browser is. */
  hereId: number | null;
  /** What is being done: "enable", "disable", "test", a category or "device:<id>". */
  busy: string | null;
  failure: string | null;
  onEnable: () => void;
  onDisable: () => void;
  onToggle: (category: PushCategory) => void;
  onRemove: (device: PushDevice) => void;
  onTest: () => void;
  /** Another place where they arrive, after this device: Telegram (UX-537). */
  beside?: ReactNode;
}) {
  const on = here === "on";
  // «Hoy hay picks» (UX-521): not for who chose to see no picks, nor from an API that does not have it yet
  const noPicks = useNoPrices() || state.categories.picks === undefined;
  return (
    <div className="space-y-5" data-testid="push-section">
      <Group title={t("push.profile.thisDevice")}>
        <div className="space-y-3" data-testid="push-here" data-status={here ?? "loading"}>
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
            <p className="flex min-w-0 flex-1 basis-52 items-start gap-2.5 text-sm">
              {on ? (
                <BellRing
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
                <span data-testid="push-here-status">{t(`push.profile.status.${here}`)}</span>
              )}
            </p>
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
            ) : null}
            {on ? (
              <button
                type="button"
                onClick={onDisable}
                disabled={busy !== null}
                data-testid="push-disable"
                className={buttonVariants({ variant: "secondary", size: "sm" })}
              >
                <Spin on={busy === "disable"} />
                {t("push.profile.disable")}
              </button>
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

      {beside}

      <Group title={t("push.profile.categories")} className="space-y-0 py-1.5">
        <ul className="divide-y divide-border">
          {CATEGORIES.filter((c) =>
            c === "picks" ? !noPicks : c !== "pools" || state.categories.pools !== undefined,
          ).map((category) => (
            <li key={category} data-testid={`push-category-${category}`}>
              <SwitchRow
                on={state.categories[category] === true}
                busy={busy === category}
                disabled={busy !== null}
                onToggle={() => onToggle(category)}
                title={t(`push.profile.category.${category}`)}
                help={t(`push.profile.categoryHelp.${category}`)}
              />
            </li>
          ))}
        </ul>
        <p className="border-t border-border py-3 text-xs text-muted-foreground">
          {t("push.profile.rules", {
            from: wallClock(state.quiet_start),
            to: wallClock(state.quiet_end),
            cap: state.daily_cap,
          })}
        </p>
      </Group>

      <Group
        title={t("push.profile.devices")}
        className="space-y-0 py-1.5"
        aside={
          arrives(state) ? (
            <button
              type="button"
              onClick={onTest}
              disabled={busy !== null}
              data-testid="push-test"
              className={buttonVariants({ variant: "text", size: "sm" })}
            >
              <Spin on={busy === "test"} />
              {t("push.profile.test")}
            </button>
          ) : null
        }
      >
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
      </Group>
    </div>
  );
}

export function PushSection({ beside = null }: { beside?: ReactNode }) {
  const qc = useQueryClient();
  const push = usePush();
  const [busy, setBusy] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const state = push.state;
  if (!state || !push.available) return push.loading ? null : <>{beside}</>;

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
    <PushSectionView
      beside={beside}
      state={state}
      here={push.device?.status ?? null}
      hereId={push.device?.deviceId ?? null}
      busy={busy}
      failure={failure}
      onEnable={enable}
      onDisable={() => void act("disable", push.disable)}
      onToggle={(category) =>
        void act(category, async () => {
          const on = !state.categories[category];
          const categories = await v1.updatePushCategories({ [category]: on });
          qc.setQueryData(live.push.queryKey, { ...state, categories });
          track(on ? "notification_enabled" : "notification_disabled", {
            channel: "push",
            category,
          });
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
    />
  );
}
