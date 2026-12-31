/**
 * «Avisarme los días con picks» (UX-521), beside the title of the day's picks: one notice a day, and only on a day with picks. Every
 * reader who receives notices gets it (UX-535), so the bell is lit for them and a tap takes it back; for who receives none, a tap turns
 * them on here - the same gesture as the bell of a match (MatchBell). Where this device cannot (an iPhone without the app, a browser that
 * blocked them) the notice still waits in «Avisos», and the sheet says so. The same switch is in the profile.
 *
 * It is always in the title's row, so it moves nothing when it comes.
 */
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Bell, BellRing, Loader2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PushState } from "@/lib/api/v1/types_push";
import { t } from "@/lib/i18n";
import type { DeviceStatus } from "@/lib/push";
import { wallClock } from "@/lib/time";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import { buttonVariants } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { errorMessage } from "@/product/shared/States";
import { InstallGuide } from "./InstallGuide";
import { usePush } from "./usePush";
import { placeOf, placeText, thisSystem } from "./words";

/** What the sheet says and its button, from what it is given: a test draws it without a browser. */
export function PicksBellView({
  on,
  here,
  receives,
  inbox,
  busy,
  note,
  quiet,
  onSave,
  onRemove,
}: {
  on: boolean;
  /** This browser; null while it is being found out. */
  here: DeviceStatus | null;
  /** Some device of the account receives notices. */
  receives: boolean;
  /** «Avisos» is open to the account: a notice waits there too. */
  inbox: boolean;
  busy: boolean;
  note: string | null;
  /** The hours in which nothing arrives; null with none. */
  quiet: { from: string; to: string } | null;
  onSave: () => void;
  onRemove: () => void;
}) {
  const cannot = isCannot(here, receives);
  const blocked = cannot && !inbox;
  return (
    <>
      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-3">
        {cannot ? (
          <div className="space-y-2" data-testid="picks-bell-cannot">
            <p className="text-sm">
              {t(`push.profile.status.${here}`, { place: placeText(placeOf(thisSystem())) })}
            </p>
            {here === "needs_install" ? <InstallGuide platform="ios" /> : null}
            {blocked ? null : <p className="text-sm">{t("push.picks.inbox")}</p>}
          </div>
        ) : !receives ? (
          <p className="text-sm">{t("push.bell.needsDevice")}</p>
        ) : here === "on" ? null : (
          <p className="text-caption text-muted-foreground">{t("push.bell.elsewhere")}</p>
        )}
        {quiet ? (
          <p className="text-caption text-muted-foreground">{t("push.picks.hours", quiet)}</p>
        ) : null}
        {note ? (
          <p role="alert" className="text-sm text-negative" data-testid="picks-bell-note">
            {note}
          </p>
        ) : null}
      </div>
      {on || !blocked ? (
        <div className="flex border-t border-border px-4 pb-[calc(0.75rem+env(safe-area-inset-bottom))] pt-3">
          <button
            type="button"
            onClick={on ? onRemove : onSave}
            disabled={busy || (!on && !receives && here === null)}
            data-testid={on ? "picks-bell-remove" : "picks-bell-save"}
            className={cn(
              buttonVariants({ variant: on ? "secondary" : "primary" }),
              "min-h-11 flex-1",
            )}
          >
            {busy ? <Loader2 aria-hidden className="animate-spin" /> : null}
            {t(
              on
                ? "push.picks.remove"
                : receives || cannot
                  ? "push.picks.add"
                  : "push.bell.saveEnable",
            )}
          </button>
        </div>
      ) : null}
    </>
  );
}

/** Whether the reader gets the notice: they did not leave it and some device receives it or, where this one cannot, «Avisos» keeps it. */
export function isOn({
  wanted,
  here,
  receives,
  inbox,
}: {
  wanted: boolean;
  here: DeviceStatus | null;
  receives: boolean;
  inbox: boolean;
}): boolean {
  return wanted && (receives || (inbox && isCannot(here, receives)));
}

/** No device of the account receives notices and this one cannot either. */
function isCannot(here: DeviceStatus | null, receives: boolean): boolean {
  return !receives && (here === "needs_install" || here === "denied" || here === "unsupported");
}

export function PicksBell({
  short = false,
}: {
  /** On a phone, the bell alone: the row has something else at its right. */
  short?: boolean;
}) {
  const auth = useAuth();
  const signedIn = auth.status === "signed-in" && (auth.user?.consents_due ?? []).length === 0;
  const push = usePush(signedIn);
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const state = push.state;
  if (!signedIn || !push.available || !state) return null;
  const wanted = state.categories.picks;

  const here = push.device?.status ?? null;
  const receives = push.receives;
  const inbox = auth.user?.inbox === true;
  const on = isOn({ wanted, here, receives, inbox });

  async function choose(next: boolean) {
    try {
      const categories = await v1.updatePushCategories({ picks: next });
      qc.setQueryData<PushState>(
        live.push.queryKey,
        (was) => was && { ...was, level: "mine", categories },
      );
      track(next ? "notification_enabled" : "notification_disabled", {
        channel: "push",
        category: "picks",
      });
      toast(t(next ? "push.picks.saved" : "push.picks.removed"));
      setOpen(false);
    } catch (err) {
      setNote(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function save() {
    setBusy(true);
    setNote(null);
    if (receives || isCannot(here, receives)) {
      void choose(true);
      return;
    }
    // the browser's question first, from this tap
    void push.enable().then((result) => {
      if (result.ok || (inbox && result.reason === "denied")) {
        void choose(true);
        return;
      }
      setBusy(false);
      if (result.reason !== "dismissed") {
        setNote(t(result.reason === "denied" ? "push.offer.denied" : "push.offer.failed"));
      }
    });
  }

  const label = t(on ? "push.picks.on" : "push.picks.title");
  return (
    <Sheet
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        setNote(null);
      }}
    >
      <SheetTrigger asChild>
        <button
          type="button"
          aria-pressed={on}
          aria-label={label}
          title={label}
          data-testid="picks-bell"
          data-on={on ? "1" : "0"}
          className={cn(
            "tap relative inline-flex h-8 min-w-8 items-center justify-center gap-1.5 rounded-full border px-2 text-caption font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            short ? "sm:px-3" : "px-3",
            on
              ? "border-gold/60 bg-gold-soft text-gold-strong"
              : "border-border-strong bg-card text-foreground-soft hover:text-foreground",
          )}
        >
          {on ? (
            <BellRing aria-hidden className="h-4 w-4 shrink-0" />
          ) : (
            <Bell aria-hidden className="h-4 w-4 shrink-0" />
          )}
          <span className={cn(short && "hidden sm:inline")}>
            {t(on ? "push.picks.onShort" : "push.picks.add")}
          </span>
        </button>
      </SheetTrigger>
      <SheetContent
        side="bottom"
        closeLabel={t("common.close")}
        data-testid="picks-bell-sheet"
        className="mx-auto flex max-h-[88dvh] max-w-lg flex-col gap-0 p-0 pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)]"
      >
        <SheetHeader className="px-4 pb-1 pr-14 pt-4 text-left">
          <SheetTitle className="font-display text-base">{t("push.picks.title")}</SheetTitle>
          <SheetDescription className="text-sm">{t("push.picks.help")}</SheetDescription>
        </SheetHeader>
        <PicksBellView
          on={on}
          here={here}
          receives={receives}
          inbox={inbox}
          busy={busy}
          note={note}
          quiet={
            state.quiet_start === state.quiet_end
              ? null
              : { from: wallClock(state.quiet_start), to: wallClock(state.quiet_end) }
          }
          onSave={save}
          onRemove={() => {
            setBusy(true);
            setNote(null);
            void choose(false);
          }}
        />
      </SheetContent>
    </Sheet>
  );
}
