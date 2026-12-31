/**
 * «Este dispositivo no recibe avisos», at the top of «Avisos» (UX-517): the page of what PrediGol told the reader is where they find out
 * that nothing rings on this phone. One tap turns them on; on an iPhone in Safari, how to install PrediGol first, folded. A browser that
 * receives them, cannot, or where the reader blocked them says nothing here: their profile has the rest.
 */
import { useState } from "react";
import { BellOff, ChevronDown, Loader2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { buttonVariants } from "@/components/ui/button";
import { t } from "@/lib/i18n";
import { Card, errorMessage } from "@/product/shared/States";
import { InstallGuide } from "./InstallGuide";
import { usePush } from "./usePush";
import { placeOf, placeText, thisSystem } from "./words";

export function InboxDevice() {
  const push = usePush();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const here = push.device?.status;
  if (!push.available) return null;
  if (here !== "off" && here !== "needs_install" && !failure) return null;

  function enable() {
    setBusy(true);
    setFailure(null);
    // the browser's question first, from this tap
    void push.enable().then((result) => {
      setBusy(false);
      if (result.ok) toast(t("push.offer.done"));
      else if (result.reason === "denied") setFailure(t("push.offer.denied"));
      else if (result.reason === "failed")
        setFailure(result.error ? errorMessage(result.error) : t("push.offer.failed"));
    });
  }

  const said = (
    <span className="flex min-w-0 flex-1 basis-40 items-start gap-2.5 text-sm">
      <BellOff
        aria-hidden
        className="mt-0.5 h-[1.125rem] w-[1.125rem] shrink-0 text-muted-foreground"
      />
      <span>
        {t(`push.profile.status.${here === "needs_install" ? here : "off"}`, {
          place: placeText(placeOf(thisSystem())),
        })}
      </span>
    </span>
  );
  return (
    <Card as="div" className="p-4" data-testid="inbox-device" data-status={here}>
      {here === "needs_install" ? (
        <details className="group/i">
          <summary className="flex cursor-pointer list-none items-start gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            {said}
            <ChevronDown
              aria-hidden
              className="mt-0.5 h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/i:rotate-180"
            />
          </summary>
          <div className="mt-3">
            <InstallGuide platform="ios" />
          </div>
        </details>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
          {said}
          <button
            type="button"
            onClick={enable}
            disabled={busy}
            data-testid="inbox-enable"
            className={buttonVariants({ variant: "primary", size: "sm" })}
          >
            {busy ? <Loader2 aria-hidden className="animate-spin" /> : null}
            {t("push.profile.enable")}
          </button>
        </div>
      )}
      {failure ? (
        <p role="alert" className="mt-3 text-caption text-negative" data-testid="inbox-failure">
          {failure}
        </p>
      ) : null}
    </Card>
  );
}
