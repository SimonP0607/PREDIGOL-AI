/** My account's security: the second factor, open sessions and recent sign-in activity. */
import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, LogOut, RefreshCw, ShieldCheck, ShieldOff } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import type { Me } from "@/lib/api/v1/types_auth";
import { t, translateOr } from "@/lib/i18n";
import { formatDateTime, formatRelative } from "@/lib/time";
import { EnrollmentPanel, RecoveryCodes } from "@/product/auth/SecurityStep";
import { stepError } from "@/product/auth/stepError";
import { ErrorState } from "@/product/shared/States";
import { deviceLabel } from "./device";
import { IdentityDialog } from "./IdentityDialog";
import { cn } from "@/lib/utils";
import { fieldVariants } from "@/components/ui/field";

const field = cn(fieldVariants({ size: "sm" }), "mt-1");

function GuardedForm({
  label,
  danger,
  onSubmit,
  testId,
}: {
  label: string;
  danger?: boolean;
  onSubmit: (password: string, code: string) => Promise<void>;
  testId: string;
}) {
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await onSubmit(password, code);
      setPassword("");
      setCode("");
    } catch (err) {
      setError(stepError(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <form
      onSubmit={(e) => void submit(e)}
      className="grid gap-3 sm:grid-cols-2"
      data-testid={testId}
    >
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("profile.currentPassword")}</span>
        <input
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className={field}
        />
      </label>
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("auth.steps.code")}</span>
        <input
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={7}
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/[^0-9 ]/g, ""))}
          className={cn(field, "numeric tracking-widest")}
        />
      </label>
      {error ? (
        <p role="alert" className="text-xs text-negative sm:col-span-2">
          {error}
        </p>
      ) : null}
      <div className="sm:col-span-2">
        <button
          type="submit"
          disabled={busy || !password || code.replace(/\D/g, "").length !== 6}
          className={buttonVariants({
            variant: danger ? "danger" : "secondary",
            size: "sm",
            wrap: true,
          })}
        >
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          {label}
        </button>
      </div>
    </form>
  );
}

/** Whether the second step is on, beside the part's name. */
export function TwoFactorState({ user }: { user: Me }) {
  const on = user.mfa_enabled;
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-semibold",
        on
          ? "border-positive/40 bg-positive-soft text-positive"
          : "border-border-strong text-muted-foreground",
      )}
      data-testid="mfa-state"
    >
      {on ? (
        <ShieldCheck aria-hidden className="h-3.5 w-3.5" />
      ) : (
        <ShieldOff aria-hidden className="h-3.5 w-3.5" />
      )}
      {on
        ? t(user.mfa_required ? "profile.securityPanel.mfaRequired" : "profile.securityPanel.mfaOn")
        : t("profile.securityPanel.mfaOff")}
    </span>
  );
}

export function TwoFactorPanel({ user }: { user: Me }) {
  const auth = useAuth();
  const [mode, setMode] = useState<"idle" | "enroll" | "codes" | "disable">("idle");
  const [password, setPassword] = useState("");
  const [passwordOk, setPasswordOk] = useState(false);
  const [codes, setCodes] = useState<{ codes: string[]; me: Me | null } | null>(null);

  if (codes) {
    return (
      <RecoveryCodes
        codes={codes.codes}
        onDone={() => {
          if (codes.me) auth.completeStep(codes.me);
          else auth.retry();
          setCodes(null);
          setMode("idle");
        }}
      />
    );
  }
  return (
    <div className="space-y-3" data-testid="two-factor-panel">
      <p className="text-sm text-muted-foreground">{t("profile.securityPanel.mfaHelp")}</p>
      {user.mfa_enabled ? (
        <p
          className={cn(
            "text-xs",
            user.recovery_codes_left <= 2 ? "text-warning" : "text-muted-foreground",
          )}
        >
          {t("profile.securityPanel.codesLeft", { count: user.recovery_codes_left })}
        </p>
      ) : null}

      {!user.mfa_enabled && mode === "idle" ? (
        <button
          type="button"
          onClick={() => setMode("enroll")}
          data-testid="mfa-enable"
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          <ShieldCheck aria-hidden className="h-4 w-4" />
          {t("profile.securityPanel.enable")}
        </button>
      ) : null}
      {mode === "enroll" && !passwordOk ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setPasswordOk(true);
          }}
          className="flex flex-wrap items-end gap-2"
        >
          <label className="block min-w-48 flex-1">
            <span className="text-xs text-muted-foreground">{t("profile.currentPassword")}</span>
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={field}
            />
          </label>
          <button
            type="submit"
            disabled={!password}
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            {t("auth.steps.continue")}
          </button>
        </form>
      ) : null}
      {mode === "enroll" && passwordOk ? (
        <EnrollmentPanel
          password={password}
          onEnrolled={(r) => {
            setPassword("");
            setPasswordOk(false);
            setCodes({ codes: r.recovery_codes, me: r.me });
          }}
        />
      ) : null}

      {user.mfa_enabled && mode === "idle" ? (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setMode("codes")}
            className={buttonVariants({ variant: "secondary", size: "sm", wrap: true })}
          >
            <RefreshCw aria-hidden className="h-4 w-4" />
            {t("profile.securityPanel.newCodes")}
          </button>
          {!user.mfa_required ? (
            <button
              type="button"
              onClick={() => setMode("disable")}
              className={buttonVariants({ variant: "danger", size: "sm" })}
            >
              <ShieldOff aria-hidden className="h-4 w-4" />
              {t("profile.securityPanel.disable")}
            </button>
          ) : null}
        </div>
      ) : null}
      {mode === "codes" ? (
        <GuardedForm
          testId="mfa-new-codes"
          label={t("profile.securityPanel.newCodes")}
          onSubmit={async (pw, code) => {
            const r = await v1.renewRecoveryCodes(pw, code);
            setCodes({ codes: r.recovery_codes, me: null });
          }}
        />
      ) : null}
      {mode === "disable" ? (
        <GuardedForm
          testId="mfa-disable"
          danger
          label={t("profile.securityPanel.disable")}
          onSubmit={async (pw, code) => {
            await v1.disableMfa(pw, code);
            setMode("idle");
            auth.retry();
          }}
        />
      ) : null}
      {mode !== "idle" ? (
        <button
          type="button"
          onClick={() => {
            setMode("idle");
            setPassword("");
            setPasswordOk(false);
          }}
          className={buttonVariants({ variant: "text", size: "sm" })}
        >
          {t("common.cancel")}
        </button>
      ) : null}
    </div>
  );
}

/**
 * The account's open sessions. A failure to read them says so, with a retry and the reference of the request (plan
 * UX, A1, defect F05: it showed as an empty list - "no sessions" - which is not true). Ending another session - one or
 * all the others - asks who is asking first: the password or a code of the second factor (plan UX, A7; ASVS 7.5.2),
 * in a dialog that also says what went wrong.
 */
export function SessionsPanel({ idle }: { idle?: string | undefined }) {
  const auth = useAuth();
  const qc = useQueryClient();
  const sessions = useQuery({ queryKey: ["auth", "sessions"], queryFn: v1.mySessions });
  const refresh = () => qc.invalidateQueries({ queryKey: ["auth", "sessions"] });
  /** The session about to end, "others" for every other one, or null. */
  const [asking, setAsking] = useState<string | null>(null);
  const list = sessions.data ?? [];
  return (
    <div data-testid="sessions-panel">
      {sessions.isPending ? (
        <Loader2 className="my-3 h-4 w-4 animate-spin text-muted-foreground" />
      ) : sessions.isError ? (
        <div data-testid="sessions-error">
          <ErrorState error={sessions.error} onRetry={() => void sessions.refetch()} />
        </div>
      ) : (
        <ul className="divide-y divide-border">
          {list.map((s) => (
            <li key={s.id} className="flex min-h-14 items-center justify-between gap-3 py-2.5">
              <span className="min-w-0">
                <span className="block break-words text-sm font-medium">
                  {deviceLabel(s.user_agent)}
                </span>
                <span className="numeric block text-xs text-muted-foreground">
                  {s.current ? (
                    <span className="font-semibold text-primary">
                      {t("profile.securityPanel.thisDevice")}
                    </span>
                  ) : (
                    t("profile.securityPanel.lastSeen", { when: formatRelative(s.last_seen_at) })
                  )}
                  {s.ip ? ` · ${s.ip}` : ""}
                </span>
              </span>
              {!s.current ? (
                <button
                  type="button"
                  onClick={() => setAsking(s.id)}
                  data-testid={`session-end-${s.id}`}
                  aria-label={t("profile.securityPanel.endOne", {
                    device: deviceLabel(s.user_agent),
                  })}
                  className={buttonVariants({ variant: "secondary", size: "sm" })}
                >
                  {t("profile.securityPanel.end")}
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      <div className="space-y-3 border-t border-border py-3 empty:hidden">
        {idle ? (
          <p className="text-xs text-muted-foreground" data-testid="profile-session">
            {t("profile.sessionIdle", { idle })}
          </p>
        ) : null}
        {list.length > 1 ? (
          <button
            type="button"
            onClick={() => setAsking("others")}
            data-testid="sessions-end-others"
            className={buttonVariants({ variant: "danger", size: "sm", wrap: true })}
          >
            <LogOut aria-hidden className="h-4 w-4" />
            {t("profile.securityPanel.endOthers")}
          </button>
        ) : null}
      </div>
      <IdentityDialog
        open={asking !== null}
        onOpenChange={(open) => {
          if (!open) setAsking(null);
        }}
        hasMfa={auth.user?.mfa_enabled ?? false}
        onConfirm={async (identity) => {
          if (asking === "others") await v1.revokeMyOtherSessions(identity);
          else if (asking) await v1.revokeMySession(asking, identity);
          await refresh();
        }}
      />
    </div>
  );
}

/** What went wrong in it is said in red: a password that was not the one, an account that was locked. */
const bad = (action: string) =>
  action.endsWith("failed") || action.endsWith("locked") || action === "login.refused";

/** How many of the last entries are read at a glance; the rest, on request. */
const FEW = 5;

/** The account's recent sign-in activity; a failure to read it says so (it showed as "no activity"). */
export function AccessPanel() {
  const access = useQuery({ queryKey: ["auth", "access"], queryFn: () => v1.myAccess(20) });
  const [all, setAll] = useState(false);
  const rows = access.data ?? [];
  const shown = all ? rows : rows.slice(0, FEW);
  return (
    <div data-testid="access-panel">
      {access.isPending ? (
        <Loader2 className="my-3 h-4 w-4 animate-spin text-muted-foreground" />
      ) : access.isError ? (
        <div data-testid="access-error">
          <ErrorState error={access.error} onRetry={() => void access.refetch()} />
        </div>
      ) : rows.length === 0 ? (
        <p className="py-3 text-sm text-muted-foreground">
          {t("profile.securityPanel.noActivity")}
        </p>
      ) : (
        <>
          <ul className="divide-y divide-border">
            {shown.map((r, i) => (
              <li key={`${r.at}-${i}`} className="py-2.5">
                <span className={cn("block text-sm font-medium", bad(r.action) && "text-negative")}>
                  {translateOr(`profile.securityPanel.action.${r.action}`, r.action)}
                </span>
                <span className="numeric block text-xs text-muted-foreground">
                  {[formatDateTime(r.at), r.user_agent ? deviceLabel(r.user_agent) : null, r.ip]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-border py-3">
            <p className="min-w-0 flex-1 basis-52 text-xs text-muted-foreground">
              {t("profile.securityPanel.notYou")}
            </p>
            {rows.length > FEW ? (
              <button
                type="button"
                aria-expanded={all}
                onClick={() => setAll((v) => !v)}
                data-testid="access-more"
                className={buttonVariants({ variant: "secondary", size: "sm" })}
              >
                {all
                  ? t("profile.securityPanel.fewer")
                  : t("profile.securityPanel.more", { count: rows.length })}
              </button>
            ) : null}
          </div>
        </>
      )}
    </div>
  );
}
