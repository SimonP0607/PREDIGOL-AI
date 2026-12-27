/**
 * /keep-my-email (UX-544): «No fui yo», from the notice the address in use gets when the owner is asked to change it.
 * It annuls the change while nobody has confirmed it, with a button and once. When it is too late it says how to reach us.
 */
import { useEffect, useState } from "react";
import { Loader2, ShieldCheck } from "lucide-react";
import { forgetLinkFromAddress, readLinkToken } from "@/lib/auth/linkToken";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { t } from "@/lib/i18n";
import { LoginContact } from "@/product/support/LoginContact";
import { AccountShell, Notice, SideLink, accountButton } from "./AccountShell";
import { stepError } from "./stepError";

export function KeepEmailPage() {
  const [token] = useState(() => readLinkToken());
  useEffect(() => forgetLinkFromAddress(), []);
  const [state, setState] = useState<"idle" | "busy" | "done" | "invalid">(
    token ? "idle" : "invalid",
  );
  const [failure, setFailure] = useState<string | null>(null);

  async function keep() {
    if (!token) return;
    setState("busy");
    setFailure(null);
    try {
      await v1.keepEmail(token);
      setState("done");
    } catch (err) {
      if (err instanceof LiveApiError && (err.status === 410 || err.status === 404))
        setState("invalid");
      else {
        setFailure(stepError(err));
        setState("idle");
      }
    }
  }

  return (
    <AccountShell title={t("auth.account.keepEmailTitle")} testId="keep-email-page">
      {state === "done" ? (
        <>
          <Notice tone="ok" testId="keep-email-done">
            {t("auth.account.keepEmailDone")}
          </Notice>
          <p className="text-sm text-muted-foreground">{t("auth.account.keepEmailThen")}</p>
          <a href="/forgot-password" className={accountButton} data-testid="keep-email-password">
            {t("auth.account.resetTitle")}
          </a>
          <SideLink href="/login">{t("auth.account.toLogin")}</SideLink>
        </>
      ) : state === "invalid" ? (
        <>
          <Notice tone="warning" testId="link-invalid">
            {t("auth.account.keepEmailInvalid")}
          </Notice>
          <LoginContact />
          <SideLink href="/login">{t("auth.account.toLogin")}</SideLink>
        </>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">{t("auth.account.keepEmailBody")}</p>
          {failure ? <Notice tone="error">{failure}</Notice> : null}
          <button
            type="button"
            onClick={() => void keep()}
            disabled={state === "busy"}
            className={accountButton}
            data-testid="keep-email-submit"
          >
            {state === "busy" ? (
              <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
            ) : (
              <ShieldCheck aria-hidden className="h-4 w-4" />
            )}
            {t("auth.account.keepEmailSubmit")}
          </button>
        </>
      )}
    </AccountShell>
  );
}
