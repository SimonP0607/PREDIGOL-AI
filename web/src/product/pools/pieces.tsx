/** The pieces of «La polla» (UX-563) that its pages share. */
import { useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Check, ChevronLeft, Copy, Minus, Plus, Share2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { BACK_LINK } from "@/components/layout/nav";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { fieldVariants } from "@/components/ui/field";
import { useAuth } from "@/lib/auth/AuthProvider";
import { hasSheet, inSheet } from "@/lib/share/sheet";
import { cn } from "@/lib/utils";
import { PAGE_TITLE_QUIET } from "@/product/shared/pageTitle";
import { isCode, problem } from "./model";
import { t } from "./text";

export const NOTE = "text-caption text-muted-foreground";

/** The way back to the reader's groups, or to one of them, and the title of the page under it. */
export function Head({
  title,
  line,
  back,
  to = "/polla",
}: {
  title: string;
  line?: ReactNode;
  /** Where the link goes, by its name. */
  back?: string | undefined;
  to?: string;
}) {
  return (
    <div className="space-y-1">
      {back ? (
        <Link to={to as never} className={cn(BACK_LINK, "-ml-1.5")} data-testid="pool-back">
          <ChevronLeft aria-hidden className="h-5 w-5" />
          <span className="min-w-0 truncate">{back}</span>
        </Link>
      ) : null}
      <h1 className={cn(PAGE_TITLE_QUIET, "break-words lg:text-2xl")}>{title}</h1>
      {line ? <p className="text-small text-muted-foreground">{line}</p> : null}
    </div>
  );
}

const STEP =
  "motion-press grid h-11 w-11 shrink-0 cursor-pointer place-items-center text-foreground-soft hover:text-primary focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary disabled:cursor-default disabled:text-border-strong";

/** The goals of a side: less, the figure and more. Nothing yet is a dot, not a nought. */
export function Stepper({
  value,
  team,
  most,
  onStep,
}: {
  value: number | null;
  team: string;
  most: number;
  onStep: (by: 1 | -1) => void;
}) {
  return (
    <div
      role="group"
      aria-label={t("pools.score.goals", { team })}
      className="flex shrink-0 items-center rounded-xl border border-border-strong bg-background/40"
    >
      <button
        type="button"
        className={STEP}
        aria-label={t("pools.score.less", { team })}
        disabled={value === 0}
        onClick={() => onStep(-1)}
      >
        <Minus aria-hidden className="h-4 w-4" strokeWidth={2.5} />
      </button>
      <output className="numeric w-7 text-center font-display text-xl font-bold leading-none">
        {value === null ? (
          <>
            <span aria-hidden className="text-muted-foreground">
              ·
            </span>
            <span className="sr-only">{t("pools.score.unsaid")}</span>
          </>
        ) : (
          value
        )}
      </output>
      <button
        type="button"
        className={STEP}
        aria-label={t("pools.score.more", { team })}
        disabled={value === most}
        onClick={() => onStep(1)}
      >
        <Plus aria-hidden className="h-4 w-4" strokeWidth={2.5} />
      </button>
    </div>
  );
}

/** «Cómo se juega», in three lines. */
export function HowItIsPlayed({ className }: { className?: string }) {
  return (
    <div className={className}>
      <h2 className={NOTE}>{t("pools.how.title")}</h2>
      <ol className="mt-1.5 list-decimal space-y-1.5 pl-5 text-sm">
        <li>{t("pools.how.one")}</li>
        <li>{t("pools.how.two")}</li>
        <li>{t("pools.how.three")}</li>
      </ol>
    </div>
  );
}

function useCopied(): [boolean, () => void] {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const later = setTimeout(() => setCopied(false), 4000);
    return () => clearTimeout(later);
  }, [copied]);
  return [copied, () => setCopied(true)];
}

/** On a phone the system's own sheet; with a mouse, or where it does not open, the text and the link are copied. */
export function ShareButton({
  text,
  path,
  label,
  className,
}: {
  text: string;
  path: string;
  label: string;
  className?: string | undefined;
}) {
  const [copied, done] = useCopied();
  async function share() {
    const url = `${window.location.origin}${path}`;
    if (hasSheet() && (await inSheet({ text, url }))) return;
    try {
      await navigator.clipboard.writeText(`${text} ${url}`);
      done();
    } catch {
      toast.error(t("pools.share.failed", { link: url.replace(/^https?:\/\//, "") }));
    }
  }
  return (
    <>
      <span role="status" className="sr-only">
        {copied ? t("pools.share.copied") : ""}
      </span>
      <Button onClick={() => void share()} className={className} data-testid="pool-share">
        {copied ? <Check aria-hidden /> : <Share2 aria-hidden />}
        {copied ? t("pools.share.copied") : label}
      </Button>
    </>
  );
}

/** The link of a group, copied. */
export function CopyLink({ path, className }: { path: string; className?: string | undefined }) {
  const [copied, done] = useCopied();
  async function copy() {
    const url = `${window.location.origin}${path}`;
    try {
      await navigator.clipboard.writeText(url);
      done();
    } catch {
      toast.error(t("pools.group.copyFailed", { link: url.replace(/^https?:\/\//, "") }));
    }
  }
  return (
    <>
      <span role="status" className="sr-only">
        {copied ? t("pools.group.copied") : ""}
      </span>
      <Button
        variant="secondary"
        onClick={() => void copy()}
        className={className}
        data-testid="pool-copy"
      >
        {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
        {copied ? t("pools.group.copied") : t("pools.group.copy")}
      </Button>
    </>
  );
}

/**
 * The name the others see, and the way to change it here: whoever plays decides how they are seen before they enter. A name that is the
 * first part of their address is not one they chose (`must`): the box is open, and nothing else goes on until they write another. It is no
 * form of its own: it is drawn inside the form of a new group, and a form inside another one sends the browser to a new page.
 */
export function SeenAs({ name, must }: { name: string; must: boolean }) {
  const auth = useAuth();
  const client = useQueryClient();
  const [open, setOpen] = useState(must);
  const [value, setValue] = useState(must ? "" : name);
  const [busy, setBusy] = useState(false);
  const [wrong, setWrong] = useState<string | null>(null);

  async function save() {
    const next = value.trim();
    if (busy || !next || next === name) return;
    setBusy(true);
    setWrong(null);
    try {
      await auth.updatePreferences({ display_name: next });
      await Promise.all([
        client.invalidateQueries({ queryKey: ["v1", "pools"] }),
        client.invalidateQueries({ queryKey: ["v1", "pool-options"] }),
      ]);
      setOpen(false);
    } catch (err) {
      setWrong(isCode(err, "display_name_taken") ? t("pools.seen.taken") : problem(err));
    } finally {
      setBusy(false);
    }
  }

  if (!open)
    return (
      <p className={cn(NOTE, "flex flex-wrap items-center gap-x-1.5")} data-testid="pool-seen">
        <span className="min-w-0 break-words">{t("pools.seen.as", { name })}</span>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="tap-y relative min-w-11 rounded-sm text-left font-semibold text-primary underline-offset-4 hover:underline"
        >
          {t("pools.seen.change")}
        </button>
      </p>
    );
  return (
    <div className="flex flex-wrap items-start gap-2" data-testid="pool-seen-form">
      <Field
        label={t("pools.seen.label")}
        hint={must ? t("pools.seen.need") : t("pools.seen.only")}
        error={wrong}
        className="flex-[1_1_14rem]"
      >
        {(control) => (
          <input
            {...control}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key !== "Enter") return;
              e.preventDefault();
              void save();
            }}
            maxLength={24}
            autoComplete="nickname"
            enterKeyHint="done"
            className={fieldVariants()}
          />
        )}
      </Field>
      <Button
        variant="secondary"
        loading={busy}
        disabled={!value.trim() || value.trim() === name}
        onClick={() => void save()}
        className="mt-[1.375rem]"
      >
        {t("pools.group.save")}
      </Button>
    </div>
  );
}
