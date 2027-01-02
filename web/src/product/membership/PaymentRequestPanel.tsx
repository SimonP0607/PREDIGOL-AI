/**
 * «Activa tu acceso», «Activa tu membresía» after the free days, or «Renueva» (UX-091, UX-515, UX-631): how to pay (the owner's QR or key), the notice of a payment already made, and
 * the wait while the owner verifies it. There is no payment gateway: the reader pays outside PrediGol and tells us; only
 * the owner's approval opens the access. The owner's data are shown only while the server says the notices are open, and
 * nothing here invents a holder, a key or a price. «Pago en verificación» is the open notice, not a state of the membership.
 */
import { useState, type FormEvent } from "react";
import { Link } from "@tanstack/react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Clock, Copy, Download, Loader2, Receipt } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { v1 } from "@/lib/api/v1/client";
import type {
  MembershipState,
  MembershipSummary,
  RenewContact,
} from "@/lib/api/v1/types_membership";
import type { MyPaymentRequests, RequestMethod } from "@/lib/api/v1/types_payment_requests";
import { t } from "@/lib/i18n";
import { formatDateLong } from "@/lib/time";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { Card, errorMessage } from "@/product/shared/States";
import { WhatsappLink } from "@/product/support/WhatsappLink";
import { onTrial } from "./membership";
import {
  bogotaDay,
  dayText,
  dueText,
  emptyForm,
  lastOutcome,
  mayPay,
  methodsOf,
  moneyText,
  PAID_ON_WINDOW_DAYS,
  problems,
  reasonText,
  toBody,
  type FormProblem,
  type PayForm,
} from "./paymentRequest";
import { Part, Row, Step } from "./pieces";
import { RenewOptions } from "./RenewOptions";
import { fieldVariants } from "@/components/ui/field";

const field = fieldVariants();
const secondary = buttonVariants({ variant: "secondary", size: "sm" });
const QR_URL = "/api/v1/me/payment-request/qr";

/** To whoever waits for a payment to be checked: the chat, with the question already begun. */
function Contact({ whatsapp }: { whatsapp: string | null }) {
  if (!whatsapp) return null;
  return (
    <WhatsappLink
      digits={whatsapp}
      text={t("profile.membership.pay.whatsappText")}
      className={secondary}
      testId="pay-whatsapp"
    >
      {t("profile.membership.pay.whatsapp")}
    </WhatsappLink>
  );
}

type Way = "qr" | "key";

/**
 * Step 1: the owner's QR or key, whose they are and how much. Nobody scans the screen of the phone in their hand: with a finger the
 * key comes first, to copy; the QR is one tap away, to save.
 */
function HowToPay({ data }: { data: MyPaymentRequests }) {
  const finger = useMediaQuery("(pointer: coarse)");
  const [chosen, setChosen] = useState<Way | null>(null);
  const [copied, setCopied] = useState(false);
  // a QR that does not arrive was an empty white square: with a key to pay with, the step goes on as if there were none (UX-492)
  const [noQr, setNoQr] = useState(false);
  const { pay, price } = data;
  if (!pay) return null;
  const qr = pay.has_qr && !(noQr && pay.breb_key);
  const both = qr && Boolean(pay.breb_key);
  const way: Way = both ? (chosen ?? (finger ? "key" : "qr")) : qr ? "qr" : "key";
  return (
    <Step
      n={1}
      title={t(`profile.membership.pay.${both ? "step1Both" : qr ? "step1Qr" : "step1Key"}`)}
      testId="pay-how"
    >
      {both ? (
        <Segmented<Way>
          value={way}
          onChange={setChosen}
          options={[
            { value: "qr", label: t("profile.membership.pay.tabQr") },
            { value: "key", label: t("profile.membership.pay.tabKey") },
          ]}
          label={t("profile.membership.pay.means")}
          size="lg"
          full
          testId="pay-way"
        />
      ) : null}
      {way === "qr" ? (
        <div className="flex flex-col items-center gap-2.5">
          <img
            src={QR_URL}
            alt={t("profile.membership.pay.qrAlt")}
            onError={() => setNoQr(true)}
            width={240}
            height={240}
            // what it is, readable on its white square, for whoever pays only with the QR and does not get it
            className="h-auto w-60 max-w-full rounded-control border border-border bg-white p-2 text-black"
            data-testid="pay-qr"
          />
          <p className="text-xs text-muted-foreground">{t("profile.membership.pay.scan")}</p>
          <a
            href={QR_URL}
            download="qr-nequi-predigol"
            className={secondary}
            data-testid="pay-qr-save"
          >
            <Download aria-hidden />
            {t("profile.membership.pay.saveQr")}
          </a>
        </div>
      ) : null}
      <dl className="rounded-control border border-border-strong bg-elevated px-3.5 py-0.5">
        {pay.breb_key ? (
          <Row label={t("profile.membership.pay.rowKey")}>
            <span className="inline-flex flex-wrap items-center justify-end gap-2">
              <span className="numeric break-all font-semibold" data-testid="pay-key">
                {pay.breb_key}
              </span>
              <button
                type="button"
                className={buttonVariants({ variant: "secondary", size: "xs" })}
                data-testid="pay-copy"
                onClick={() => {
                  void navigator.clipboard
                    ?.writeText(pay.breb_key ?? "")
                    .then(() => setCopied(true));
                }}
              >
                {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
                {copied ? t("profile.membership.pay.copied") : t("profile.membership.pay.copy")}
              </button>
            </span>
          </Row>
        ) : null}
        <Row label={t("profile.membership.pay.rowHolder")}>
          <span className="font-semibold" data-testid="pay-holder">
            {pay.holder}
          </span>
        </Row>
        {price ? (
          <Row label={t("profile.membership.pay.rowValue")}>
            <span className="numeric font-display font-bold" data-testid="pay-price">
              {moneyText(price.expected, price.currency)}
            </span>
            {price.discount_percent ? (
              <span className="block text-xs text-positive">
                {t("profile.membership.pay.withDiscount", { percent: price.discount_percent })}
              </span>
            ) : null}
          </Row>
        ) : null}
      </dl>
    </Step>
  );
}

/** Step 2: the notice, whose form opens where it is asked for, and what happens then - there is nothing else for the reader to do. */
function TellUs({
  data,
  busy,
  error,
  onSend,
  startOpen,
}: {
  data: MyPaymentRequests;
  busy: boolean;
  error: string | null;
  onSend: (body: NonNullable<ReturnType<typeof toBody>>) => void;
  startOpen: boolean;
}) {
  const [open, setOpen] = useState(startOpen);
  return (
    <Step n={2} title={t("profile.membership.pay.step2")} testId="pay-tell">
      <p className="text-sm text-muted-foreground">{t("profile.membership.pay.step2Help")}</p>
      {open ? (
        <PayForm data={data} busy={busy} error={error} onSend={onSend} focus={!startOpen} />
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className={buttonVariants({ variant: "primary", block: true })}
          data-testid="pay-tell-open"
        >
          <Receipt aria-hidden />
          {t("profile.membership.pay.step2Open")}
        </button>
      )}
      <p className="text-xs text-muted-foreground" data-testid="pay-check">
        {t("profile.membership.pay.checked")}
      </p>
    </Step>
  );
}

const METHOD_LABEL: Record<RequestMethod, string> = {
  nequi: "profile.membership.pay.methods.nequi",
  transfer: "profile.membership.pay.methods.transfer",
  other: "profile.membership.pay.methods.other",
};

export function PayForm({
  data,
  busy,
  error,
  onSend,
  focus = false,
}: {
  data: MyPaymentRequests;
  busy: boolean;
  error: string | null;
  onSend: (body: NonNullable<ReturnType<typeof toBody>>) => void;
  /** It has just been opened by its button, which is gone: the keyboard goes on from its first field. */
  focus?: boolean;
}) {
  const [form, setForm] = useState<PayForm>(() => emptyForm(data));
  const [shown, setShown] = useState<FormProblem[]>([]);
  const set = <K extends keyof PayForm>(key: K, value: PayForm[K]) =>
    setForm((f) => ({ ...f, [key]: value }));
  function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    const found = problems(form);
    setShown(found);
    const body = toBody(form, data.terms.version);
    if (body) onSend(body);
  }
  const bad = (p: FormProblem) => shown.includes(p);
  return (
    <form
      onSubmit={submit}
      className="space-y-3"
      noValidate
      aria-label={t("profile.membership.pay.formTitle")}
      data-testid="pay-form"
    >
      <div className="space-y-1">
        <label htmlFor="pay-amount" className="block text-xs font-medium">
          {t("profile.membership.pay.fieldAmount")}
        </label>
        <input
          id="pay-amount"
          inputMode="decimal"
          autoComplete="off"
          autoFocus={focus}
          value={form.amount}
          onChange={(e) => set("amount", e.target.value)}
          aria-invalid={bad("amount")}
          className={cn(field, "numeric")}
          data-testid="pay-amount"
        />
        {bad("amount") ? (
          <p role="alert" className="text-xs text-negative">
            {t("profile.membership.pay.problem.amount")}
          </p>
        ) : null}
      </div>
      <div className="space-y-1">
        <label htmlFor="pay-date" className="block text-xs font-medium">
          {t("profile.membership.pay.fieldDate")}
        </label>
        <input
          id="pay-date"
          type="date"
          value={form.paidOn}
          min={bogotaDay(new Date(), PAID_ON_WINDOW_DAYS)}
          max={bogotaDay()}
          onChange={(e) => set("paidOn", e.target.value)}
          aria-invalid={bad("paidOn")}
          className={field}
          data-testid="pay-date"
        />
        {bad("paidOn") ? (
          <p role="alert" className="text-xs text-negative">
            {t("profile.membership.pay.problem.paidOn", { days: PAID_ON_WINDOW_DAYS })}
          </p>
        ) : null}
      </div>
      <fieldset className="space-y-1">
        <legend className="text-xs font-medium">{t("profile.membership.pay.fieldMethod")}</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {methodsOf(data).map((m) => (
            <label
              key={m}
              className={cn(
                "tap-y relative flex min-h-11 cursor-pointer items-center gap-2 rounded-md border px-3 text-sm",
                form.method === m ? "border-primary bg-elevated" : "border-border",
              )}
            >
              <input
                type="radio"
                name="pay-method"
                value={m}
                checked={form.method === m}
                onChange={() => set("method", m)}
                data-testid={`pay-method-${m}`}
              />
              {t(METHOD_LABEL[m])}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="space-y-1">
        <label htmlFor="pay-reference" className="block text-xs font-medium">
          {t("profile.membership.pay.fieldReference")}
        </label>
        <input
          id="pay-reference"
          maxLength={60}
          autoComplete="off"
          value={form.reference}
          onChange={(e) => set("reference", e.target.value)}
          className={field}
          data-testid="pay-reference"
        />
        <p className="text-caption text-subtle-foreground">
          {t("profile.membership.pay.referenceHelp")}
        </p>
      </div>
      <details className="group rounded-control border border-border">
        <summary className="flex min-h-11 cursor-pointer items-center px-3 text-sm font-medium">
          {t("profile.membership.pay.moreFields")}
        </summary>
        <div className="space-y-3 px-3 pb-3">
          <div className="space-y-1">
            <label htmlFor="pay-payer" className="block text-xs font-medium">
              {t("profile.membership.pay.fieldPayer")}
            </label>
            <input
              id="pay-payer"
              maxLength={100}
              autoComplete="off"
              value={form.payerName}
              onChange={(e) => set("payerName", e.target.value)}
              className={field}
              data-testid="pay-payer"
            />
          </div>
          <div className="space-y-1">
            <label htmlFor="pay-note" className="block text-xs font-medium">
              {t("profile.membership.pay.fieldNote")}
            </label>
            <input
              id="pay-note"
              maxLength={300}
              autoComplete="off"
              value={form.note}
              onChange={(e) => set("note", e.target.value)}
              className={field}
              data-testid="pay-note"
            />
          </div>
        </div>
      </details>
      <div className="space-y-1">
        <label className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            checked={form.acceptTerms}
            onChange={(e) => set("acceptTerms", e.target.checked)}
            aria-invalid={bad("terms")}
            className="mt-1 h-4 w-4"
            data-testid="pay-terms"
          />
          <span>
            {t("profile.membership.pay.acceptTerms")}{" "}
            <Link
              to="/legal/$doc"
              params={{ doc: "terms" }}
              className="underline"
              data-testid="pay-terms-link"
            >
              {t("profile.membership.pay.termsLink", { version: data.terms.version })}
            </Link>
          </span>
        </label>
        {bad("terms") ? (
          <p role="alert" className="text-xs text-negative">
            {t("profile.membership.pay.problem.terms")}
          </p>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="text-xs text-negative" data-testid="pay-error">
          {error}
        </p>
      ) : null}
      <button
        type="submit"
        disabled={busy}
        className={buttonVariants({ variant: "primary", block: true })}
        data-testid="pay-submit"
      >
        {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
        {t("profile.membership.pay.submit")}
      </button>
    </form>
  );
}

function Waiting({
  data,
  busy,
  error,
  onCancel,
}: {
  data: MyPaymentRequests;
  busy: boolean;
  error: string | null;
  onCancel: (id: number) => void;
}) {
  const [asking, setAsking] = useState(false);
  const open = data.open;
  if (!open) return null;
  return (
    <section
      className="space-y-3 rounded-feature border border-gold/45 bg-gold-soft p-4"
      data-testid="pay-waiting"
      role="status"
    >
      <h2 className="flex items-center gap-2 text-title text-gold-strong">
        <Clock aria-hidden className="h-[1.125rem] w-[1.125rem]" />
        {t("profile.membership.pay.waitingTitle")}
      </h2>
      <p className="text-sm">{t("profile.membership.pay.waitingBody", { date: dueText(open) })}</p>
      <dl>
        <Row label={t("profile.membership.pay.sentAmount")} className="border-gold/20">
          <span className="numeric font-semibold">
            {moneyText(open.declared_amount, open.currency)}
          </span>
        </Row>
        <Row label={t("profile.membership.pay.sentDate")} className="border-gold/20">
          <span className="numeric font-semibold">{dayText(open.declared_paid_on)}</span>
        </Row>
        <Row label={t("profile.membership.pay.sentMethod")} className="border-gold/20">
          <span className="font-semibold">{t(METHOD_LABEL[open.method])}</span>
        </Row>
        {open.reference_last4 ? (
          <Row label={t("profile.membership.pay.sentReference")} className="border-gold/20">
            <span className="numeric font-semibold">…{open.reference_last4}</span>
          </Row>
        ) : null}
      </dl>
      <p className="text-xs text-muted-foreground">{t("profile.membership.pay.waitingNoRepay")}</p>
      {error ? (
        <p role="alert" className="text-xs text-negative">
          {error}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {asking ? (
          <>
            <button
              type="button"
              className={secondary}
              disabled={busy}
              onClick={() => onCancel(open.id)}
              data-testid="pay-cancel-confirm"
            >
              {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
              {t("profile.membership.pay.cancelConfirm")}
            </button>
            <button type="button" className={secondary} onClick={() => setAsking(false)}>
              {t("profile.membership.pay.cancelKeep")}
            </button>
          </>
        ) : (
          <button
            type="button"
            className={secondary}
            onClick={() => setAsking(true)}
            data-testid="pay-cancel"
          >
            {t("profile.membership.pay.cancel")}
          </button>
        )}
        <Contact whatsapp={data.whatsapp} />
      </div>
    </section>
  );
}

function Outcome({ data }: { data: MyPaymentRequests }) {
  const kind = lastOutcome(data.requests);
  const last = data.requests[0];
  if (!kind || !last) return null;
  return (
    <p
      role="status"
      className="rounded-control border border-negative/40 bg-negative-soft px-3.5 py-3 text-sm leading-snug"
      data-testid="pay-outcome"
      data-kind={kind}
    >
      {kind === "rejected"
        ? t("profile.membership.pay.rejected", { reason: reasonText(last.decision_code) })
        : t("profile.membership.pay.annulled")}
    </p>
  );
}

/** What the page shows, given the server's answer: pure of hooks except the form's own state (tested with static markup). */
export function PaymentRequestBody({
  data,
  state,
  trialEnds,
  busy = false,
  error = null,
  onSend = () => undefined,
  onCancel = () => undefined,
  formOpen = false,
  contact,
}: {
  data: MyPaymentRequests;
  state: MembershipState;
  /** When the free days end, or ended, of whoever has not paid yet: nothing there is «renewed» (UX-631). */
  trialEnds?: string | null | undefined;
  /** Whom to write to while it cannot be paid here; the chat of the payments when the page says no other. */
  contact?: RenewContact | undefined;
  /** The form of step 2 drawn from the start (tests with static markup). */
  formOpen?: boolean;
  busy?: boolean;
  error?: string | null;
  onSend?: (body: NonNullable<ReturnType<typeof toBody>>) => void;
  onCancel?: (id: number) => void;
}) {
  if (data.open) return <Waiting data={data} busy={busy} error={error} onCancel={onCancel} />;
  if (!mayPay(state)) return null;
  if (!data.available) {
    if (!closedSays(state)) return null;
    return (
      <Card className="space-y-3 p-4" data-testid="pay-closed">
        <h2 className="text-title">{t("profile.membership.pay.closedTitle")}</h2>
        <p className="text-sm text-muted-foreground">{t("profile.membership.pay.closedBody")}</p>
        <RenewOptions contact={contact ?? { whatsapp: data.whatsapp, email: null }} />
      </Card>
    );
  }
  const title =
    trialEnds !== undefined ? "startTitle" : state === "none" ? "requestTitle" : "renewTitle";
  return (
    <Part title={t(`profile.membership.pay.${title}`)} testId="pay-open">
      {trialEnds && (state === "trial" || state === "expiring") ? (
        <p className="text-sm text-muted-foreground" data-testid="pay-after-trial">
          {t("profile.membership.pay.afterTrial", { date: formatDateLong(trialEnds) })}
        </p>
      ) : null}
      <Outcome data={data} />
      <HowToPay data={data} />
      <TellUs data={data} busy={busy} error={error} onSend={onSend} startOpen={formOpen} />
    </Part>
  );
}

export const PAYMENT_REQUEST_KEY = ["v1", "me", "payment-request"] as const;

/** While it cannot be paid here, whoever has free days left is not told so at every visit: whoever needs it, is. */
function closedSays(state: MembershipState): boolean {
  return mayPay(state) && state !== "trial";
}

/**
 * Whether the page still has to say whom to write to: the card of the closed payments already does, with the same buttons. Not
 * until the answer is read, so that nothing at the foot of the page comes and goes.
 */
export function useAsksWhom(state: MembershipState | undefined): boolean {
  const q = useQuery({ queryKey: PAYMENT_REQUEST_KEY, queryFn: v1.myPaymentRequests });
  if (!state || q.isPending) return false;
  return !(q.data && !q.data.open && !q.data.available && closedSays(state));
}

export function PaymentRequestPanel({
  membership,
  contact,
}: {
  membership: Pick<MembershipSummary, "state" | "kind" | "ends_at">;
  contact?: RenewContact | undefined;
}) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: PAYMENT_REQUEST_KEY, queryFn: v1.myPaymentRequests });
  const [error, setError] = useState<string | null>(null);
  const done = () => {
    setError(null);
    void qc.invalidateQueries({ queryKey: PAYMENT_REQUEST_KEY });
    void qc.invalidateQueries({ queryKey: ["v1", "me", "membership"] });
  };
  const send = useMutation({
    mutationFn: v1.sendPaymentRequest,
    onSuccess: done,
    onError: (e) => {
      setError(errorMessage(e));
      void qc.invalidateQueries({ queryKey: PAYMENT_REQUEST_KEY });
    },
  });
  const cancel = useMutation({
    mutationFn: v1.cancelPaymentRequest,
    onSuccess: done,
    onError: (e) => setError(errorMessage(e)),
  });
  if (!q.data) return null; // a failed read shows nothing here: the membership block says the rest
  return (
    <PaymentRequestBody
      data={q.data}
      state={membership.state}
      trialEnds={onTrial(membership) ? membership.ends_at : undefined}
      contact={contact}
      busy={send.isPending || cancel.isPending}
      error={error}
      onSend={(body) => send.mutate(body)}
      onCancel={(id) => cancel.mutate(id)}
    />
  );
}
