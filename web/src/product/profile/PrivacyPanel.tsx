/**
 * «Privacidad y datos» (UX-515; plan UX, A4; Ley 1581 de 2012): what they accepted and when - in one line, each text on request -,
 * the usage statistics, a copy of everything PrediGol keeps about them, and asking, correcting or deleting, each with its own
 * form and the legal deadline in sight. Always reachable, even when the consent gate stops the product. An optional purpose (the
 * weekly summary by e-mail, plan UX B8) shows once the reader decided on it; its switch is in «Avisos y correos».
 */
import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronDown, Download, Loader2 } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import type {
  ConsentPurpose,
  ConsentRecord,
  PrivacyRequest,
  PrivacyRequestKind,
} from "@/lib/api/v1/types_customer";
import { t, useI18n } from "@/lib/i18n";
import { formatDateTime, formatDateYear } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ErrorState, errorMessage, SkeletonCards } from "@/product/shared/States";
import { LEGAL_DOCUMENTS, dayOf, legalPath, versionDay } from "@/product/legal/links";
import { AnalyticsSection } from "./AnalyticsSection";
import { FOCUS, Group } from "./Block";
import { latestOf, settledOn, shownPurposes } from "./consents";
import { fieldVariants } from "@/components/ui/field";

const INPUT = cn(fieldVariants(), "mt-1");
const KINDS: readonly PrivacyRequestKind[] = ["privacy_query", "privacy_claim", "privacy_deletion"];

export function ConsentRow({
  purpose,
  latest,
  onDecide,
  busy,
}: {
  purpose: ConsentPurpose;
  latest: ConsentRecord | undefined;
  onDecide: (granted: boolean) => Promise<void>;
  busy: boolean;
}) {
  const [confirming, setConfirming] = useState(false);
  const outdated = latest?.granted && latest.version !== purpose.version && purpose.changes;
  return (
    <li className="space-y-1 py-3" data-testid={`privacy-consent-${purpose.kind}`}>
      <p className="text-sm">{purpose.statement}</p>
      <p className="text-caption text-muted-foreground">
        {!latest
          ? t("legal.privacy.pending")
          : latest.granted
            ? t("legal.privacy.accepted", {
                date: formatDateYear(latest.at),
                version: versionDay(latest.version),
              })
            : t("legal.privacy.withdrawn", { date: formatDateYear(latest.at) })}
        {outdated ? <span className="block">{t("legal.privacy.outdated")}</span> : null}
      </p>
      {!purpose.required ? (
        <p className="text-caption text-muted-foreground" data-testid="privacy-optional">
          {t("legal.privacy.optional")}{" "}
          <a
            href="#notifications"
            className="font-medium text-primary underline-offset-2 hover:underline"
          >
            {t("legal.privacy.optionalLink")}
          </a>
        </p>
      ) : purpose.withdrawable && latest?.granted ? (
        confirming ? (
          <div className="space-y-2 rounded-md border border-negative/30 bg-negative-soft p-3">
            <p className="text-xs">{t("legal.privacy.withdrawConfirm")}</p>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                data-testid="privacy-withdraw-confirm"
                onClick={() => void onDecide(false).then(() => setConfirming(false))}
                className={buttonVariants({ variant: "danger", size: "sm" })}
              >
                {t("legal.privacy.withdrawYes")}
              </button>
              <button
                type="button"
                onClick={() => setConfirming(false)}
                className={buttonVariants({ variant: "secondary", size: "sm" })}
              >
                {t("legal.privacy.cancel")}
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            data-testid="privacy-withdraw"
            onClick={() => setConfirming(true)}
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            {t("legal.privacy.withdraw")}
          </button>
        )
      ) : null}
      {/* A reader who withdrew it can give it again here (with the gate on, the gate asks for it anyway). */}
      {purpose.required && purpose.withdrawable && latest && !latest.granted ? (
        <button
          type="button"
          disabled={busy}
          data-testid="privacy-regrant"
          onClick={() => void onDecide(true)}
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          {t("legal.privacy.regrant")}
        </button>
      ) : null}
    </li>
  );
}

function ConsentsSection() {
  const qc = useQueryClient();
  const { locale } = useI18n();
  const state = useQuery({
    queryKey: ["me", "consents", locale],
    queryFn: () => v1.myConsents(locale),
  });
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  async function decide(purpose: ConsentPurpose, granted: boolean) {
    setBusy(true);
    setFailure(null);
    try {
      await v1.decideConsents({
        decisions: [{ kind: purpose.kind, granted, version: purpose.version }],
        locale,
        source: "profile",
      });
      await qc.invalidateQueries({ queryKey: ["me", "consents"] });
      await qc.invalidateQueries({ queryKey: ["auth", "me"] });
    } catch (err) {
      setFailure(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (state.isPending) return <SkeletonCards count={2} />;
  if (state.isError) return <ErrorState error={state.error} onRetry={() => void state.refetch()} />;
  const { history } = state.data;
  const since = settledOn(state.data);
  // every text accepted: one line and the list on request; something to answer: the list, open
  const listed = open || since === null;
  return (
    <Group title={t("legal.privacy.consentsTitle")} testId="privacy-consents">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2.5">
        <p className="min-w-0 flex-1 basis-44 text-sm" data-testid="privacy-consents-line">
          {since === null
            ? t("legal.privacy.toAnswer")
            : t("legal.privacy.allAccepted", { date: formatDateYear(since) })}
        </p>
        {since === null ? null : (
          <button
            type="button"
            aria-expanded={listed}
            onClick={() => setOpen((v) => !v)}
            data-testid="privacy-consents-open"
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            {t(listed ? "legal.privacy.hideEach" : "legal.privacy.seeEach")}
          </button>
        )}
      </div>
      {listed ? (
        <>
          <ul className="divide-y divide-border border-t border-border">
            {shownPurposes(state.data).map((p) => (
              <ConsentRow
                key={p.kind}
                purpose={p}
                latest={latestOf(history, p.kind)}
                busy={busy}
                onDecide={(granted) => decide(p, granted)}
              />
            ))}
          </ul>
          {history.length ? (
            <details className="rounded-control border border-border">
              <summary className="flex min-h-11 cursor-pointer items-center px-3 text-xs font-medium">
                {t("legal.privacy.history")}
              </summary>
              <ul className="space-y-2 px-3 pb-3 text-xs" data-testid="privacy-history">
                {history.map((r, i) => (
                  <li key={`${r.kind}-${r.at}-${i}`}>
                    <span className="font-medium">
                      {r.granted
                        ? t("legal.privacy.historyGranted")
                        : t("legal.privacy.historyWithdrawn")}
                    </span>{" "}
                    · {r.statement}
                    <span className="block text-muted-foreground">
                      {t("legal.privacy.historyMeta", {
                        date: formatDateTime(r.at),
                        version: versionDay(r.version),
                        source: t(`legal.privacy.source.${r.source}`),
                      })}
                    </span>
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
        </>
      ) : null}
      {failure ? (
        <p role="alert" className="text-xs text-negative">
          {failure}
        </p>
      ) : null}
    </Group>
  );
}

function download(doc: unknown, locale: string) {
  const blob = new Blob([JSON.stringify(doc, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${locale === "en" ? "predigol-data" : "predigol-datos"}-${new Date().toISOString().slice(0, 10)}.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** The password again - and the code when the account has a second factor - before data leaves or is deleted. */
function Reauth({
  needsCode,
  password,
  code,
  setPassword,
  setCode,
}: {
  needsCode: boolean;
  password: string;
  code: string;
  setPassword: (v: string) => void;
  setCode: (v: string) => void;
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="block">
        <span className="text-xs text-muted-foreground">{t("legal.privacy.password")}</span>
        <input
          type="password"
          autoComplete="current-password"
          value={password}
          data-testid="privacy-password"
          onChange={(e) => setPassword(e.target.value)}
          className={INPUT}
        />
      </label>
      {needsCode ? (
        <label className="block">
          <span className="text-xs text-muted-foreground">{t("legal.privacy.code")}</span>
          <input
            inputMode="numeric"
            autoComplete="one-time-code"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\s/g, ""))}
            className={INPUT}
          />
        </label>
      ) : null}
    </div>
  );
}

function ExportSection() {
  const auth = useAuth();
  const { locale } = useI18n();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const needsCode = Boolean(auth.user?.mfa_enabled);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const doc = await v1.exportMyData({ password, code: needsCode ? code : null });
      download(doc, locale);
      setPassword("");
      setCode("");
      setOpen(false);
      setMessage({ ok: true, text: t("legal.privacy.exported") });
    } catch (err) {
      setMessage({ ok: false, text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Group title={t("legal.privacy.exportTitle")} testId="privacy-export">
      <p className="text-sm text-muted-foreground">{t("legal.privacy.exportHelp")}</p>
      {open ? (
        <form onSubmit={(e) => void submit(e)} className="space-y-3">
          <Reauth
            needsCode={needsCode}
            password={password}
            code={code}
            setPassword={setPassword}
            setCode={setCode}
          />
          <div className="flex flex-wrap gap-2">
            <button
              type="submit"
              disabled={busy || !password || (needsCode && code.length < 6)}
              data-testid="privacy-export-confirm"
              className={buttonVariants({ variant: "primary", size: "sm" })}
            >
              {busy ? (
                <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
              ) : (
                <Download aria-hidden className="h-4 w-4" />
              )}
              {t("legal.privacy.confirm")}
            </button>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className={buttonVariants({ variant: "secondary", size: "sm" })}
            >
              {t("legal.privacy.cancel")}
            </button>
          </div>
        </form>
      ) : (
        <button
          type="button"
          data-testid="privacy-export-start"
          onClick={() => {
            setOpen(true);
            setMessage(null);
          }}
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          <Download aria-hidden className="h-4 w-4" />
          {t("legal.privacy.exportButton")}
        </button>
      )}
      {message ? (
        <p
          role={message.ok ? "status" : "alert"}
          className={cn("text-xs", message.ok ? "text-positive" : "text-negative")}
        >
          {message.text}
        </p>
      ) : null}
    </Group>
  );
}

function RequestCard({ request }: { request: PrivacyRequest }) {
  return (
    <li
      className="space-y-2 py-3"
      data-testid="privacy-request"
      data-kind={request.kind}
      data-status={request.status}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-medium">{t(`legal.privacy.kind.${request.kind}`)}</span>
        <span className="rounded-full border border-border px-2 py-0.5 text-caption">
          {t(`legal.privacy.status.${request.status}`)}
        </span>
      </div>
      <p className="text-caption text-muted-foreground">
        {t("legal.privacy.opened", { date: formatDateTime(request.opened_at) })}
        {request.status !== "closed" && request.deadline ? (
          <span className="block font-medium text-foreground" data-testid="privacy-deadline">
            {request.extended_to
              ? t("legal.privacy.extended", { date: dayOf(request.extended_to) })
              : t("legal.privacy.deadline", { date: dayOf(request.deadline) })}
          </span>
        ) : null}
      </p>
      <ul className="space-y-1.5">
        {request.messages.map((m, i) => (
          <li key={`${m.at}-${i}`} className="text-xs">
            <span className="font-semibold">{t(`legal.privacy.author.${m.author}`)}</span>
            <span className="text-muted-foreground"> · {formatDateTime(m.at)}</span>
            <p className="whitespace-pre-line break-words">{m.body}</p>
          </li>
        ))}
      </ul>
    </li>
  );
}

function RequestsSection() {
  const auth = useAuth();
  const qc = useQueryClient();
  const requests = useQuery({
    queryKey: ["me", "privacy-requests"],
    queryFn: v1.myPrivacyRequests,
  });
  /** What the reader wants to do; null until they choose. */
  const [kind, setKind] = useState<PrivacyRequestKind | null>(null);
  const [message, setMessage] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);
  const deletion = kind === "privacy_deletion";
  const needsCode = deletion && Boolean(auth.user?.mfa_enabled);

  function choose(next: PrivacyRequestKind) {
    setKind((now) => (now === next ? null : next));
    setPassword("");
    setCode("");
    setResult(null);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!kind || busy) return;
    setBusy(true);
    setResult(null);
    try {
      const created = await v1.openPrivacyRequest({
        kind,
        message: message.trim(),
        ...(deletion ? { password, code: needsCode ? code : null } : {}),
      });
      setMessage("");
      setPassword("");
      setCode("");
      setKind(null);
      setResult({
        ok: true,
        text: t("legal.privacy.sent", { date: created.deadline ? dayOf(created.deadline) : "—" }),
      });
      await qc.invalidateQueries({ queryKey: ["me", "privacy-requests"] });
      void qc.invalidateQueries({ queryKey: ["me", "account"] });
    } catch (err) {
      setResult({ ok: false, text: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  const form = (
    <form onSubmit={(e) => void submit(e)} className="space-y-3 pb-4" data-testid="privacy-form">
      {deletion ? (
        <p className="rounded-control border border-negative/30 bg-negative-soft px-3 py-2.5 text-xs leading-relaxed">
          {t("legal.privacy.deletionWarning")}
        </p>
      ) : null}
      <label className="block">
        <span className="text-xs font-medium text-muted-foreground">
          {t("legal.privacy.message")}
        </span>
        <textarea
          value={message}
          maxLength={4000}
          rows={3}
          autoFocus
          data-testid="privacy-message"
          onChange={(e) => setMessage(e.target.value)}
          className={cn(fieldVariants({ size: "area" }), "mt-1")}
        />
      </label>
      {deletion ? (
        <Reauth
          needsCode={needsCode}
          password={password}
          code={code}
          setPassword={setPassword}
          setCode={setCode}
        />
      ) : null}
      <button
        type="submit"
        data-testid="privacy-send"
        disabled={busy || !message.trim() || (deletion && !password)}
        className={buttonVariants({ variant: deletion ? "danger" : "primary", size: "sm" })}
      >
        {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
        {t("legal.privacy.send")}
      </button>
    </form>
  );

  return (
    <Group
      title={t("legal.privacy.requestsTitle")}
      className="space-y-0 py-1"
      testId="privacy-requests"
    >
      {requests.isPending ? (
        <SkeletonCards count={1} />
      ) : requests.isError ? (
        <ErrorState error={requests.error} onRetry={() => void requests.refetch()} />
      ) : requests.data.length ? (
        <ul className="divide-y divide-border border-b border-border">
          {requests.data.map((r) => (
            <RequestCard key={r.id} request={r} />
          ))}
        </ul>
      ) : null}
      <ul className="divide-y divide-border">
        {KINDS.map((k) => {
          const on = kind === k;
          return (
            <li key={k}>
              <button
                type="button"
                aria-expanded={on}
                onClick={() => choose(k)}
                data-testid={`privacy-kind-${k}`}
                className={cn(
                  "flex min-h-14 w-full items-center justify-between gap-3 py-2.5 text-left",
                  FOCUS,
                )}
              >
                <span className="min-w-0">
                  <span
                    className={cn(
                      "block text-sm font-medium",
                      k === "privacy_deletion" && "text-negative",
                    )}
                  >
                    {t(`legal.privacy.ask.${k}`)}
                  </span>
                  <span className="block text-xs text-muted-foreground">
                    {t(`legal.privacy.within.${k}`)}
                  </span>
                </span>
                <ChevronDown
                  aria-hidden
                  className={cn(
                    "h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
                    on && "rotate-180",
                  )}
                />
              </button>
              {on ? form : null}
            </li>
          );
        })}
      </ul>
      {result ? (
        <p
          role={result.ok ? "status" : "alert"}
          data-testid="privacy-result"
          className={cn(
            "border-t border-border py-3 text-xs",
            result.ok ? "text-positive" : "text-negative",
          )}
        >
          {result.text}
        </p>
      ) : null}
    </Group>
  );
}

export function PrivacyPanel() {
  return (
    <div className="settles space-y-5" data-testid="privacy-panel">
      <ConsentsSection />
      <AnalyticsSection />
      <ExportSection />
      <RequestsSection />
      <nav aria-label={t("legal.links.label")}>
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          {LEGAL_DOCUMENTS.map((d) => (
            <li key={d}>
              <Link
                to="/legal/$doc"
                params={{ doc: legalPath(d).slice("/legal/".length) }}
                className="tap-y relative inline-flex min-h-9 items-center font-medium text-primary underline-offset-2 hover:underline"
              >
                {t(`legal.doc.${d}`)}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
