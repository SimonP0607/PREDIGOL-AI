/**
 * /register (UX-038, tramo 1 of the user's flow): a person opens their own account. Name, e-mail, mobile, a unique
 * nickname, a password and the four required consents - each box with the exact sentence the server stores and the
 * version it was shown - and one answer whatever the address: «revisa tu correo». The account is pending until the
 * e-mail's link is opened; its free days start then (UX-631). The page exists only while the API says the registration
 * is open (FBI_SIGNUP and its locks): otherwise it says so.
 */
import { useMemo, useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { CircleCheck, Loader2, Mail, MessageCircle, UserPlus } from "lucide-react";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { Language } from "@/lib/api/v1/types_auth";
import type { ConsentKind } from "@/lib/api/v1/types_customer";
import { passwordReady } from "@/lib/auth/passwordRule";
import { t, useI18n } from "@/lib/i18n";
import { detectTimeZone } from "@/lib/time";
import { ConsentBox } from "@/product/legal/ConsentBox";
import { priceLine } from "@/product/membership/membership";
import { Opening } from "@/components/layout/Splash";
import { Loading } from "@/components/system/Loading";
import { useHold } from "@/lib/useHold";
import { Card, ErrorState, SkeletonBlock } from "@/product/shared/States";
import { WhatsappLink } from "@/product/support/WhatsappLink";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  AccountShell,
  FormSection,
  Notice,
  SideLink,
  accountButton,
  accountInput,
} from "./AccountShell";
import { meantAddress } from "./emailTypo";
import { OpenMailbox } from "./Mailbox";
import { NewPassword } from "./NewPassword";
import { RegisterScene } from "./RegisterScene";
import { stepError } from "./stepError";
import { waitText } from "./wait";
import { keepWay } from "./wayBack";

type Sent = "idle" | "sent";

/** For how long the page waits for its answer before it is drawn without it. */
const OPENING_MS = 600;

/**
 * The form while its sentences come, with the height of its three cards: the title is already where it stays. With one low card the page was
 * drawn in the middle of the screen, and jumped to the top when the form took its place (UX-648).
 */
function FormOnItsWay() {
  return (
    <Loading className="space-y-3.5" data-testid="register-waiting">
      <SkeletonBlock className="h-[30.75rem]" />
      <SkeletonBlock className="h-[18.875rem]" />
      <SkeletonBlock className="h-[31rem]" />
    </Loading>
  );
}

/**
 * While the registration is closed (UX-624): the public page sends here whoever wants to start, so the page asks for the account in their
 * name - the owner's WhatsApp with the sentence written, or his address. With neither, it says that accounts cannot be made from here.
 */
function AskForAccount() {
  const contact = useQuery(live.supportContact);
  const { whatsapp = null, email = null } = contact.data ?? {};
  if (contact.isPending) return <SkeletonBlock className="h-12 rounded-control" />;
  if (!whatsapp && !email)
    return (
      <Notice tone="info" testId="signup-closed">
        {t("auth.signup.closed")}
      </Notice>
    );
  return (
    <div className="space-y-3" data-testid="signup-ask">
      <WhatsappLink
        digits={whatsapp}
        text={t("auth.signup.askText")}
        code={false}
        className={accountButton}
        testId="signup-ask-whatsapp"
      >
        <MessageCircle aria-hidden className="h-4 w-4" />
        {t("support.login.whatsapp")}
      </WhatsappLink>
      {email ? (
        <a
          href={`mailto:${email}?subject=${encodeURIComponent(t("auth.signup.askTitle"))}`}
          className={cn(
            buttonVariants({ variant: "secondary", size: "lg", block: true, wrap: true }),
          )}
        >
          <Mail aria-hidden className="h-4 w-4" />
          {t("support.login.email", { email })}
        </a>
      ) : null}
    </div>
  );
}

/** Why the button waits: the fields left, by their name when they are one or two, and the boxes left to tick (UX-631). */
export function whatIsMissing(blank: readonly string[], boxes: number): string {
  return [
    blank.length === 0
      ? null
      : blank.length <= 2
        ? t("auth.signup.missingNamed", { fields: blank.join(", ") })
        : t("auth.signup.missingFields", { count: blank.length }),
    boxes > 0 ? t("auth.signup.missingBoxes", { count: boxes }) : null,
  ]
    .filter(Boolean)
    .join(" ");
}

/** What the form says of a registration sent back: the nickname that stayed in their own first try, the connection's attempts, or the rest. */
export function whyNot(err: unknown, theirs: boolean): string {
  if (err instanceof LiveApiError) {
    if (err.code === "display_name_taken" && theirs) return t("auth.signup.nicknameKept");
    // in a mobile network many people share an address: whoever reads this may have tried once
    if (err.code === "too_many_attempts")
      return t("auth.signup.tooMany", { wait: waitText(err.retryAfter) });
  }
  return stepError(err);
}

export function RegisterPage({ next }: { next?: string | undefined }) {
  const { locale } = useI18n();
  const boxes = useQuery({
    queryKey: ["auth", "signup", "consents", locale],
    queryFn: () => v1.signupConsents(locale),
    retry: false,
    staleTime: 60_000,
  });
  const closed = boxes.error instanceof LiveApiError && boxes.error.status === 404;
  // The crest stays until the answer is here, which the head of the page has asked for already (earlyScript.ts): a page drawn for a moment
  // without it jumped when it came, whichever it was (UX-648). Only as the page opens: whoever changes its language later keeps the page.
  const [drawn, setDrawn] = useState(false);
  const opening = useHold(!drawn && boxes.isPending, "register", OPENING_MS);
  if (!drawn && !opening) setDrawn(true);
  const purposes = boxes.data?.purposes ?? [];

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  // «gmail.co» is on its way to «gmail.com»: nothing is asked while it is being written
  const [writing, setWriting] = useState(false);
  const [phone, setPhone] = useState("");
  const [nickname, setNickname] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [ticked, setTicked] = useState<ReadonlySet<ConsentKind>>(new Set());
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const [state, setState] = useState<Sent>("idle");
  /** The nickname of what was sent: whoever comes back to correct the address finds it taken, by themselves. */
  const [kept, setKept] = useState<string | null>(null);
  const [resent, setResent] = useState<"idle" | "busy" | "sent" | "failed">("idle");
  const zone = useMemo(detectTimeZone, []);

  const missing = purposes.filter((p) => !ticked.has(p.kind)).length;
  const everyBox = purposes.length > 0 && missing === 0;
  // the free days of a new account; until they are known, their sentence keeps its room and is not read
  const days = boxes.data?.trial_days;
  const price = priceLine(boxes.data?.prices ?? []);
  // only what the field itself says (the browser's own rule for an address): a tick, never a promise that it exists
  const meant = meantAddress(email);
  const emailLooksRight = !meant && /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.trim());
  // what the button waits for, by the name each field has on the page
  const blank = [
    firstName.trim() ? null : t("auth.signup.firstName"),
    lastName.trim() ? null : t("auth.signup.lastName"),
    email.trim() ? null : t("auth.signup.email"),
    phone.trim() ? null : t("auth.signup.phone"),
    nickname.trim() ? null : t("auth.signup.nickname"),
    passwordReady(password, repeat, { email: email.trim(), name: nickname.trim() })
      ? null
      : t("auth.signup.groupAccess"),
  ].filter((x) => x !== null);
  const ready = blank.length === 0 && everyBox;

  function toggle(kind: ConsentKind, on: boolean) {
    setTicked((prev) => {
      const next = new Set(prev);
      if (on) next.add(kind);
      else next.delete(kind);
      return next;
    });
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!ready || busy) return;
    setBusy(true);
    setFailure(null);
    try {
      await v1.signup({
        first_name: firstName,
        last_name: lastName,
        email: email.trim(),
        phone,
        nickname: nickname.trim(),
        password,
        language: locale as Language,
        timezone: zone,
        consents: purposes.map((p) => ({ kind: p.kind, granted: true, version: p.version })),
      });
      setPassword("");
      setRepeat("");
      setKept(nickname.trim());
      keepWay(next);
      setState("sent");
    } catch (err) {
      if (err instanceof LiveApiError && err.code === "legal_text_changed") {
        setTicked(new Set());
        setFailure(t("auth.signup.textChanged"));
        await boxes.refetch();
      } else setFailure(whyNot(err, nickname.trim() === kept));
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    setResent("busy");
    try {
      await v1.resendVerification(email.trim());
      setResent("sent");
    } catch {
      setResent("failed");
    }
  }

  if (opening) return <Opening />;

  if (closed) {
    return (
      <AccountShell
        title={t("auth.signup.askTitle")}
        subtitle={t("auth.signup.askBody")}
        testId="register-page"
      >
        <AskForAccount />
        <SideLink href="/login">{t("auth.signup.haveAccount")}</SideLink>
      </AccountShell>
    );
  }

  if (state === "sent") {
    return (
      <AccountShell title={t("auth.signup.sentTitle")} testId="register-page">
        <Notice tone="ok" testId="signup-sent">
          {t("auth.signup.sent", { email: email.trim() })}
        </Notice>
        {days ? (
          <p className="text-sm text-muted-foreground">
            {t("auth.signup.sentNext", { count: days })}
          </p>
        ) : null}
        <OpenMailbox email={email} />
        {resent === "sent" ? (
          <Notice tone="ok" testId="signup-resent">
            {t("auth.resendConfirmationSent")}
          </Notice>
        ) : (
          <button
            type="button"
            onClick={() => void resend()}
            disabled={resent === "busy"}
            className={buttonVariants({ variant: "secondary", block: true, wrap: true })}
            data-testid="signup-resend"
          >
            {resent === "busy" ? (
              <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
            ) : (
              <Mail aria-hidden className="h-4 w-4" />
            )}
            {t("auth.signup.resend")}
          </button>
        )}
        {resent === "failed" ? <Notice tone="error">{t("errors.generic")}</Notice> : null}
        <button
          type="button"
          onClick={() => {
            setState("idle");
            setResent("idle");
          }}
          className="tap-y relative block w-full text-center text-sm font-medium text-primary underline-offset-2 hover:underline"
          data-testid="signup-wrong-email"
        >
          {t("auth.signup.wrongEmail")}
        </button>
        <SideLink href="/login">{t("auth.account.toLoginNow")}</SideLink>
      </AccountShell>
    );
  }

  return (
    <AccountShell
      title={t("auth.signup.title")}
      subtitle={
        <span className={days ? undefined : "invisible"}>
          {t("auth.signup.subtitle", { count: days ?? 0 })}
        </span>
      }
      testId="register-page"
      sections
      scene={<RegisterScene days={days} price={price} />}
    >
      {boxes.isPending ? (
        <FormOnItsWay />
      ) : boxes.isError ? (
        // without its boxes the form could never be sent
        <Card>
          <ErrorState error={boxes.error} onRetry={() => void boxes.refetch()} />
        </Card>
      ) : (
        <form
          onSubmit={(e) => void submit(e)}
          className="space-y-3.5"
          noValidate
          data-testid="register-form"
        >
          <FormSection n={1} title={t("auth.signup.groupData")}>
            <div className="grid gap-3.5 min-[340px]:grid-cols-2">
              <label className="block">
                <span className="text-xs font-medium text-muted-foreground">
                  {t("auth.signup.firstName")}
                </span>
                <input
                  type="text"
                  name="given-name"
                  autoComplete="given-name"
                  required
                  maxLength={60}
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  className={accountInput}
                  data-testid="signup-first-name"
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-muted-foreground">
                  {t("auth.signup.lastName")}
                </span>
                <input
                  type="text"
                  name="family-name"
                  autoComplete="family-name"
                  required
                  maxLength={60}
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  className={accountInput}
                  data-testid="signup-last-name"
                />
              </label>
            </div>
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">
                {t("auth.signup.email")}
              </span>
              <span className="relative block">
                <input
                  type="email"
                  name="email"
                  autoComplete="username"
                  inputMode="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  onFocus={() => setWriting(true)}
                  onBlur={() => setWriting(false)}
                  className={cn(accountInput, emailLooksRight && "pr-10")}
                  data-testid="signup-email"
                />
                {emailLooksRight ? (
                  <CircleCheck
                    aria-hidden
                    className="pointer-events-none absolute right-3 top-1/2 mt-0.5 h-[1.125rem] w-[1.125rem] -translate-y-1/2 text-positive"
                    data-testid="signup-email-ok"
                  />
                ) : null}
              </span>
            </label>
            {meant && !writing ? (
              <button
                type="button"
                onClick={() => setEmail(meant)}
                className="tap-y relative -mt-2 block max-w-full break-words text-left text-[0.8125rem] font-medium text-primary underline-offset-2 hover:underline"
                data-testid="signup-email-meant"
              >
                {t("auth.signup.meant", { email: meant })}
              </button>
            ) : null}
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">
                {t("auth.signup.phone")}
              </span>
              <input
                type="tel"
                name="tel"
                autoComplete="tel"
                inputMode="tel"
                required
                maxLength={40}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                aria-describedby="signup-phone-hint"
                className={accountInput}
                data-testid="signup-phone"
              />
              <span id="signup-phone-hint" className="mt-1 block text-xs text-muted-foreground">
                {t("auth.signup.phoneHint")}
              </span>
            </label>
            <label className="block">
              <span className="text-xs font-medium text-muted-foreground">
                {t("auth.signup.nickname")}
              </span>
              <input
                type="text"
                name="nickname"
                autoComplete="nickname"
                required
                maxLength={24}
                value={nickname}
                onChange={(e) => setNickname(e.target.value)}
                aria-describedby="signup-nickname-hint"
                className={accountInput}
                data-testid="signup-nickname"
              />
              <span id="signup-nickname-hint" className="mt-1 block text-xs text-muted-foreground">
                {t("auth.signup.nicknameHint")}
              </span>
            </label>
          </FormSection>
          <FormSection n={2} title={t("auth.signup.groupAccess")}>
            <NewPassword
              first
              hideEmail
              email={email.trim()}
              name={nickname.trim()}
              value={password}
              onChange={setPassword}
              repeat={repeat}
              onRepeat={setRepeat}
            />
          </FormSection>
          <section className="card-surface rounded-feature p-4">
            <fieldset data-testid="signup-consents">
              <legend className="flex items-center gap-2.5 text-title">
                <span
                  aria-hidden
                  className="numeric inline-flex h-[1.625rem] w-[1.625rem] shrink-0 items-center justify-center rounded-full bg-primary-soft font-display text-[0.8125rem] font-extrabold text-primary"
                >
                  3
                </span>
                {t("auth.signup.consentsTitle")}
              </legend>
              <p className="mt-2 text-[0.8125rem] leading-snug text-muted-foreground">
                {t("auth.signup.consentsIntro")}
              </p>
              <div className="mt-1 divide-y divide-border">
                {purposes.map((p) => (
                  <ConsentBox
                    key={p.kind}
                    purpose={p}
                    ticked={ticked.has(p.kind)}
                    onToggle={(on) => toggle(p.kind, on)}
                    testId={`signup-consent-${p.kind}`}
                  />
                ))}
              </div>
            </fieldset>
          </section>
          {failure ? (
            <Notice tone="error" testId="signup-error">
              {failure}
            </Notice>
          ) : null}
          <button
            type="submit"
            disabled={!ready || busy}
            className={buttonVariants({ variant: "primary", size: "lg", block: true })}
            data-testid="signup-submit"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserPlus className="h-4 w-4" />}
            {busy ? t("auth.signup.submitting") : t("auth.signup.submit")}
          </button>
          {ready ? null : (
            <p
              className="text-center text-[0.8125rem] text-muted-foreground"
              data-testid="signup-missing"
            >
              {whatIsMissing(blank, missing)}
            </p>
          )}
          {/* what comes after the free days, said before the account is open; at a desk the picture side says it */}
          {price ? (
            <p
              className="text-center text-xs text-balance text-subtle-foreground lg:hidden"
              data-testid="signup-then"
            >
              {t("auth.signup.then", { price })}
            </p>
          ) : null}
        </form>
      )}
      <SideLink href="/login">{t("auth.signup.haveAccount")}</SideLink>
    </AccountShell>
  );
}
