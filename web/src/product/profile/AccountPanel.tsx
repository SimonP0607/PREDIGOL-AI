/**
 * «Cuenta y seguridad» (UX-515; plan UX, B1 and A7): the nickname the reader chooses (PATCH /auth/me/preferences, 1 to 80
 * characters), the address and since when the account exists; then its password, the second step, where it is open and who came
 * in. They were two screens, and the account's had only a name to change. The address cannot be changed here (there is no such
 * flow); the owner's account says «Administrador», a reader's never a role.
 */
import { useState, type FormEvent } from "react";
import { Link } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { KeyRound, Loader2 } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { fieldVariants } from "@/components/ui/field";
import { useAuth } from "@/lib/auth/AuthProvider";
import { passwordReady } from "@/lib/auth/passwordRule";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import type { Me } from "@/lib/api/v1/types_auth";
import type { AccountSummary } from "@/lib/api/v1/types_account";
import { t } from "@/lib/i18n";
import { fmtInt } from "@/lib/i18n/format";
import { formatDateYear } from "@/lib/time";
import { cn } from "@/lib/utils";
import { NewPassword } from "@/product/auth/NewPassword";
import { errorMessage } from "@/product/shared/States";
import { Group } from "./Block";
import { ALIAS_MAX, aliasProblem } from "./centre";
import { AccessPanel, SessionsPanel, TwoFactorPanel, TwoFactorState } from "./SecurityPanels";

/** "14 días", "8 horas": how long a session may go unused. */
function idleText(hours: number): string {
  return hours % 24 === 0
    ? t("profile.idleDays", { count: hours / 24, n: fmtInt(hours / 24) })
    : t("profile.idleHours", { count: hours, n: fmtInt(hours) });
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 py-2.5 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-words">{children}</dd>
    </div>
  );
}

function AliasForm({ user }: { user: Me }) {
  const auth = useAuth();
  const qc = useQueryClient();
  const [value, setValue] = useState(user.display_name);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const changed = value.trim() !== user.display_name;
  // one kept from before the rule may be longer: it is not told off until it is changed
  const problem = changed ? aliasProblem(value) : null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (problem || !changed || busy) return;
    setBusy(true);
    setMessage(null);
    try {
      const who = await auth.updatePreferences({ display_name: value.trim() });
      setValue(who.display_name);
      setMessage({ ok: true, text: t("profile.centre.alias.saved") });
      void qc.invalidateQueries({ queryKey: ["me", "account"] });
    } catch (err) {
      setMessage({ ok: false, text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="space-y-1.5" data-testid="alias-form">
      <label className="block text-xs font-medium text-muted-foreground" htmlFor="alias">
        {t("profile.centre.alias.label")}
      </label>
      <div className="flex flex-wrap gap-2">
        <input
          id="alias"
          type="text"
          value={value}
          maxLength={ALIAS_MAX + 20}
          autoComplete="nickname"
          onChange={(e) => {
            setValue(e.target.value);
            setMessage(null);
          }}
          aria-describedby="alias-help"
          aria-invalid={problem ? true : undefined}
          data-testid="alias-input"
          className={cn(fieldVariants(), "min-w-40 flex-1")}
        />
        {/* the button comes with the change: until then there is nothing to save */}
        {changed || busy ? (
          <button
            type="submit"
            disabled={busy || Boolean(problem)}
            data-testid="alias-save"
            className={buttonVariants({ variant: "primary" })}
          >
            {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
            {t("profile.centre.alias.save")}
          </button>
        ) : null}
      </div>
      <p id="alias-help" className="text-xs text-muted-foreground">
        {problem === "long"
          ? t("profile.centre.alias.long", { max: ALIAS_MAX })
          : problem === "empty"
            ? t("profile.centre.alias.empty")
            : t("profile.centre.alias.help")}
      </p>
      {message ? (
        <p
          role={message.ok ? "status" : "alert"}
          className={message.ok ? "text-xs text-positive" : "text-xs text-negative"}
          data-testid="alias-message"
        >
          {message.text}
        </p>
      ) : null}
    </form>
  );
}

/**
 * The password, changed in its place: the one it has now and the new one twice, with the same meter as the pages an e-mail opens
 * (`NewPassword`) - this form asked for it once, and said the rules only when the server refused.
 */
function PasswordForm({ user, changedAt }: { user: Me; changedAt: string | null }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string; problems?: string[] } | null>(
    null,
  );
  const ready =
    current !== "" &&
    passwordReady(next, again, {
      email: user.email,
      name: user.display_name,
      hasMfa: user.mfa_enabled,
    });

  function close() {
    setOpen(false);
    setCurrent("");
    setNext("");
    setAgain("");
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!ready || busy) return;
    setBusy(true);
    setMessage(null);
    try {
      await v1.changePassword(current, next);
      close();
      setMessage({ ok: true, text: t("profile.passwordChanged") });
      void qc.invalidateQueries({ queryKey: ["me", "account"] });
      void qc.invalidateQueries({ queryKey: ["auth", "sessions"] });
    } catch (err) {
      const problems =
        err instanceof LiveApiError ? err.problems.map((p) => t(`errors.problem.${p}`)) : [];
      setMessage({ ok: false, text: errorMessage(err), problems });
    } finally {
      setBusy(false);
    }
  }

  const said = message ? (
    <div
      role={message.ok ? "status" : "alert"}
      className={cn("text-xs", message.ok ? "text-positive" : "text-negative")}
      data-testid="password-message"
    >
      {message.text}
      {message.problems?.length ? (
        <ul className="mt-1 list-disc pl-4">
          {message.problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      ) : null}
    </div>
  ) : null;

  if (!open)
    return (
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2.5">
          <p className="min-w-0 flex-1 basis-44 text-sm text-muted-foreground">
            {changedAt
              ? t("profile.passwordSince", { date: formatDateYear(changedAt) })
              : t("profile.passwordHint")}
          </p>
          <button
            type="button"
            onClick={() => {
              setOpen(true);
              setMessage(null);
            }}
            data-testid="password-open"
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            <KeyRound aria-hidden className="h-4 w-4" />
            {t("profile.changePassword")}
          </button>
        </div>
        {said}
      </div>
    );
  return (
    <form
      onSubmit={(e) => void submit(e)}
      className="space-y-4"
      noValidate
      data-testid="password-form"
    >
      {/* the address, for the password manager: it saves the new one under the right account */}
      <input
        type="email"
        name="username"
        autoComplete="username"
        value={user.email}
        readOnly
        tabIndex={-1}
        aria-hidden
        className="sr-only"
      />
      <label className="block">
        <span className="text-xs font-medium text-muted-foreground">
          {t("profile.currentPassword")}
        </span>
        <input
          type="password"
          autoComplete="current-password"
          autoFocus
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
          data-testid="password-current"
          className={cn(fieldVariants(), "mt-1")}
        />
      </label>
      <NewPassword
        hideEmail
        email={user.email}
        name={user.display_name}
        hasMfa={user.mfa_enabled}
        value={next}
        onChange={setNext}
        repeat={again}
        onRepeat={setAgain}
      />
      {said}
      <div className="flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={busy || !ready}
          data-testid="password-save"
          className={buttonVariants({ variant: "primary" })}
        >
          {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
          {t("profile.savePassword")}
        </button>
        <button type="button" onClick={close} className={buttonVariants({ variant: "secondary" })}>
          {t("common.cancel")}
        </button>
      </div>
    </form>
  );
}

export function AccountPanel({ user, summary }: { user: Me; summary: AccountSummary | undefined }) {
  const admin = user.role === "SUPER_ADMIN";
  return (
    <div className="space-y-5" data-testid="account-panel">
      <Group title={t("profile.centre.alias.title")}>
        <AliasForm user={user} />
        <dl className="divide-y divide-border border-t border-border">
          <Row label={t("profile.email")}>
            <span data-testid="account-email-shown">{user.email}</span>
            {admin ? null : (
              // only the owner changes a reader's address (UX-544): the help says how to ask for it
              <Link
                to="/help"
                hash="faq-change_email"
                className="tap-y relative block text-right text-xs text-primary underline-offset-2 hover:underline"
                data-testid="account-email-change"
              >
                {t("profile.emailChange")}
              </Link>
            )}
          </Row>
          {admin ? (
            // plan UX, A1 (F07): the owner's account says «Administrador»; a reader never sees a role
            <Row label={t("profile.role")}>
              <span data-testid="profile-role">{t("common.roleAdmin")}</span>
            </Row>
          ) : null}
          {summary?.account.created_at ? (
            <Row label={t("profile.centre.sinceLabel")}>
              <span data-testid="account-since">{formatDateYear(summary.account.created_at)}</span>
            </Row>
          ) : null}
        </dl>
      </Group>
      {/* the old address of «Seguridad» opens here (centre.ts, PLACES) */}
      <div id="security" className="scroll-mt-20 space-y-5" data-guide="profile-security">
        <Group id="password" title={t("profile.centre.password")}>
          <PasswordForm user={user} changedAt={summary?.security.password_changed_at ?? null} />
        </Group>
        <Group
          id="mfa"
          title={t("profile.securityPanel.mfaTitle")}
          aside={<TwoFactorState user={user} />}
        >
          <TwoFactorPanel user={user} />
        </Group>
        <Group
          id="sessions"
          title={t("profile.securityPanel.sessionsTitle")}
          className="space-y-0 py-1"
        >
          <SessionsPanel
            idle={user.session_idle_hours ? idleText(user.session_idle_hours) : undefined}
          />
        </Group>
        <Group title={t("profile.securityPanel.accessTitle")} className="space-y-0 py-1">
          <AccessPanel />
        </Group>
      </div>
    </div>
  );
}
