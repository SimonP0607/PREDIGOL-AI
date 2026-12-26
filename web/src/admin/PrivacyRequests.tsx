/**
 * What a reader's privacy request needs besides an answer (plan UX, A4), inside its row of «Soporte» (SupportPage.tsx, the one place they
 * are answered since UX-518): a new status, or the one extension the law allows (the answer says why and until when). Each answer is
 * audited (an admin write). A deletion request, once answered, offers the deletion itself: the account's anonymisation, with its address
 * typed again (A7).
 */
import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import { v1 } from "@/lib/api/v1/client";
import type { AdminPrivacyRequest, TicketStatus } from "@/lib/api/v1/types_customer";
import { t } from "@/lib/i18n";
import { errorMessage } from "@/product/shared/States";
import { AnonymiseAccount } from "./AnonymiseAccount";
import { anonymisedSummary } from "./anonymised";

/** The owner's answer to a privacy request: a new status or the one extension. */
export function PrivacyAnswer({
  id,
  canExtend,
  onDone,
}: {
  id: number;
  /** The law allows one extension: offered while it has not been used. */
  canExtend: boolean;
  onDone?: (() => void) | undefined;
}) {
  const qc = useQueryClient();
  const [body, setBody] = useState("");
  const [status, setStatus] = useState<TicketStatus>("answered");
  const [extend, setExtend] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setFailure(null);
    try {
      await v1.answerPrivacyRequest(id, { body: body.trim(), status, extend });
      setBody("");
      setExtend(false);
      await qc.invalidateQueries({ queryKey: ["admin", "privacy-requests"] });
      onDone?.();
    } catch (err) {
      setFailure(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="space-y-2">
      <textarea
        value={body}
        rows={3}
        maxLength={4000}
        placeholder={t("legal.admin.answerPlaceholder")}
        onChange={(e) => setBody(e.target.value)}
        className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus:border-primary focus:outline-none"
      />
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-xs">
          {t("legal.admin.status")}
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value as TicketStatus)}
            className="h-9 rounded-md border border-input bg-background px-2 text-sm pointer-coarse:h-11"
          >
            {(["open", "answered", "closed"] as const).map((s) => (
              <option key={s} value={s}>
                {t(`legal.privacy.status.${s}`)}
              </option>
            ))}
          </select>
        </label>
        {canExtend ? (
          <label className="flex min-h-11 items-center gap-2 text-xs">
            <input
              type="checkbox"
              checked={extend}
              onChange={(e) => setExtend(e.currentTarget.checked)}
              className="h-4 w-4 accent-primary"
            />
            {t("legal.admin.extend")}
          </label>
        ) : null}
        <button
          type="submit"
          disabled={busy || !body.trim()}
          className="tap-y relative inline-flex h-9 items-center gap-2 rounded-md bg-primary px-3 text-sm font-semibold text-primary-foreground disabled:opacity-50 pointer-coarse:h-11"
        >
          {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
          {t("legal.admin.send")}
        </button>
      </div>
      {failure ? (
        <p role="alert" className="text-xs text-negative">
          {failure}
        </p>
      ) : null}
    </form>
  );
}

/** The deletion itself, after the answer: until then the button waits (the answer is the reader's last e-mail). */
export function DeletionStep({
  request,
  onDone,
}: {
  request: Pick<AdminPrivacyRequest, "id" | "user_id" | "email" | "messages">;
  onDone: (notice: string) => void;
}) {
  const answered = request.messages.some((m) => m.author === "owner");
  return (
    <div
      className="flex flex-wrap items-center gap-2 rounded-md border border-negative/30 p-2"
      data-testid={`deletion-step-${request.id}`}
    >
      <p className="min-w-0 flex-1 text-xs text-muted-foreground">{t("admin.users.answerFirst")}</p>
      <AnonymiseAccount
        userId={request.user_id}
        email={request.email}
        disabled={!answered}
        onDone={(r) => onDone(anonymisedSummary(r))}
      />
    </div>
  );
}
