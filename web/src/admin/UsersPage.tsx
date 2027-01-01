/**
 * Accounts: who can sign in, with which role. SUPER_ADMIN only (enforced by the API). From A7 (plan UX), an account is
 * opened by an invitation - an e-mail with a one-use link - while self-service is on; the temporary password stays as
 * the backup. An account is deleted only as anonymisation, its address typed again. The disabled and the deleted wait
 * behind one button (UX-518): the list opens on who can sign in. The coupons are in «Pagos», and a reader's privacy
 * request is answered in «Soporte», with the other messages.
 */
import { Fragment, useDeferredValue, useState, type FormEvent } from "react";
import { Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ChevronUp,
  Copy,
  Ellipsis,
  KeyRound,
  Loader2,
  Lock,
  LogOut,
  Mail,
  Plus,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  ShieldOff,
  Unlock,
  Wand2,
} from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/lib/auth/AuthProvider";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type {
  AdminInviteIn,
  AdminUser,
  AdminUserCreate,
  Language,
  RoleKey,
} from "@/lib/api/v1/types_auth";
import { t, translateOr } from "@/lib/i18n";
import { fmtInt } from "@/lib/i18n/format";
import { t as tu } from "./userText";
import { detectTimeZone, formatDateTime, formatRelative, listTimeZones } from "@/lib/time";
import { cityOf } from "@/lib/timeZones";
import { deviceLabel } from "@/product/profile/device";
import { Card, EmptyState, ErrorState, SkeletonCards, errorMessage } from "@/product/shared/States";
import { cn } from "@/lib/utils";
import { AnonymiseAccount } from "./AnonymiseAccount";
import { MembershipCell } from "./MembershipCell";
import { anonymisedSummary } from "./anonymised";
import { CustomersList } from "./CustomersList";
import { CUSTOMER_VIEWS, type CustomerView } from "@/lib/api/v1/types_customers";

const ROLES: RoleKey[] = ["USER", "SUPER_ADMIN"];
const DUE_STATES: readonly string[] = ["expiring", "grace", "expired"];
export const LANGUAGES: Readonly<Record<string, string>> = { es: "Español", en: "English" };

/** «Lector» or «Administrador»: what an account may do, never the code its role is kept with. Only the second one is a badge. */
export function roleName(role: string): string {
  return translateOr(`admin.users.roles.${role}`, role);
}

export function RoleBadge({ role }: { role: string }) {
  if (role !== "SUPER_ADMIN")
    return (
      <span data-role={role} className="text-xs text-muted-foreground">
        {roleName(role)}
      </span>
    );
  return (
    <span
      data-role={role}
      className="inline-flex items-center gap-1 rounded-full border border-gold/45 bg-gold-soft px-2 py-0.5 text-caption font-semibold text-gold-strong"
    >
      <ShieldCheck aria-hidden className="h-3 w-3" />
      {roleName(role)}
    </span>
  );
}

export function StatusDot({ status }: { status: AdminUser["status"] }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <span
        aria-hidden
        className={cn(
          "h-2 w-2 rounded-full",
          status === "active"
            ? "bg-positive"
            : status === "invited" || status === "pending"
              ? "bg-warning"
              : status === "deleted"
                ? "bg-subtle-foreground"
                : "bg-negative",
        )}
      />
      {t(`admin.users.${status}`)}
    </span>
  );
}

function generated(): string {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789-_.!@#%+=";
  const bytes = new Uint32Array(18);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => alphabet[b % alphabet.length]).join("");
}

const field =
  "mt-1 h-9 w-full rounded-md border border-input bg-background px-3 text-sm focus:border-primary focus:outline-none";

/** «Invitar» (plan UX, A7): address, alias, language and time zone; the e-mail carries the one-use link. */
function InviteForm({
  emailSending,
  onDone,
}: {
  emailSending: boolean;
  onDone: (notice: string) => void;
}) {
  const qc = useQueryClient();
  const [form, setForm] = useState<AdminInviteIn>({
    email: "",
    display_name: "",
    language: "es",
    timezone: "America/Bogota",
  });
  const [error, setError] = useState<string | null>(null);
  const invite = useMutation({
    mutationFn: (body: AdminInviteIn) => v1.inviteUser(body),
    onSuccess: (r) => {
      void qc.invalidateQueries({ queryKey: live.users.queryKey });
      const sent = t("admin.users.invitedOk", { email: r.data.email });
      onDone(emailSending ? sent : `${sent} ${t("admin.users.emailSendingOff")}`);
    },
    onError: (err) => setError(errorMessage(err)),
  });
  const zones = listTimeZones();
  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const body: AdminInviteIn = { ...form, email: form.email.trim() };
    if (!body.display_name?.trim()) delete body.display_name;
    invite.mutate(body);
  }
  return (
    <form onSubmit={submit} className="space-y-3 p-4" data-testid="invite-form">
      <div>
        <h2 className="font-display text-base font-semibold">{t("admin.users.inviteTitle")}</h2>
        <p className="mt-1 text-xs text-muted-foreground">{t("admin.users.inviteHelp")}</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <label className="block">
          <span className="text-xs text-muted-foreground">{t("admin.users.email")}</span>
          <input
            type="email"
            required
            autoComplete="off"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            className={field}
            data-testid="invite-email"
          />
        </label>
        <label className="block">
          <span className="text-xs text-muted-foreground">{t("admin.users.alias")}</span>
          <input
            value={form.display_name ?? ""}
            maxLength={80}
            onChange={(e) => setForm({ ...form, display_name: e.target.value })}
            className={field}
            data-testid="invite-alias"
          />
        </label>
        <label className="block">
          <span className="text-xs text-muted-foreground">{t("admin.users.language")}</span>
          <select
            value={form.language}
            onChange={(e) => setForm({ ...form, language: e.target.value as Language })}
            className={field}
            data-testid="invite-language"
          >
            <option value="es">Español</option>
            <option value="en">English</option>
          </select>
        </label>
        <label className="block">
          <span className="text-xs text-muted-foreground">{t("admin.users.timezone")}</span>
          <select
            value={form.timezone}
            onChange={(e) => setForm({ ...form, timezone: e.target.value })}
            className={field}
            data-testid="invite-timezone"
          >
            {zones.map((z) => (
              <option key={z} value={z}>
                {z}
              </option>
            ))}
          </select>
        </label>
        <label className="block">
          <span className="text-xs text-muted-foreground">{t("admin.membership.inviteTrial")}</span>
          <select
            value={form.trial_days ?? ""}
            onChange={(e) => {
              const days = e.target.value ? Number(e.target.value) : undefined;
              const next: AdminInviteIn = { ...form };
              if (days === undefined) delete next.trial_days;
              else next.trial_days = days;
              setForm(next);
            }}
            className={field}
            data-testid="invite-trial"
          >
            <option value="">{t("admin.membership.inviteTrialDefault")}</option>
            {Array.from({ length: 14 }, (_, i) => i + 7).map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error ? (
        <p role="alert" className="text-xs text-negative">
          {error}
        </p>
      ) : null}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={invite.isPending || !form.email.trim()}
          className="inline-flex h-9 items-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground disabled:opacity-50"
          data-testid="invite-submit"
        >
          {invite.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Send className="h-4 w-4" />
          )}
          {invite.isPending ? t("admin.users.sending") : t("admin.users.sendInvite")}
        </button>
      </div>
    </form>
  );
}

function CreateForm({ onDone, backup }: { onDone: () => void; backup: boolean }) {
  const qc = useQueryClient();
  const [form, setForm] = useState<AdminUserCreate>({
    email: "",
    display_name: "",
    role: "USER",
    password: generated(),
    language: "es",
    timezone: detectTimeZone(),
    must_change_password: true,
    mfa_required: false,
  });
  const [error, setError] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: (body: AdminUserCreate) => v1.createUser(body),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: live.users.queryKey });
      onDone();
    },
    onError: (err) => {
      const problems =
        err instanceof LiveApiError ? err.problems.map((p) => t(`errors.problem.${p}`)) : [];
      setError([errorMessage(err), ...problems].join(" "));
    },
  });
  const zones = listTimeZones();
  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const body: AdminUserCreate = { ...form };
    if (!body.display_name) delete body.display_name;
    create.mutate(body);
  }
  return (
    <form
      onSubmit={submit}
      className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-3"
      data-testid="create-user-form"
    >
      {backup ? (
        <p className="text-xs text-muted-foreground sm:col-span-2 lg:col-span-3">
          {t("admin.users.temporaryBackupHelp")}
        </p>
      ) : null}
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("admin.users.email")}</span>
        <input
          type="email"
          required
          value={form.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })}
          className={field}
        />
      </label>
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("admin.users.user")}</span>
        <input
          value={form.display_name ?? ""}
          onChange={(e) => setForm({ ...form, display_name: e.target.value })}
          className={field}
        />
      </label>
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("admin.users.role")}</span>
        <select
          value={form.role}
          onChange={(e) => setForm({ ...form, role: e.target.value as RoleKey })}
          className={field}
        >
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {roleName(r)}
            </option>
          ))}
        </select>
      </label>
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("admin.users.language")}</span>
        <select
          value={form.language}
          onChange={(e) => setForm({ ...form, language: e.target.value as Language })}
          className={field}
        >
          <option value="es">Español</option>
          <option value="en">English</option>
        </select>
      </label>
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("admin.users.timezone")}</span>
        <select
          value={form.timezone}
          onChange={(e) => setForm({ ...form, timezone: e.target.value })}
          className={field}
        >
          {zones.map((z) => (
            <option key={z} value={z}>
              {z}
            </option>
          ))}
        </select>
      </label>
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("admin.users.initialPassword")}</span>
        <span className="mt-1 flex gap-1.5">
          <input
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            className={cn(field, "mt-0 numeric")}
            autoComplete="off"
          />
          <button
            type="button"
            aria-label={t("admin.users.generate")}
            onClick={() => setForm({ ...form, password: generated() })}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md border border-border-strong hover:bg-elevated"
          >
            <Wand2 aria-hidden className="h-4 w-4" />
          </button>
        </span>
        <span className="mt-1 block text-caption text-subtle-foreground">
          {t("admin.users.passwordHint")}
        </span>
      </label>
      <div className="flex flex-wrap gap-x-6 gap-y-2 text-xs sm:col-span-2 lg:col-span-3">
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={form.must_change_password ?? true}
            onChange={(e) => setForm({ ...form, must_change_password: e.target.checked })}
            data-testid="create-must-change"
          />
          {t("admin.users.mustChangeOnCreate")}
        </label>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={form.role === "SUPER_ADMIN" || (form.mfa_required ?? false)}
            disabled={form.role === "SUPER_ADMIN"}
            onChange={(e) => setForm({ ...form, mfa_required: e.target.checked })}
            data-testid="create-mfa-required"
          />
          {t("admin.users.requireMfa")}
          {form.role === "SUPER_ADMIN" ? (
            <span className="text-subtle-foreground">({t("admin.users.mfaByRole")})</span>
          ) : null}
        </label>
      </div>
      {error ? (
        <p role="alert" className="text-xs text-negative sm:col-span-2 lg:col-span-3">
          {error}
        </p>
      ) : null}
      <div className="flex gap-2 sm:col-span-2 lg:col-span-3">
        <button
          type="submit"
          disabled={create.isPending || !form.email}
          className="inline-flex h-9 items-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground disabled:opacity-50"
        >
          {create.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Plus className="h-4 w-4" />
          )}
          {create.isPending ? t("admin.users.creating") : t("admin.users.create")}
        </button>
        <button
          type="button"
          onClick={onDone}
          className="h-9 rounded-md border border-border-strong px-3 text-sm hover:bg-elevated"
        >
          {t("common.cancel")}
        </button>
      </div>
    </form>
  );
}

export function RowActions({
  user,
  self,
  onNotice,
}: {
  user: AdminUser;
  self: boolean;
  onNotice: (notice: string) => void;
}) {
  const qc = useQueryClient();
  const [confirm, setConfirm] = useState<"status" | "role" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resent, setResent] = useState(false);
  const resend = useMutation({
    mutationFn: () => v1.resendInvitation(user.id),
    onSuccess: () => {
      setError(null);
      setResent(true);
      void qc.invalidateQueries({ queryKey: live.users.queryKey });
    },
    onError: (err) => setError(errorMessage(err)),
  });
  const update = useMutation({
    mutationFn: (body: { role?: string; status?: "active" | "disabled" }) =>
      v1.updateUser(user.id, body),
    onSuccess: () => {
      setConfirm(null);
      setError(null);
      void qc.invalidateQueries({ queryKey: live.users.queryKey });
    },
    onError: (err) => setError(errorMessage(err)),
  });
  const nextStatus = user.status === "active" ? "disabled" : "active";
  const nextRole = user.role === "SUPER_ADMIN" ? "USER" : "SUPER_ADMIN";
  // Touch: taller, with a 44 px reach (tap-y) and a 10 px gap between wrapped rows so reaches never overlap.
  const btn =
    "tap-y relative rounded-md border px-2 py-1 text-xs font-medium disabled:opacity-50 pointer-coarse:px-2.5 pointer-coarse:py-2";
  // Nothing about a deleted account changes any more.
  if (user.status === "deleted")
    return <span className="text-caption text-subtle-foreground">—</span>;
  const deletable = !self && user.role !== "SUPER_ADMIN";
  const remove = deletable ? (
    <AnonymiseAccount
      userId={user.id}
      email={user.email}
      invited={user.status === "invited"}
      onDone={(r) => onNotice(anonymisedSummary(r))}
    />
  ) : null;
  // An invitation nobody used yet: a new link (the previous one stops working), or withdrawing it.
  if (user.status === "invited") {
    return (
      <div className="flex flex-col items-start gap-1">
        <div className="flex flex-wrap gap-1.5 pointer-coarse:gap-2.5">
          <button
            type="button"
            data-testid={`resend-${user.id}`}
            disabled={resend.isPending}
            onClick={() => resend.mutate()}
            className={cn(
              btn,
              "inline-flex items-center gap-1 border-border-strong hover:bg-elevated",
            )}
          >
            <Mail aria-hidden className="h-3 w-3" />
            {t("admin.users.resendInvite")}
          </button>
          {remove}
        </div>
        {resent ? (
          <span className="text-caption text-positive" data-testid={`resent-${user.id}`}>
            {t("admin.users.inviteResent")}
          </span>
        ) : null}
        {error ? (
          <span role="alert" className="text-caption text-negative">
            {error}
          </span>
        ) : null}
      </div>
    );
  }
  return (
    <div className="flex flex-col items-start gap-1">
      <div className="flex flex-wrap gap-1.5 pointer-coarse:gap-2.5">
        {confirm === "status" ? (
          <button
            type="button"
            data-testid={`confirm-status-${user.id}`}
            disabled={update.isPending}
            onClick={() => update.mutate({ status: nextStatus })}
            className={cn(btn, "border-negative/50 bg-negative-soft text-negative")}
          >
            {t("common.confirm")} ·{" "}
            {nextStatus === "disabled" ? t("admin.users.deactivate") : t("admin.users.activate")}
          </button>
        ) : (
          <button
            type="button"
            data-testid={`status-${user.id}`}
            disabled={self || update.isPending}
            onClick={() => setConfirm("status")}
            className={cn(btn, "border-border-strong hover:bg-elevated")}
          >
            {nextStatus === "disabled" ? t("admin.users.deactivate") : t("admin.users.activate")}
          </button>
        )}
        {confirm === "role" ? (
          <button
            type="button"
            data-testid={`confirm-role-${user.id}`}
            disabled={update.isPending}
            onClick={() => update.mutate({ role: nextRole })}
            className={cn(btn, "border-gold/50 bg-gold-soft text-gold-strong")}
          >
            {t("common.confirm")} ·{" "}
            {nextRole === "SUPER_ADMIN" ? t("admin.users.makeAdmin") : t("admin.users.makeUser")}
          </button>
        ) : (
          <button
            type="button"
            data-testid={`role-${user.id}`}
            disabled={update.isPending}
            onClick={() => setConfirm("role")}
            className={cn(btn, "border-border-strong hover:bg-elevated")}
          >
            {nextRole === "SUPER_ADMIN" ? t("admin.users.makeAdmin") : t("admin.users.makeUser")}
          </button>
        )}
        {confirm ? (
          <button
            type="button"
            onClick={() => setConfirm(null)}
            className={cn(btn, "border-transparent text-muted-foreground")}
          >
            {t("common.cancel")}
          </button>
        ) : null}
        {confirm ? null : remove}
      </div>
      {error ? (
        <span role="alert" className="text-caption text-negative">
          {error}
        </span>
      ) : null}
    </div>
  );
}

/** An account's open sessions, as the owner reads them (plan UX, B10): from which device, when each was last used, began and
 * ends, and whether the sign-in was finished - no cookie, only what names them. */
export function SessionsList({ user }: { user: AdminUser }) {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ["v1", "admin", "user-sessions", user.id],
    queryFn: () => v1.userSessions(user.id),
    enabled: open,
  });
  if (user.status === "invited" || user.status === "deleted") return null;
  return (
    <div className="space-y-1">
      <button
        type="button"
        data-testid={`sessions-${user.id}`}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="tap-y relative text-caption font-medium text-primary"
      >
        {open ? t("admin.users.hideSessions") : t("admin.users.viewSessions")}
      </button>
      {open ? (
        q.isPending ? (
          <Loader2 aria-hidden className="h-3 w-3 animate-spin" />
        ) : q.isError ? (
          <p role="alert" className="text-caption text-negative">
            {errorMessage(q.error)}
          </p>
        ) : (q.data?.data ?? []).length === 0 ? (
          <p className="text-caption text-muted-foreground">{t("admin.users.noSessions")}</p>
        ) : (
          <ul
            className="space-y-1 text-caption text-muted-foreground"
            data-testid={`sessions-list-${user.id}`}
          >
            {q.data?.data.map((s) => (
              <li key={s.id} className="break-words">
                <span className="font-medium text-foreground">{deviceLabel(s.user_agent)}</span> ·{" "}
                {t("admin.users.sessionUsed", { when: formatRelative(s.last_seen_at) })} ·{" "}
                {t("admin.users.sessionOpened", { when: formatDateTime(s.created_at) })} ·{" "}
                {t("admin.users.sessionUntil", { when: formatDateTime(s.expires_at) })}
                {s.stage === "full" ? "" : ` · ${t("admin.users.sessionUnfinished")}`}
              </li>
            ))}
          </ul>
        )
      ) : null}
    </div>
  );
}

export function SecurityBadges({ user }: { user: AdminUser }) {
  const chip =
    "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-caption font-semibold";
  if (!user.mfa_enabled && !user.mfa_required && !user.locked_until && !user.must_change_password)
    return null;
  return (
    <div className="flex flex-wrap gap-1" data-testid={`security-${user.id}`}>
      {user.mfa_enabled ? (
        <span className={cn(chip, "border-positive/40 text-positive")}>
          <ShieldCheck aria-hidden className="h-3 w-3" />
          {t("admin.users.mfaOn")}
        </span>
      ) : user.mfa_required ? (
        <span className={cn(chip, "border-warning/50 text-warning")}>
          <ShieldOff aria-hidden className="h-3 w-3" />
          {t("admin.users.mfaPending")}
        </span>
      ) : null}
      {user.locked_until ? (
        <span className={cn(chip, "border-negative/50 text-negative")}>
          <Lock aria-hidden className="h-3 w-3" />
          {t("admin.users.locked")}
        </span>
      ) : null}
      {user.must_change_password ? (
        <span className={cn(chip, "border-gold/45 text-gold-strong")}>
          <KeyRound aria-hidden className="h-3 w-3" />
          {t("admin.users.mustChange")}
        </span>
      ) : null}
    </div>
  );
}

type SecurityAction = "password" | "mfa" | "sessions" | "unlock" | "requireMfa";

export function SecurityActions({ user, self }: { user: AdminUser; self: boolean }) {
  const qc = useQueryClient();
  const [confirm, setConfirm] = useState<SecurityAction | null>(null);
  const [temporary, setTemporary] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const act = useMutation({
    mutationFn: async (action: SecurityAction): Promise<string | null> => {
      switch (action) {
        case "password": {
          const r = await v1.resetUserPassword(user.id);
          setTemporary(r.data?.temporary_password ?? null);
          return null;
        }
        case "mfa":
          await v1.resetUserMfa(user.id);
          return t("admin.users.mfaResetDone");
        case "sessions": {
          const r = await v1.revokeUserSessions(user.id);
          return t("admin.users.sessionsEnded", { count: r.data?.revoked ?? 0 });
        }
        case "unlock":
          await v1.unlockUser(user.id);
          return t("admin.users.unlocked");
        case "requireMfa":
          await v1.updateUser(user.id, { mfa_required: !user.mfa_required });
          return null;
      }
    },
    onSuccess: (msg) => {
      setConfirm(null);
      setError(null);
      setNotice(msg);
      void qc.invalidateQueries({ queryKey: live.users.queryKey });
    },
    onError: (err) => setError(errorMessage(err)),
  });
  // Touch: taller, with a 44 px reach (tap-y) and a 10 px gap between wrapped rows so reaches never overlap.
  const btn =
    "tap-y relative rounded-md border px-2 py-1 text-xs font-medium disabled:opacity-50 pointer-coarse:px-2.5 pointer-coarse:py-2";
  const invited = user.status === "invited";
  const labels: Record<SecurityAction, string> = {
    password: invited ? t("admin.users.temporaryBackup") : t("admin.users.resetPassword"),
    mfa: t("admin.users.resetMfa"),
    sessions: t("admin.users.endSessions"),
    unlock: t("admin.users.unlock"),
    requireMfa: user.mfa_required
      ? t("admin.users.dropMfaRequirement")
      : t("admin.users.requireMfa"),
  };
  const available: SecurityAction[] =
    user.status === "deleted"
      ? []
      : invited
        ? ["password"]
        : [
            "password",
            ...(user.mfa_enabled ? (["mfa"] as const) : []),
            ...(user.active_sessions > 0 && !self ? (["sessions"] as const) : []),
            ...(user.locked_until ? (["unlock"] as const) : []),
            ...(user.role !== "SUPER_ADMIN" ? (["requireMfa"] as const) : []),
          ];
  if (available.length === 0) return null;
  return (
    <div className="flex flex-col items-start gap-1">
      <div className="flex flex-wrap gap-1.5 pointer-coarse:gap-2.5">
        {available.map((a) =>
          confirm === a ? (
            <button
              key={a}
              type="button"
              disabled={act.isPending}
              onClick={() => act.mutate(a)}
              data-testid={`confirm-${a}-${user.id}`}
              className={cn(btn, "border-negative/50 bg-negative-soft text-negative")}
            >
              {t("common.confirm")} · {labels[a]}
            </button>
          ) : (
            <button
              key={a}
              type="button"
              disabled={act.isPending || (self && a !== "requireMfa" && a !== "password")}
              onClick={() => {
                setNotice(null);
                setTemporary(null);
                setConfirm(a);
              }}
              data-testid={`${a}-${user.id}`}
              className={cn(btn, "border-border-strong hover:bg-elevated")}
            >
              {a === "unlock" ? <Unlock aria-hidden className="mr-1 inline h-3 w-3" /> : null}
              {a === "sessions" ? <LogOut aria-hidden className="mr-1 inline h-3 w-3" /> : null}
              {labels[a]}
            </button>
          ),
        )}
        {confirm ? (
          <button
            type="button"
            onClick={() => setConfirm(null)}
            className={cn(btn, "border-transparent text-muted-foreground")}
          >
            {t("common.cancel")}
          </button>
        ) : null}
      </div>
      {temporary ? (
        <div
          className="mt-1 rounded-md border border-gold/45 bg-gold-soft p-2 text-xs"
          data-testid={`temporary-password-${user.id}`}
        >
          <div className="text-gold-strong">{t("admin.users.temporaryPassword")}</div>
          <div className="mt-1 flex items-center gap-2">
            <code className="numeric font-mono text-sm tracking-wider">{temporary}</code>
            <button
              type="button"
              aria-label={t("auth.steps.copy")}
              onClick={() => void navigator.clipboard?.writeText(temporary)}
              className="rounded border border-border-strong p-1 hover:bg-elevated"
            >
              <Copy aria-hidden className="h-3 w-3" />
            </button>
          </div>
          <div className="mt-1 text-caption text-muted-foreground">
            {t("admin.users.temporaryHint")}
          </div>
        </div>
      ) : null}
      {notice ? <span className="text-caption text-positive">{notice}</span> : null}
      {error ? (
        <span role="alert" className="text-caption text-negative">
          {error}
        </span>
      ) : null}
    </div>
  );
}

/** What is read of an account once its actions are open: its language, its time and since when it is there. */
function AccountDetails({ user: u }: { user: AdminUser }) {
  return (
    <p className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      <span>
        {t("admin.users.language")}:{" "}
        <span className="text-foreground">{LANGUAGES[u.language] ?? u.language}</span>
      </span>
      <span>
        {t("admin.users.timezone")}: <span className="text-foreground">{cityOf(u.timezone)}</span>
      </span>
      <span data-testid={`user-created-${u.id}`}>
        {t("admin.users.createdOn")}:{" "}
        <span className="numeric text-foreground">{formatDateTime(u.created_at)}</span>
      </span>
    </p>
  );
}

/** Nobody signs in with it: disabled or deleted. */
function isOff(u: AdminUser): boolean {
  return u.status === "disabled" || u.status === "deleted";
}

/** The accounts drawn at once, and the ones from which there is something to look for. */
const PAGE = 50;
const SEARCH_FROM = 10;

/** Who runs PrediGol first and then the newest: once people open their own accounts, the one looked for just arrived (UX-633). */
export function inOrder(users: readonly AdminUser[]): AdminUser[] {
  const runs = (u: AdminUser) => (u.role === "SUPER_ADMIN" ? 1 : 0);
  return [...users].sort((a, b) => runs(b) - runs(a) || (runs(a) ? a.id - b.id : b.id - a.id));
}

/** The accounts whose address or alias holds what was typed, whatever its case and its accents. */
export function matching(users: readonly AdminUser[], typed: string): AdminUser[] {
  const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const needle = plain(typed.trim());
  return users.filter((u) => plain(`${u.email} ${u.display_name}`).includes(needle));
}

export function UsersPage() {
  const auth = useAuth();
  const q = useQuery({ ...live.users });
  const options = useQuery({
    queryKey: ["admin", "self-service"],
    queryFn: v1.selfServiceState,
    staleTime: 60_000,
  });
  const selfService = options.data?.self_service ?? false;
  const [creating, setCreating] = useState<"invite" | "password" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [showOff, setShowOff] = useState(false);
  // the accounts whose actions are open (sheet AD8: one button a row); several at once, each closes with its own button
  const [opened, setOpened] = useState<ReadonlySet<number>>(new Set());
  const toggleOpen = (id: number) =>
    setOpened((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  // The owner's morning notice links here with ?membership=due (plan UX, A8): the accounts ending, in grace or ended.
  const [dueOnly, setDueOnly] = useState(() => {
    try {
      return new URLSearchParams(window.location.search).get("membership") === "due";
    } catch {
      return false;
    }
  });
  // One list, several views (AP-A03): the accounts with their roles and controls, or one of the customers' views (who needs
  // attention); the notice of the morning and the summary's tiles open the view they name with ?view=.
  const [view, setView] = useState<"accounts" | CustomerView>(() => {
    try {
      const asked = new URLSearchParams(window.location.search).get("view");
      return CUSTOMER_VIEWS.find((v) => v === asked) ?? "accounts";
    } catch {
      return "accounts";
    }
  });
  const counts = useQuery({
    queryKey: ["v1", "admin", "customers", "summary"],
    queryFn: () => v1.customers({ limit: 1 }),
    staleTime: 60_000,
  });
  const viewCount = new Map(counts.data?.views.map((v) => [v.view, v.count]));
  const everyone = q.data?.data ?? [];
  // one that was just disabled, with its actions still open, does not vanish from under the finger; a deleted one has none
  const off = everyone.filter((u) => isOff(u) && !(u.status === "disabled" && opened.has(u.id)));
  const visible = showOff ? everyone : everyone.filter((u) => !off.includes(u));
  const [search, setSearch] = useState("");
  const [room, setRoom] = useState(PAGE);
  const asked = dueOnly
    ? visible.filter((u) => DUE_STATES.includes(u.membership?.state ?? "none"))
    : visible;
  const users = inOrder(matching(asked, useDeferredValue(search)));
  const drawn = users.slice(0, room);
  // the views with somebody in them, and the one that is open: a view of nobody is a button for nothing
  const views = CUSTOMER_VIEWS.filter(
    (v) => v === "all" || v === view || (viewCount.get(v) ?? 0) > 0,
  );
  const toggle = (form: "invite" | "password") => {
    setNotice(null);
    setCreating((v) => (v === form ? null : form));
  };
  return (
    <div className="space-y-5">
      <PageHeader
        title={t("admin.pages.users.title")}
        description={t("admin.pages.users.description")}
        actions={
          <>
            <button
              type="button"
              onClick={() => void q.refetch()}
              aria-label={t("common.retry")}
              className="tap relative rounded-md border border-border-strong p-2 hover:bg-elevated"
            >
              <RefreshCw aria-hidden className={cn("h-4 w-4", q.isFetching && "animate-spin")} />
            </button>
            {selfService ? (
              <button
                type="button"
                data-testid="invite-user"
                onClick={() => toggle("invite")}
                className="tap-y relative inline-flex h-9 items-center gap-2 rounded-md bg-primary px-3 text-sm font-semibold text-primary-foreground"
              >
                <Send aria-hidden className="h-4 w-4" />
                {t("admin.users.invite")}
              </button>
            ) : null}
            <button
              type="button"
              data-testid="new-user"
              onClick={() => toggle("password")}
              className={cn(
                "tap-y relative inline-flex h-9 items-center gap-2 rounded-md px-3 text-sm font-semibold",
                selfService
                  ? "border border-border-strong hover:bg-elevated"
                  : "bg-primary text-primary-foreground",
              )}
            >
              <Plus aria-hidden className="h-4 w-4" />
              {selfService ? t("admin.users.temporaryBackup") : t("admin.users.newUser")}
            </button>
          </>
        }
      />
      {options.data && !selfService ? (
        <p className="text-xs text-muted-foreground" data-testid="self-service-off">
          {t("admin.users.selfServiceOff")}
        </p>
      ) : null}
      {notice ? (
        <p
          role="status"
          className="rounded-md border border-positive/40 bg-positive/10 px-3 py-2 text-sm text-positive"
          data-testid="users-notice"
        >
          {notice}
        </p>
      ) : null}
      {creating === "invite" ? (
        <Card>
          <InviteForm
            emailSending={options.data?.email_sending ?? false}
            onDone={(msg) => {
              setCreating(null);
              setNotice(msg);
            }}
          />
        </Card>
      ) : creating === "password" ? (
        <Card>
          <CreateForm onDone={() => setCreating(null)} backup={selfService} />
        </Card>
      ) : null}
      <div
        className="flex flex-wrap items-center gap-2"
        role="tablist"
        aria-label={tu("userfile.viewsLabel")}
        data-testid="users-views"
      >
        {(["accounts", ...views] as const).map((v) => (
          <button
            key={v}
            type="button"
            role="tab"
            aria-selected={view === v}
            data-testid={v === "accounts" ? "users-view-accounts" : `customer-view-${v}`}
            onClick={() => setView(v)}
            className={cn(
              "tap-y relative inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium pointer-coarse:py-2.5",
              view === v
                ? "border-primary bg-primary/10 text-foreground"
                : "border-border-strong text-muted-foreground hover:bg-elevated",
            )}
          >
            {v === "accounts" ? tu("userfile.accounts") : t(`admin.customers.views.${v}`)}
            {v === "accounts" ? null : (
              <span className="numeric font-semibold" data-testid={`customer-count-${v}`}>
                {viewCount.get(v) ?? "·"}
              </span>
            )}
          </button>
        ))}
      </div>
      {view !== "accounts" ? <CustomersList key={view} view={view} /> : null}
      {view === "accounts" ? (
        <>
          {everyone.length > SEARCH_FROM ? (
            <label className="relative block max-w-md">
              <Search
                aria-hidden
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
              />
              <input
                type="search"
                value={search}
                data-testid="user-search"
                onChange={(e) => {
                  setSearch(e.target.value);
                  setRoom(PAGE);
                }}
                placeholder={t("admin.customers.search")}
                aria-label={t("admin.customers.search")}
                className="h-10 w-full rounded-md border border-input bg-background pl-9 pr-3 text-base focus:border-primary focus:outline-none sm:text-sm"
              />
            </label>
          ) : null}
          <Card className="overflow-hidden">
            {q.isPending ? (
              <SkeletonCards className="p-4" />
            ) : q.isError ? (
              <ErrorState error={q.error} onRetry={() => void q.refetch()} />
            ) : (
              <>
                <div className="flex min-h-12 flex-wrap items-center justify-between gap-x-4 border-b border-border px-4 py-1.5 text-caption text-muted-foreground">
                  <span>
                    {dueOnly ? `${t("admin.membership.dueFilterOn")} · ` : ""}
                    {t("admin.users.count", { count: users.length })}
                  </span>
                  {/* asked for by the owner's morning notice; from the page itself, the view of those that end is above */}
                  {dueOnly ? (
                    <button
                      type="button"
                      onClick={() => setDueOnly(false)}
                      className="tap-y relative text-caption font-medium text-primary"
                      data-testid="membership-due-filter"
                    >
                      {t("admin.membership.showAll")}
                    </button>
                  ) : null}
                  {off.length > 0 ? (
                    <button
                      type="button"
                      onClick={() => setShowOff((v) => !v)}
                      className="tap-y relative text-caption font-medium text-primary"
                      data-testid="show-off"
                    >
                      {showOff
                        ? t("admin.users.hideOff")
                        : t("admin.users.showOff", { count: off.length })}
                    </button>
                  ) : null}
                </div>
                {users.length === 0 ? <EmptyState title={t("admin.audit.empty")} /> : null}
                {/* The table from xl only: on a tablet (768-1279 px) its actions column sat off-screen and every row
                  was a tower of buttons; there each account is a card with its actions in reach. */}
                <div
                  className={cn("relative hidden overflow-x-auto", users.length > 0 && "xl:block")}
                >
                  <table className="w-full text-sm" data-testid="users-table">
                    <thead className="text-left text-caption uppercase tracking-wider text-subtle-foreground">
                      <tr className="border-b border-border">
                        <th className="px-4 py-2 font-medium">{t("admin.users.user")}</th>
                        <th className="px-3 py-2 font-medium">{t("admin.users.role")}</th>
                        <th className="px-3 py-2 font-medium">{t("admin.users.status")}</th>
                        <th className="px-3 py-2 font-medium">{t("admin.users.security")}</th>
                        <th className="px-3 py-2 font-medium">{t("admin.membership.column")}</th>
                        <th className="px-3 py-2 font-medium">{t("admin.users.lastLogin")}</th>
                        <th className="px-3 py-2 text-right font-medium">
                          {t("admin.users.sessions")}
                        </th>
                        <th className="px-3 py-2 text-right font-medium">
                          {t("admin.users.actions")}
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {drawn.map((u) => {
                        const isOpen = opened.has(u.id);
                        return (
                          <Fragment key={u.id}>
                            <tr
                              className={cn(
                                "align-middle",
                                isOpen ? "bg-elevated/40" : "border-b border-border/60",
                              )}
                              data-testid={`user-row-${u.id}`}
                            >
                              <td className="px-4 py-3">
                                <div className="font-medium">
                                  <Link
                                    to="/admin/users/$userId"
                                    params={{ userId: String(u.id) }}
                                    data-testid={`user-file-${u.id}`}
                                    className="tap-y relative text-primary hover:underline"
                                  >
                                    {u.display_name}
                                  </Link>
                                  {u.id === auth.user?.id ? (
                                    <span className="ml-1.5 text-caption text-gold">
                                      ({t("admin.users.you")})
                                    </span>
                                  ) : null}
                                </div>
                                <div className="text-caption text-muted-foreground">{u.email}</div>
                              </td>
                              <td className="px-3 py-3">
                                <RoleBadge role={u.role} />
                              </td>
                              <td className="px-3 py-3">
                                <StatusDot status={u.status} />
                              </td>
                              <td className="px-3 py-3">
                                <SecurityBadges user={u} />
                              </td>
                              <td className="px-3 py-3">
                                <MembershipCell user={u} />
                              </td>
                              <td className="numeric px-3 py-3 text-xs text-muted-foreground">
                                {u.last_login_at
                                  ? formatRelative(u.last_login_at)
                                  : t("admin.users.never")}
                              </td>
                              <td className="numeric px-3 py-3 text-right text-xs">
                                {u.active_sessions}
                              </td>
                              <td className="px-3 py-3 text-right">
                                {/* one button a row (sheet AD8): what can be done to the account opens under it */}
                                <button
                                  type="button"
                                  aria-expanded={isOpen}
                                  aria-controls={`user-panel-${u.id}`}
                                  aria-label={t("admin.users.actionsFor", { name: u.display_name })}
                                  onClick={() => toggleOpen(u.id)}
                                  data-testid={`user-actions-${u.id}`}
                                  className={buttonVariants({ variant: "secondary", size: "icon" })}
                                >
                                  {isOpen ? <ChevronUp aria-hidden /> : <Ellipsis aria-hidden />}
                                </button>
                              </td>
                            </tr>
                            {isOpen ? (
                              <tr
                                id={`user-panel-${u.id}`}
                                className="border-b border-border/60 bg-elevated/40"
                                data-testid={`user-panel-${u.id}`}
                              >
                                <td colSpan={8} className="space-y-3 px-4 pb-4 pt-1">
                                  <AccountDetails user={u} />
                                  <RowActions
                                    user={u}
                                    self={u.id === auth.user?.id}
                                    onNotice={setNotice}
                                  />
                                  <SecurityActions user={u} self={u.id === auth.user?.id} />
                                  <SessionsList user={u} />
                                </td>
                              </tr>
                            ) : null}
                          </Fragment>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <ul
                  className="divide-y divide-border md:grid md:grid-cols-2 md:gap-px md:divide-y-0 md:bg-border xl:hidden"
                  data-testid="users-cards"
                >
                  {drawn.map((u) => {
                    const isOpen = opened.has(u.id);
                    return (
                      <li
                        key={u.id}
                        className="space-y-2.5 bg-card p-4"
                        data-testid={`user-card-${u.id}`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="break-words font-medium">
                              <Link
                                to="/admin/users/$userId"
                                params={{ userId: String(u.id) }}
                                data-testid={`user-file-${u.id}`}
                                className="tap-y relative text-primary hover:underline"
                              >
                                {u.display_name}
                              </Link>
                              {u.id === auth.user?.id ? (
                                <span className="ml-1.5 text-caption text-gold">
                                  ({t("admin.users.you")})
                                </span>
                              ) : null}
                            </div>
                            <div className="break-all text-caption text-muted-foreground">
                              {u.email}
                            </div>
                          </div>
                          <button
                            type="button"
                            aria-expanded={isOpen}
                            aria-controls={`user-card-panel-${u.id}`}
                            aria-label={t("admin.users.actionsFor", { name: u.display_name })}
                            onClick={() => toggleOpen(u.id)}
                            data-testid={`user-actions-${u.id}`}
                            className={buttonVariants({ variant: "secondary", size: "icon" })}
                          >
                            {isOpen ? <ChevronUp aria-hidden /> : <Ellipsis aria-hidden />}
                          </button>
                        </div>
                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                          <StatusDot status={u.status} />
                          {u.role === "USER" ? null : <RoleBadge role={u.role} />}
                          <span>
                            {t("admin.users.lastLogin")}:{" "}
                            {u.last_login_at
                              ? formatRelative(u.last_login_at)
                              : t("admin.users.never")}
                          </span>
                        </div>
                        <SecurityBadges user={u} />
                        <MembershipCell user={u} inline />
                        {isOpen ? (
                          <div
                            id={`user-card-panel-${u.id}`}
                            className="space-y-3 border-t border-border/60 pt-3"
                          >
                            <AccountDetails user={u} />
                            <RowActions
                              user={u}
                              self={u.id === auth.user?.id}
                              onNotice={setNotice}
                            />
                            <SecurityActions user={u} self={u.id === auth.user?.id} />
                            <SessionsList user={u} />
                          </div>
                        ) : null}
                      </li>
                    );
                  })}
                </ul>
                {drawn.length < users.length ? (
                  <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-4 py-3">
                    <p className="text-caption text-muted-foreground">
                      {t("admin.audit.shown", {
                        shown: fmtInt(drawn.length),
                        total: fmtInt(users.length),
                      })}
                    </p>
                    <button
                      type="button"
                      data-testid="users-more"
                      onClick={() => setRoom((n) => n + PAGE)}
                      className={buttonVariants({ variant: "secondary", size: "sm" })}
                    >
                      {t("admin.audit.loadMore")}
                    </button>
                  </div>
                ) : null}
              </>
            )}
          </Card>
        </>
      ) : null}
    </div>
  );
}
