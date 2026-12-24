/**
 * «Solo fútbol» and the voluntary pause (plan PM, PM-14-07; FBI_WELLBEING): two choices of the reader's own, in Perfil > Preferencias.
 * Both end the same way - no price, pick or parlay anywhere - and both are saved on the server (PUT /me/wellbeing), where the calls
 * that are a price are refused for them. A running pause runs to its date and nobody can end it before, so a tap only asks: the date and
 * that it cannot be shortened are read before «Sí, pausar» (FE-011). Nothing is drawn while the owner has not opened the choice.
 */
import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { buttonVariants } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { useWellbeing } from "@/lib/auth/AuthProvider";
import { t } from "@/product/wellbeing/wellbeingText";
import { formatDateTime } from "@/lib/time";
import { cn } from "@/lib/utils";

const PAUSES = [1, 7, 30] as const;
type Days = (typeof PAUSES)[number];
const DAY_MS = 86_400_000;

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
    <div className="space-y-4" data-testid="wellbeing-settings" aria-busy={busy}>
      <p className="text-xs text-muted-foreground">{t("wellbeing.intro")}</p>
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 space-y-1">
          <p className="text-sm font-medium" id="wellbeing-mode-label">
            {t("wellbeing.mode")}
          </p>
          <p className="text-xs text-muted-foreground">{t("wellbeing.modeHelp")}</p>
        </div>
        <Switch
          checked={w.footballOnly}
          disabled={busy}
          onCheckedChange={(v) => void save({ football_only: v })}
          aria-labelledby="wellbeing-mode-label"
          data-testid="wellbeing-mode"
        />
      </div>
      <div className="space-y-2">
        <p className="text-sm font-medium">{t("wellbeing.pause")}</p>
        {paused ? (
          <p className="text-sm" data-testid="wellbeing-paused">
            {t("wellbeing.pausedUntil", { date: formatDateTime(w.pausedUntil!) })}
            {w.canLift ? "" : ` ${t("wellbeing.noCut")}`}
          </p>
        ) : (
          <p className="text-xs text-muted-foreground">{t("wellbeing.pauseHelp")}</p>
        )}
        <div className="flex flex-wrap gap-2">
          {offered.map((days) => (
            <button
              key={days}
              type="button"
              disabled={busy}
              aria-pressed={asked?.days === days}
              onClick={(e) => {
                from.current = e.currentTarget;
                setAsked({ days, until: new Date(Date.now() + days * DAY_MS).toISOString() });
              }}
              data-testid={`wellbeing-pause-${days}`}
              className={cn(
                "inline-flex min-h-11 items-center rounded-md border px-3 py-2 text-sm font-medium hover:bg-elevated disabled:opacity-60",
                asked?.days === days ? "border-primary/60 bg-primary-soft" : "border-border-strong",
              )}
            >
              {t(paused ? "wellbeing.extend" : "wellbeing.start", { count: days })}
            </button>
          ))}
          {paused && w.canLift ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => void save({ pause_days: 0 })}
              data-testid="wellbeing-lift"
              className="inline-flex min-h-11 items-center rounded-md border border-border-strong px-3 py-2 text-sm font-medium hover:bg-elevated disabled:opacity-60"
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
            className="scroll-mb-28 space-y-3 rounded-lg border border-border bg-elevated/50 p-3 lg:scroll-mb-6"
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
      </div>
      {error ? (
        <p role="alert" className="text-sm text-negative" data-testid="wellbeing-error">
          {error}
        </p>
      ) : null}
    </div>
  );
}
