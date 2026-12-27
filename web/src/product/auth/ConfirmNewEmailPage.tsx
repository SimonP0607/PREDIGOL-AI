/**
 * /confirm-new-email (UX-544): the link that reaches the new address when the owner changes the one an account signs in
 * with, valid 24 hours and once. It says which address and what will happen, and nothing changes until the button is
 * pressed - mail scanners open links. It names nobody: a mistyped address reaches a stranger.
 */
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Loader2, MailCheck } from "lucide-react";
import { forgetLinkFromAddress, readLinkToken } from "@/lib/auth/linkToken";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import type { NewEmailDone } from "@/lib/api/v1/types_auth";
import { t } from "@/lib/i18n";
import { formatDateTime } from "@/lib/time";
import { LoginContact } from "@/product/support/LoginContact";
import { AccountShell, Notice, SideLink, accountButton } from "./AccountShell";
import { stepError } from "./stepError";

export function ConfirmNewEmailPage() {
  const [token] = useState(() => readLinkToken());
  useEffect(() => forgetLinkFromAddress(), []);
  const [done, setDone] = useState<NewEmailDone | null>(null);
  const [gone, setGone] = useState(token === null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  // A used link must not be asked about again.
  const info = useQuery({
    queryKey: ["auth", "new-email", token],
    queryFn: () => v1.checkNewEmail(token ?? ""),
    enabled: token !== null && !done,
    retry: false,
    staleTime: Infinity,
  });
  const refused = info.error instanceof LiveApiError ? info.error.status : null;

  async function confirm() {
    if (!token || busy) return;
    setBusy(true);
    setFailure(null);
    try {
      setDone(await v1.confirmNewEmail(token));
    } catch (err) {
      if (err instanceof LiveApiError && (err.status === 410 || err.status === 404)) setGone(true);
      else setFailure(stepError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AccountShell title={t("auth.account.newEmailTitle")} testId="confirm-new-email-page">
      {done ? (
        <>
          <Notice tone="ok" testId="new-email-done">
            {t("auth.account.newEmailDone", { email: done.email })}
          </Notice>
          {done.reset_from ? (
            <p className="text-sm text-muted-foreground" data-testid="new-email-reset-from">
              {t("auth.account.newEmailReset", { when: formatDateTime(done.reset_from) })}
            </p>
          ) : null}
          <a href="/login" className={accountButton} data-testid="new-email-to-login">
            {t("auth.account.toLoginNow")}
          </a>
        </>
      ) : gone || refused === 410 || refused === 404 ? (
        <>
          <Notice tone="warning" testId="link-invalid">
            {t("auth.account.newEmailInvalid")}
          </Notice>
          <LoginContact />
          <SideLink href="/login">{t("auth.account.toLogin")}</SideLink>
        </>
      ) : info.isPending ? (
        <Loader2 aria-hidden className="mx-auto h-5 w-5 animate-spin text-muted-foreground" />
      ) : info.isError ? (
        <>
          <Notice tone="error">{stepError(info.error)}</Notice>
          <button
            type="button"
            onClick={() => void info.refetch()}
            className={accountButton}
            data-testid="new-email-retry"
          >
            {t("common.retry")}
          </button>
        </>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">{t("auth.account.newEmailBody")}</p>
          <p
            className="break-all text-center text-base font-semibold"
            data-testid="new-email-address"
          >
            {info.data.email}
          </p>
          <p className="text-sm text-muted-foreground">{t("auth.account.newEmailWhat")}</p>
          {failure ? <Notice tone="error">{failure}</Notice> : null}
          <button
            type="button"
            onClick={() => void confirm()}
            disabled={busy}
            className={accountButton}
            data-testid="new-email-submit"
          >
            {busy ? (
              <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
            ) : (
              <MailCheck aria-hidden className="h-4 w-4" />
            )}
            {t("auth.account.newEmailSubmit")}
          </button>
          <p className="text-center text-xs text-muted-foreground">
            {t("auth.account.newEmailNotMine")}
          </p>
        </>
      )}
    </AccountShell>
  );
}
