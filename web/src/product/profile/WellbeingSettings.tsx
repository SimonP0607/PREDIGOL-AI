/**
 * «Solo fútbol» and the voluntary pause (plan PM, PM-14-07; FBI_WELLBEING): two choices of the reader's own, on a screen of Perfil of
 * their own since UX-515 - they were the end of «Idioma, zona y preferencias», where nobody looks for them.
 * Both end the same way - no price, pick or parlay anywhere - and both are saved on the server (PUT /me/wellbeing), where the calls
 * that are a price are refused for them. A running pause runs to its date and nobody can end it before, so a tap only asks: the date and
 * that it cannot be shortened are read before «Sí, pausar» (FE-011). Nothing is drawn while the owner has not opened the choice.
 */
import { useRef, useState } from "react";
import { Link } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { buttonVariants } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { useWellbeing } from "@/lib/auth/AuthProvider";
import { t } from "@/product/wellbeing/wellbeingText";
import { formatDateTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { legalPath } from "@/product/legal/links";
import { Group } from "./Block";

const PAUSES = [1, 7, 30] as const;
type Days = (typeof PAUSES)[number];
const DAY_MS = 86_400_000;
const RESPONSIBLE = legalPath("responsible_gaming").slice("/legal/".length);

/** The question comes out from under a phone's bar, once, when it appears (one function, so a redraw does not repeat it). */
const intoView = (el: HTMLElement | null) => el?.scrollIntoView?.({ block: "nearest" });

/** The choices, or nothing while the owner has not opened them. */
export function WellbeingSettings() {
  return useWellbeing().available ? <WellbeingForm /> : null;
}

function WellbeingForm() {
  const w = useWellbeing();
  const client = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [asked, setAsked] = useState<{ days: Days; until: string } | null>(null);
  const paused = w.pausedUntil !== null;
  // «Cancelar» goes with the question: the keyboard goes back to the button that asked
  const from = useRef<HTMLButtonElement | null>(null);
  // a running pause is only offered what makes it longer: the server refuses the rest
  const ends = w.pausedUntil === null ? 0 : Date.parse(w.pausedUntil);
  const offered = PAUSES.filter((days) => Date.now() + days * DAY_MS > ends);

  async function save(body: { football_only?: boolean; pause_days?: 0 | Days }) {
    if (busy) return;
    setBusy(true);
    setError(null);
    setAsked(null);
    try {
      await v1.putWellbeing(body);
      await client.invalidateQueries({ queryKey: ["auth", "me"] });
    } catch (e) {
      setError(
        e instanceof LiveApiError && e.code === "pause_running"
          ? t("wellbeing.pauseRunning")
          : t("wellbeing.failed"),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5" data-testid="wellbeing-settings" aria-busy={busy}>
      <Group title={t("wellbeing.mode")} className="py-1.5">
        <div className="flex min-h-11 items-center justify-between gap-4 py-2.5">
          <p className="min-w-0 text-sm" id="wellbeing-mode-label">
            {t("wellbeing.modeHelp")}
          </p>
          <Switch
            checked={w.footballOnly}
            disabled={busy}
            onCheckedChange={(v) => void save({ football_only: v })}
            aria-labelledby="wellbeing-mode-label"
            data-testid="wellbeing-mode"
          />
        </div>
      </Group>
      <Group title={t("wellbeing.pause")}>
        {paused ? (
          <p className="text-sm font-medium" data-testid="wellbeing-paused">
            {t("wellbeing.pausedUntil", { date: formatDateTime(w.pausedUntil!) })}
            {w.canLift ? "" : ` ${t("wellbeing.noCut")}`}
          </p>
        ) : (
          <p className="text-sm text-muted-foreground">
            {t("wellbeing.pauseHelp")}
            {w.canLift ? "" : ` ${t("wellbeing.noCutOnce")}`}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          {offered.map((days) => (
            <button
              key={days}
              type="button"
              disabled={busy}
              aria-pressed={asked?.days === days}
              aria-label={t(paused ? "wellbeing.extend" : "wellbeing.start", { count: days })}
              onClick={(e) => {
                from.current = e.currentTarget;
                setAsked({ days, until: new Date(Date.now() + days * DAY_MS).toISOString() });
              }}
              data-testid={`wellbeing-pause-${days}`}
              className={cn(
                buttonVariants({ variant: "secondary" }),
                "min-w-24 flex-1",
                asked?.days === days && "border-primary/60 bg-primary-soft",
              )}
            >
              {t(paused ? "wellbeing.extend" : "wellbeing.days", { count: days })}
            </button>
          ))}
          {paused && w.canLift ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => void save({ pause_days: 0 })}
              data-testid="wellbeing-lift"
              className={buttonVariants({ variant: "secondary" })}
            >
              {t("wellbeing.lift")}
            </button>
          ) : null}
        </div>
        {asked ? (
          <div
            ref={intoView}
            role="group"
            aria-label={t(paused ? "wellbeing.extend" : "wellbeing.start", { count: asked.days })}
            className="scroll-mb-28 space-y-3 rounded-control border border-border bg-elevated/50 p-3 lg:scroll-mb-6"
            data-testid="wellbeing-confirm"
          >
            <p role="status" className="text-sm">
              {t("wellbeing.confirm", { date: formatDateTime(asked.until) })}
              {w.canLift ? "" : ` ${t("wellbeing.noCut")}`}
            </p>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => void save({ pause_days: asked.days })}
                data-testid="wellbeing-confirm-yes"
                className={buttonVariants({ variant: "primary" })}
              >
                {t("wellbeing.confirmYes")}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setAsked(null);
                  from.current?.focus();
                }}
                data-testid="wellbeing-confirm-no"
                className={buttonVariants({ variant: "secondary" })}
              >
                {t("wellbeing.confirmNo")}
              </button>
            </div>
          </div>
        ) : null}
      </Group>
      {error ? (
        <p role="alert" className="text-sm text-negative" data-testid="wellbeing-error">
          {error}
        </p>
      ) : null}
      {/* the signs and where to ask for help: the page of responsible gaming says it, and nobody found it from here */}
      <p className="text-sm text-muted-foreground">
        {t("wellbeing.worry")}{" "}
        <Link
          to="/legal/$doc"
          params={{ doc: RESPONSIBLE }}
          data-testid="wellbeing-responsible"
          className="tap-y relative font-medium text-primary underline-offset-2 hover:underline"
        >
          {t("wellbeing.worryLink")}
        </Link>
      </p>
    </div>
  );
}
