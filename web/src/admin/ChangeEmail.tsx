/**
 * Changing the address a reader signs in with, from their file (UX-544). Asking changes nothing: the new address gets a link
 * to confirm it and the one in use a notice to annul it, so the block says what is happening and how the last request ended.
 * Whoever holds the new mailbox will hold the account: the owner writes why and how he checked who it is - both stay in the
 * trail - and proves who he is, as when he hands over a copy of a reader's data.
 */
import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, MailWarning, Send } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { buttonVariants } from "@/components/ui/button";
import { fieldVariants } from "@/components/ui/field";
import { v1 } from "@/lib/api/v1/client";
import type { Customer, CustomerEmailChange } from "@/lib/api/v1/types_customers";
import { useAuth } from "@/lib/auth/AuthProvider";
import { formatDateTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { t as common } from "@/lib/i18n";
import { errorMessage } from "@/product/shared/States";
import { t } from "./userText";

export const REASON_MIN = 10;
const EMAIL = /^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$/;

/** What the block says of the last request, and whether it is something the owner should look at. */
export function changeSaid(
  change: CustomerEmailChange,
): { text: string; tone: "plain" | "warning" } | null {
  if (change.state === "pending") {
    const failed =
      change.delivery === "failed" ||
      change.delivery === "suppressed" ||
      change.delivery === "bounced" ||
      change.delivery === "complained";
    if (failed) return { text: t("userfile.email.delivery.failed"), tone: "warning" };
    return {
      text: change.expires_at
        ? t("userfile.email.delivery.sent", { when: formatDateTime(change.expires_at) })
        : t("userfile.email.delivery.queued"),
      tone: "plain",
    };
  }
  const when = change.ended_at ? formatDateTime(change.ended_at) : "";
  return {
    text: t(`userfile.email.ended.${change.state}`, { when }),
    tone: change.state === "kept" || change.state === "taken" ? "warning" : "plain",
  };
}

const label = "block text-xs font-medium text-muted-foreground";

function Area({
  name,
  hint,
  value,
  onChange,
  testId,
}: {
  name: string;
  hint: string;
  value: string;
  onChange: (next: string) => void;
  testId: string;
}) {
  return (
    <label className={label}>
      {name}
      <textarea
        value={value}
        rows={3}
        maxLength={500}
        placeholder={hint}
        onChange={(e) => onChange(e.target.value)}
        data-testid={testId}
        className={cn(fieldVariants(), "mt-1 h-auto min-h-16 py-2 text-foreground")}
      />
    </label>
  );
}

export function ChangeEmailForm({
  email,
  needsCode,
  busy,
  error,
  onSubmit,
  onCancel,
}: {
  email: string;
  needsCode: boolean;
  busy: boolean;
  error: string | null;
  onSubmit: (body: {
    email: string;
    reason: string;
    checked: string;
    password: string;
    code: string | null;
  }) => void;
  onCancel: () => void;
}) {
  const [next, setNext] = useState("");
  const [reason, setReason] = useState("");
  const [checked, setChecked] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const ready =
    EMAIL.test(next.trim()) &&
    next.trim().toLowerCase() !== email.toLowerCase() &&
    reason.trim().length >= REASON_MIN &&
    checked.trim().length >= REASON_MIN &&
    password.length > 0 &&
    (!needsCode || code.trim().length >= 6);

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!ready || busy) return;
    onSubmit({
      email: next.trim(),
      reason: reason.trim(),
      checked: checked.trim(),
      password,
      code: needsCode ? code.trim() : null,
    });
  }

  return (
    <form onSubmit={submit} className="space-y-3" noValidate data-testid="change-email-form">
      <label className={label}>
        {t("userfile.email.new")}
        <input
          type="email"
          inputMode="email"
          autoComplete="off"
          spellCheck={false}
          value={next}
          onChange={(e) => setNext(e.target.value)}
          data-testid="change-email-new"
          className={cn(fieldVariants(), "mt-1 text-foreground")}
        />
      </label>
      <Area
        name={t("userfile.email.reason")}
        hint={t("userfile.email.reasonHint")}
        value={reason}
        onChange={setReason}
        testId="change-email-reason"
      />
      <Area
        name={t("userfile.email.checked")}
        hint={t("userfile.email.checkedHint")}
        value={checked}
        onChange={setChecked}
        testId="change-email-checked"
      />
      <p className="text-caption text-muted-foreground">{t("userfile.email.recorded")}</p>
      <div className={cn("grid gap-3", needsCode && "sm:grid-cols-2")}>
        <label className={label}>
          {common("admin.customers.yourPassword")}
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            data-testid="change-email-password"
            className={cn(fieldVariants(), "mt-1 text-foreground")}
          />
        </label>
        {needsCode ? (
          <label className={label}>
            {common("admin.customers.yourCode")}
            <input
              inputMode="numeric"
              autoComplete="one-time-code"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              data-testid="change-email-code"
              className={cn(fieldVariants(), "mt-1 text-foreground")}
            />
          </label>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="text-xs text-negative">
          {error}
        </p>
      ) : null}
      <div className="flex flex-wrap justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          className={buttonVariants({ variant: "secondary" })}
        >
          {common("common.cancel")}
        </button>
        <button
          type="submit"
          disabled={!ready || busy}
          data-testid="change-email-send"
          className={buttonVariants({ variant: "primary" })}
        >
          {busy ? (
            <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
          ) : (
            <Send aria-hidden className="h-4 w-4" />
          )}
          {t("userfile.email.send")}
        </button>
      </div>
    </form>
  );
}

/** Under the reader's identity: the button, what is waiting to be confirmed and how the last request ended. */
export function ChangeEmail({
  card,
  onNotice,
}: {
  card: Customer;
  onNotice: (notice: string) => void;
}) {
  const auth = useAuth();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const who = card.identity;
  const change = card.email_change;
  const refresh = () => qc.invalidateQueries({ queryKey: ["v1", "admin", "customers"] });
  const ask = useMutation({
    mutationFn: (body: Parameters<typeof v1.askEmailChange>[1]) => v1.askEmailChange(who.id, body),
    onSuccess: (r) => {
      setOpen(false);
      onNotice(t("userfile.email.asked", { email: r.data.address ?? "" }));
      void refresh();
    },
  });
  const cancel = useMutation({
    mutationFn: () => v1.cancelEmailChange(who.id),
    onSettled: () => void refresh(),
  });
  if (who.status !== "active") return null;
  const said = change ? changeSaid(change) : null;
  const pending = change?.state === "pending";
  return (
    <div className="space-y-3 border-t border-border pt-3" data-testid="customer-email-change">
      {change && said ? (
        <div
          className={cn(
            "flex gap-2.5 rounded-control border px-3 py-2.5 text-sm",
            said.tone === "warning"
              ? "border-warning/40 bg-warning-soft"
              : "border-border bg-elevated",
          )}
          data-testid={`email-change-${change.state}`}
        >
          {said.tone === "warning" ? (
            <MailWarning aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
          ) : null}
          <div className="min-w-0 space-y-1">
            {pending ? (
              <p className="break-words font-medium">
                {t("userfile.email.pending", { email: change.address ?? "" })}
              </p>
            ) : null}
            <p className={cn(pending && "text-xs text-muted-foreground")}>{said.text}</p>
            {pending ? (
              <button
                type="button"
                onClick={() => cancel.mutate()}
                disabled={cancel.isPending}
                data-testid="email-change-cancel"
                className="tap-y relative text-xs font-medium text-primary hover:underline disabled:opacity-50"
              >
                {t("userfile.email.cancel")}
              </button>
            ) : null}
            {cancel.isError ? (
              <p role="alert" className="text-xs text-negative">
                {errorMessage(cancel.error)}
              </p>
            ) : null}
          </div>
        </div>
      ) : null}
      {/* one request at a time: while one waits, what can be done is to take it back */}
      {pending ? null : (
        <button
          type="button"
          onClick={() => {
            ask.reset();
            setOpen(true);
          }}
          data-testid="email-change-open"
          className={buttonVariants({ variant: "secondary", size: "xs" })}
        >
          {t("userfile.email.button")}
        </button>
      )}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent
          className="max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-lg overflow-y-auto rounded-xl border-border bg-card"
          data-testid="change-email-dialog"
        >
          <DialogHeader className="text-left">
            <DialogTitle className="break-words font-display">
              {t("userfile.email.title", { email: who.email })}
            </DialogTitle>
            <DialogDescription>{t("userfile.email.how")}</DialogDescription>
          </DialogHeader>
          <p className="flex gap-2 rounded-control border border-warning/40 bg-warning-soft px-3 py-2.5 text-sm">
            <MailWarning aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
            {t("userfile.email.warning")}
          </p>
          <ChangeEmailForm
            email={who.email}
            needsCode={Boolean(auth.user?.mfa_enabled)}
            busy={ask.isPending}
            error={ask.isError ? errorMessage(ask.error) : null}
            onSubmit={(body) => ask.mutate(body)}
            onCancel={() => setOpen(false)}
          />
        </DialogContent>
      </Dialog>
    </div>
  );
}
