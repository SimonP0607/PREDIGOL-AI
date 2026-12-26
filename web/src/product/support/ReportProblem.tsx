/**
 * «Escríbenos» (plan UX, A14; section 32; UX-516): one sheet, reachable from Ayuda, from every error a page shows and from a match
 * («¿Ves un dato incorrecto?»). Two steps in it: what it is about, from big options that say when we answer - a sheet from the
 * bottom on a phone, from the side on a desk -, and then up to 2,000 characters, with what helps to answer that kind of message.
 * It says what goes with it (the screen, the version, the device, the last error's reference; never a password or another form's
 * contents) and gives the ticket's number and when it will be answered. A question about one's own data goes to «Privacidad y
 * datos», with its legal deadline. Nothing here changes a pick, a probability or anything PrediGol publishes: it only writes to
 * the reader's own messages.
 */
import { useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { CheckCircle2, ChevronRight, Loader2, ShieldCheck } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { v1, LiveApiError } from "@/lib/api/v1/client";
import type { SupportCategory, SupportTicket } from "@/lib/api/v1/types_support";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatDateTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { errorMessage } from "@/product/shared/States";
import { buildContext } from "./context";
import {
  CATEGORIES,
  MAX_OPEN,
  MAX_TEXT,
  ReportContext,
  type ReportOptions,
  type ReportValue,
} from "./report";
import { fieldVariants } from "@/components/ui/field";

/** A finger, or a screen too narrow for a side panel: the sheet comes up from the bottom. */
const SHEET_QUERY = "(pointer: coarse), (max-width: 639px)";

function fromBottom(): boolean {
  return typeof window !== "undefined" && !!window.matchMedia?.(SHEET_QUERY).matches;
}

export function ReportProblemProvider({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const [options, setOptions] = useState<ReportOptions | null>(null);
  const [side, setSide] = useState<"bottom" | "right">("bottom");
  const user = auth.user;
  const available =
    auth.status === "signed-in" &&
    Boolean(user?.support) &&
    (user?.role !== "SUPER_ADMIN" || auth.previewAsUser);
  const open = useCallback((next: ReportOptions = {}) => {
    setSide(fromBottom() ? "bottom" : "right");
    setOptions(next);
  }, []);
  const value = useMemo<ReportValue>(() => ({ available, open }), [available, open]);
  return (
    <ReportContext.Provider value={value}>
      {children}
      {available ? (
        <Sheet open={options !== null} onOpenChange={(next) => (next ? null : setOptions(null))}>
          <SheetContent
            side={side}
            closeLabel={t("support.report.close")}
            data-testid="report-sheet"
            className={cn(
              "overflow-y-auto",
              side === "bottom"
                ? "max-h-[92dvh] px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-5"
                : "w-full px-5 py-5 sm:max-w-md",
            )}
          >
            {options !== null ? (
              <ReportForm
                key={JSON.stringify(options)}
                options={options}
                onClose={() => setOptions(null)}
              />
            ) : null}
          </SheetContent>
        </Sheet>
      ) : null}
    </ReportContext.Provider>
  );
}

const OPTION =
  "flex min-h-14 items-center gap-3 rounded-control border border-border bg-card px-3 py-2 text-left transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function ReportForm({ options, onClose }: { options: ReportOptions; onClose: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [category, setCategory] = useState<SupportCategory | null>(options.category ?? null);
  const [text, setText] = useState(() => (options.text ?? "").slice(0, MAX_TEXT));
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<{ message: string; full: boolean } | null>(null);
  const [done, setDone] = useState<SupportTicket | null>(null);
  // the context as it is now (the screen behind the sheet), shown to the reader before it goes
  const [context] = useState(() =>
    buildContext({ matchId: options.matchId, requestId: options.requestId }),
  );
  const textId = useId();
  const countId = useId();
  const length = text.trim().length;
  // the reader chose what it is about: the writing is next, and its field is ready
  const textRef = useRef<HTMLTextAreaElement>(null);
  const chose = useRef(false);
  useEffect(() => {
    if (category && chose.current) textRef.current?.focus();
  }, [category]);

  async function send() {
    if (!category || length === 0 || busy) return;
    setBusy(true);
    setFailure(null);
    try {
      const ticket = await v1.openTicket({ category, text: text.trim(), context });
      setDone(ticket);
      await qc.invalidateQueries({ queryKey: ["me", "support"] });
    } catch (err) {
      const full = err instanceof LiveApiError && err.code === "too_many_open";
      setFailure({ message: errorMessage(err), full });
    } finally {
      setBusy(false);
    }
  }

  function go(to: string) {
    onClose();
    void navigate({ to: to as never });
  }

  if (done) {
    return (
      <div className="flex flex-col gap-3" data-testid="report-done" role="status">
        <SheetHeader className="pr-10 text-left">
          <SheetTitle className="flex items-center gap-2 font-display">
            <CheckCircle2 aria-hidden className="h-5 w-5 text-positive" />
            {t("support.report.done.title")}
          </SheetTitle>
          <SheetDescription className="text-sm text-foreground">
            {done.respond_by
              ? t("support.report.done.body", {
                  id: done.id,
                  date: formatDateTime(done.respond_by),
                })
              : t("support.ticket.title", { id: done.id })}
          </SheetDescription>
        </SheetHeader>
        <p className="text-sm text-muted-foreground">{t("support.report.done.email")}</p>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => go(`/help/messages/${done.id}`)}
            data-testid="report-see"
            className={buttonVariants({ variant: "primary" })}
          >
            {t("support.report.done.see")}
          </button>
          <button
            type="button"
            onClick={onClose}
            className={buttonVariants({ variant: "secondary" })}
          >
            {t("support.report.close")}
          </button>
        </div>
      </div>
    );
  }

  return (
    <form
      className="flex flex-col gap-4"
      data-testid="report-form"
      onSubmit={(e) => {
        e.preventDefault();
        void send();
      }}
    >
      <SheetHeader className="pr-10 text-left">
        <SheetTitle className="font-display">{t("support.report.title")}</SheetTitle>
        <SheetDescription>{t("support.report.description")}</SheetDescription>
      </SheetHeader>
      {category === null ? (
        <div className="flex flex-col gap-2" role="group" aria-labelledby={`${textId}-about`}>
          <p id={`${textId}-about`} className="text-sm font-semibold">
            {t("support.report.categoryLabel")}
          </p>
          {CATEGORIES.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => {
                chose.current = true;
                setCategory(c);
              }}
              data-testid={`report-category-${c}`}
              className={OPTION}
            >
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold">
                  {t(`support.report.category.${c}.label`)}
                </span>
                <span className="block text-caption text-muted-foreground">
                  {t(`support.report.category.${c}.hint`)}
                </span>
              </span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </button>
          ))}
          <button
            type="button"
            onClick={() => go("/profile#privacy")}
            data-testid="report-privacy"
            className={OPTION}
          >
            <ShieldCheck aria-hidden className="h-4 w-4 shrink-0 text-primary" />
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold">
                {t("support.report.privacy.label")}
              </span>
              <span className="block text-caption text-muted-foreground">
                {t("support.report.privacy.hint")}
              </span>
            </span>
            <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
          </button>
        </div>
      ) : (
        <>
          <div
            className="flex items-center justify-between gap-3 rounded-control border border-primary/50 bg-primary/10 py-1.5 pl-3 pr-1"
            data-testid="report-chosen"
            data-category={category}
          >
            <span className="min-w-0">
              <span className="block text-sm font-semibold">
                {t(`support.report.category.${category}.label`)}
              </span>
              <span className="block text-caption text-muted-foreground">
                {t(`support.report.category.${category}.hint`)}
              </span>
            </span>
            <button
              type="button"
              onClick={() => setCategory(null)}
              data-testid="report-change"
              className="inline-flex min-h-11 shrink-0 items-center rounded-control px-3 text-sm font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary"
            >
              {t("support.report.change")}
            </button>
          </div>
          <div className="flex flex-col gap-1.5">
            <label htmlFor={textId} className="text-sm font-semibold">
              {t("support.report.textLabel")}
            </label>
            <textarea
              id={textId}
              ref={textRef}
              value={text}
              rows={5}
              maxLength={MAX_TEXT}
              aria-describedby={countId}
              placeholder={t(`support.report.placeholder.${category}`)}
              onChange={(e) => setText(e.target.value)}
              data-testid="report-text"
              className={fieldVariants({ size: "area" })}
            />
            <p id={countId} className="text-right text-caption text-subtle-foreground numeric">
              {t("support.report.counter", { count: text.length, max: MAX_TEXT })}
            </p>
            {context.match_id ? (
              <p className="text-caption text-muted-foreground">
                {t("support.report.matchLinked")}
              </p>
            ) : null}
          </div>
          <p
            className="text-caption text-muted-foreground"
            data-testid="report-context"
            data-route={context.route ?? undefined}
          >
            {t("support.report.context.body")}
            {context.request_id ? (
              <span className="numeric">
                {" "}
                {t("support.report.context.error", { id: context.request_id })}
              </span>
            ) : null}
          </p>
        </>
      )}
      {failure ? (
        <div role="alert" className="text-sm text-negative" data-testid="report-error">
          <p>{failure.full ? t("support.report.full", { max: MAX_OPEN }) : failure.message}</p>
          {failure.full ? (
            <button
              type="button"
              onClick={() => go("/help")}
              className="mt-1 inline-flex min-h-11 items-center font-medium text-primary underline-offset-4 hover:underline"
            >
              {t("support.report.openTickets")}
            </button>
          ) : null}
        </div>
      ) : null}
      {category === null ? null : (
        <div className="flex flex-wrap justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className={buttonVariants({ variant: "secondary" })}
          >
            {t("support.report.cancel")}
          </button>
          <button
            type="submit"
            disabled={length === 0 || busy}
            data-testid="report-send"
            className={buttonVariants({ variant: "primary" })}
          >
            {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
            {busy ? t("support.report.sending") : t("support.report.send")}
          </button>
        </div>
      )}
    </form>
  );
}
