/**
 * Saving a choice about the notices from a sheet - a match's, a team's - and turning them on here first when the account has nowhere to
 * receive them: the browser's own question comes from that same tap (plan UX, B7).
 */
import { useState } from "react";
import { t } from "@/lib/i18n";
import type { DeviceStatus } from "@/lib/push";
import { errorMessage } from "@/product/shared/States";
import type { PushView } from "./usePush";

export interface NoticeSave {
  busy: boolean;
  note: string | null;
  clear: () => void;
  /** This browser; null while it is being found out. */
  here: DeviceStatus | null;
  /** No device of the account receives notices and this one cannot either. */
  cannot: boolean;
  /** The tap turns the notices on here before it saves. */
  turnsOn: boolean;
  /** Straight to the server. */
  run: (action: () => Promise<void>) => Promise<void>;
  /** From the reader's tap: on here first, if nothing receives. */
  save: (action: () => Promise<void>) => void;
}

export function useNoticeSave(push: PushView): NoticeSave {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const here = push.device?.status ?? null;
  const cannot =
    !push.receives && (here === "needs_install" || here === "denied" || here === "unsupported");
  const turnsOn = !push.receives && !cannot;

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setNote(null);
    try {
      await action();
    } catch (err) {
      setNote(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function save(action: () => Promise<void>) {
    if (!turnsOn) {
      void run(action);
      return;
    }
    setBusy(true);
    setNote(null);
    // the browser's question first, from this tap
    void push.enable().then((result) => {
      if (result.ok) return run(action);
      setBusy(false);
      setNote(
        result.reason === "denied"
          ? t("push.offer.denied")
          : result.reason === "dismissed"
            ? null
            : t("push.offer.failed"),
      );
      return undefined;
    });
  }

  return { busy, note, clear: () => setNote(null), here, cannot, turnsOn, run, save };
}
