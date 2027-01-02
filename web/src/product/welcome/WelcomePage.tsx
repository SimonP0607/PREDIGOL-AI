/**
 * /welcome (plan UX, A13; sections 19 and 20): the account's welcome, once, right after the consents - then Inicio. Three
 * moments and nothing more:
 *
 *   «Tu fútbol»        the leagues and teams the reader follows, the ones suggested for Colombia already ticked; saving
 *                      makes them the reader's, skipping keeps the suggested ones (labelled as suggested)
 *   «¿Dónde juegas?»   their houses and markets (UX-568), the same chooser as in Perfil: a tap keeps one at once - a new account only,
 *                      while readers may keep them
 *   «Qué es PrediGol»  three sentences, the way to «Cómo le va a PrediGol» when it is open, and the optional tour
 *                      - a new account only: an account from before A13 sees the favourites alone. Until when the free days go is said
 *                      here (UX-631): whoever opens an account alone gets one e-mail, the link, and no other that tells it
 *
 * Every step can be skipped; the welcome is recorded as done either way (POST /me/onboarding) and never shown again.
 * FBI_ONBOARDING=0 sends every account straight to Inicio (the server says no welcome is owed). The product's analytics
 * count it: onboarding_started, onboarding_step_skipped, onboarding_completed {skipped} and each favourite added or removed.
 */
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useRouterState } from "@tanstack/react-router";
import { BadgeCheck, BarChart3, BookOpen, Compass, Crown, Loader2 } from "lucide-react";
import { BrandLogo } from "@/components/brand/Brand";
import { Disclaimer } from "@/components/system/Disclaimer";
import { LanguageSwitch } from "@/components/layout/HeaderControls";
import { useAuth } from "@/lib/auth/AuthProvider";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { WelcomeStep } from "@/lib/api/v1/types_favorites";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { track } from "@/lib/track";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/product/shared/States";
import { trackChanges } from "@/product/favorites/analytics";
import { FavoritesPicker } from "@/product/favorites/FavoritesPicker";
import {
  beforeOf,
  bodyOf,
  changes,
  choiceOf,
  limitsOf,
  type Choice,
} from "@/product/favorites/model";
import { useOnboardingState, welcomeSteps } from "@/product/favorites/onboarding";
import { HOW_PATH } from "@/product/help/howItWorks";
import { useGuides } from "@/product/guides/context";
import { HousesPanel } from "@/product/houses/HousesPanel";
import { trialUntil } from "@/product/membership/membership";
import { afterWelcome, welcomeExit } from "./next";

const PRIMARY = buttonVariants({ variant: "primary", size: "lg" });
const SECONDARY = buttonVariants({ variant: "secondary", size: "lg", wrap: true });
/** The sheet's foot (A09): the one action stays in reach on a phone while the lists scroll under it. */
const FOOT =
  "sticky bottom-0 z-10 -mx-4 flex flex-col gap-2 border-t border-border bg-background/95 px-4 pb-[calc(0.75rem+env(safe-area-inset-bottom))] pt-3 backdrop-blur sm:static sm:mx-0 sm:flex-row sm:items-center sm:border-0 sm:bg-transparent sm:p-0 sm:backdrop-blur-none";

function Football({
  last,
  older,
  onDone,
  onBusy,
}: {
  last: boolean;
  older: boolean;
  onDone: () => void;
  /** Saving: «Saltar», at the top of the page, waits with it. */
  onBusy: (busy: boolean) => void;
}) {
  const qc = useQueryClient();
  const favorites = useQuery(live.favorites);
  const [choice, setChoice] = useState<Choice | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState(false);
  useEffect(() => onBusy(busy), [busy, onBusy]);
  useEffect(() => {
    if (favorites.data && choice === null) setChoice(choiceOf(favorites.data));
  }, [favorites.data, choice]);

  async function save() {
    if (!choice || !favorites.data || busy) return;
    setBusy(true);
    setFailure(false);
    try {
      const saved = await v1.saveFavorites(bodyOf(choice));
      const { added, removed } = changes(beforeOf(favorites.data), choiceOf(saved));
      trackChanges({ added, removed });
      qc.setQueryData(live.favorites.queryKey, saved);
      void qc.invalidateQueries({ queryKey: ["v1", "today"] });
      void qc.invalidateQueries({ queryKey: ["me", "personal"] });
      onDone();
    } catch {
      setFailure(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1 className="text-display text-balance">{t("onboarding.welcome.football.title")}</h1>
      <p className="text-[0.9375rem] leading-relaxed text-muted-foreground">
        {t(older ? "onboarding.welcome.football.introOlder" : "onboarding.welcome.football.intro")}
      </p>
      {favorites.isError ? (
        <ErrorState error={favorites.error} onRetry={() => void favorites.refetch()} />
      ) : choice === null ? (
        <p aria-busy="true" className="flex items-center gap-2 text-sm text-muted-foreground">
          <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
          {t("onboarding.picker.loading")}
        </p>
      ) : (
        <FavoritesPicker choice={choice} limits={limitsOf(favorites.data)} onChange={setChoice} />
      )}
      {failure ? (
        <p role="alert" className="text-sm text-negative" data-testid="welcome-error">
          {t("onboarding.welcome.failed")}
        </p>
      ) : null}
      <div className={FOOT}>
        <button
          type="button"
          onClick={() => void save()}
          disabled={!choice || busy}
          data-testid="welcome-save"
          className={PRIMARY}
        >
          {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
          {t(last ? "onboarding.welcome.football.saveLast" : "onboarding.welcome.football.save")}
        </button>
      </div>
      <p className="text-caption text-muted-foreground">
        {t("onboarding.welcome.football.skipHelp")}
      </p>
    </>
  );
}

/** Their houses and markets: the section of Perfil as it is, a tap keeps one at once, and the way on. */
function Houses({ last, busy, onDone }: { last: boolean; busy: boolean; onDone: () => void }) {
  return (
    <>
      <h1 className="text-display text-balance">{t("onboarding.welcome.houses.title")}</h1>
      <p className="text-[0.9375rem] leading-relaxed text-muted-foreground">
        {t("onboarding.welcome.houses.intro")}
      </p>
      <HousesPanel />
      <div className={FOOT}>
        <button
          type="button"
          onClick={onDone}
          disabled={busy}
          data-testid="welcome-houses-done"
          className={PRIMARY}
        >
          {t(last ? "onboarding.welcome.houses.enter" : "onboarding.welcome.houses.next")}
        </button>
      </div>
    </>
  );
}

function About({
  trial,
  transparency,
  busy,
  onEnter,
  onTransparency,
  onHow,
  onTour,
}: {
  /** The day the reader's free days end; null for who has none. */
  trial: string | null;
  transparency: boolean;
  busy: boolean;
  onEnter: () => void;
  onTransparency: () => void;
  onHow: () => void;
  /** Absent when the account is shown no guide (FBI_GUIDES=0): the button is not offered. */
  onTour?: (() => void) | undefined;
}) {
  return (
    <>
      <h1 className="text-display text-balance">{t("onboarding.welcome.about.title")}</h1>
      <p className="text-[0.9375rem] leading-relaxed text-muted-foreground">
        {t("onboarding.welcome.about.lead")}
      </p>
      <ul className="space-y-3" data-testid="welcome-about">
        {(
          [
            ["analysis", BarChart3],
            ["picks", Crown],
            ["transparency", BadgeCheck],
          ] as const
        ).map(([k, Icon]) => (
          <li
            key={k}
            className="flex items-start gap-3 rounded-feature border border-border bg-card p-4"
          >
            <span
              aria-hidden
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-control bg-gold/10 text-gold"
            >
              <Icon className="h-5 w-5" />
            </span>
            <span className="min-w-0 space-y-1 text-[0.9375rem] leading-relaxed">
              <span className="block font-semibold">{t(`onboarding.welcome.about.${k}Title`)}</span>
              <span className="block text-muted-foreground">
                {t(`onboarding.welcome.about.${k}`)}
              </span>
              {k === "transparency" && transparency ? (
                <>
                  {" "}
                  <button
                    type="button"
                    data-testid="welcome-transparency"
                    disabled={busy}
                    className="tap-y relative inline-flex items-center gap-1 font-medium text-primary hover:underline"
                    onClick={onTransparency}
                  >
                    <BarChart3 aria-hidden className="h-3.5 w-3.5" />
                    {t("onboarding.welcome.about.transparencyLink")}
                  </button>
                </>
              ) : null}
            </span>
          </li>
        ))}
      </ul>
      <p>
        <button
          type="button"
          data-testid="welcome-how"
          disabled={busy}
          className="tap-y relative inline-flex items-center gap-1 text-[0.9375rem] font-medium text-primary hover:underline"
          onClick={onHow}
        >
          <BookOpen aria-hidden className="h-3.5 w-3.5" />
          {t("onboarding.welcome.about.howItWorks")}
        </button>
      </p>
      {trial ? (
        <p
          className="text-[0.9375rem] leading-relaxed text-foreground-soft"
          data-testid="welcome-trial"
        >
          {t("onboarding.welcome.about.trial", { date: trial })}
        </p>
      ) : null}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <button
          type="button"
          onClick={onEnter}
          disabled={busy}
          data-testid="welcome-enter"
          className={PRIMARY}
        >
          {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
          {t("onboarding.welcome.about.enter")}
        </button>
        {onTour ? (
          <button
            type="button"
            onClick={onTour}
            disabled={busy}
            data-testid="welcome-tour"
            className={SECONDARY}
          >
            <Compass aria-hidden className="text-gold" />
            {t("onboarding.welcome.about.tour")}
          </button>
        ) : null}
      </div>
    </>
  );
}

export function WelcomePage() {
  const auth = useAuth();
  const navigate = useNavigate();
  const { request, decline } = useGuides();
  const record = useOnboardingState();
  const searchStr = useRouterState({ select: (s) => s.location.searchStr });
  // the account owes no step once the welcome is done: the page that is leaving stays as it was, not back at its first step (UX-636)
  const [kept, setKept] = useState<readonly WelcomeStep[] | null>(null);
  const steps = kept ?? welcomeSteps(auth.user);
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<unknown>(null);
  // where to go once the account itself says the welcome is done (UX-081): not at the API's answer, a moment before the gate knows
  const [leaving, setLeaving] = useState<string | null>(null);
  const skipped = useRef(0);
  const started = useRef(false);
  const finishing = useRef(false);
  /** The short tour was asked for: Inicio opens with its first step. */
  const touring = useRef(false);
  const due = Boolean(auth.user?.welcome_due);
  useEffect(() => {
    if (!due) return;
    if (started.current) return;
    started.current = true;
    track("onboarding_started", {});
  }, [due]);
  // Nothing owed (done already, the owner's account, or FBI_ONBOARDING=0): Inicio - unless this page is finishing it.
  useEffect(() => {
    if (!due && !finishing.current) void navigate({ to: "/home", replace: true });
  }, [due, navigate]);
  // The welcome was recorded as done: leave it once the account the gate reads agrees (same render), never before.
  const exit = welcomeExit(due, leaving);
  useEffect(() => {
    if (exit === null) return;
    // the tour waits for the account as the rest do: asked for at the API's answer, the gate sent the reader back here (UX-636)
    if (touring.current) {
      touring.current = false;
      request("general", 1, { replace: true });
    } else void navigate({ to: exit as never, replace: true });
  }, [exit, navigate, request]);

  // each step starts at its top, and a screen reader goes on from there: the button that led to it is gone
  const body = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (index === 0) return;
    window.scrollTo({ top: 0 });
    body.current?.focus({ preventScroll: true });
  }, [index]);

  const step: WelcomeStep = steps[index] ?? "football";
  const name = (auth.user?.display_name ?? "").trim().split(/\s+/)[0] ?? "";
  const last = index >= steps.length - 1;
  // the last step offers the short tour, unless the account is shown no guide (FBI_GUIDES=0) or comes to renew
  const offersTour =
    step === "about" && auth.user?.guides_on !== false && !auth.user?.membership?.limited;

  async function finish(then: "next" | "tour" | "transparency" | "how") {
    setBusy(true);
    setFailure(null);
    setKept(steps);
    finishing.current = true;
    try {
      const state = await v1.completeOnboarding();
      track("onboarding_completed", { skipped: skipped.current });
      record(state);
      touring.current = then === "tour";
      // they went in without it: Inicio does not ask the same again, over their first page (UX-644)
      if (offersTour && then !== "tour") decline("general");
      setLeaving(
        then === "transparency"
          ? "/transparency"
          : then === "how"
            ? HOW_PATH
            : then === "tour"
              ? "/home"
              : afterWelcome(searchStr),
      );
    } catch (err) {
      finishing.current = false;
      setKept(null);
      setFailure(err);
      setBusy(false);
    }
  }

  function advance() {
    if (last) void finish("next");
    else setIndex((i) => i + 1);
  }

  function skip(name: WelcomeStep) {
    skipped.current += 1;
    track("onboarding_step_skipped", { step: name });
    advance();
  }

  return (
    <div
      className="pitch-glow relative min-h-screen bg-background"
      data-testid="welcome"
      data-step={step}
    >
      <span aria-hidden className="welcome-sweep" data-testid="welcome-sweep" />
      <header className="safe-top border-b border-border">
        <div className="px-safe mx-auto flex h-14 max-w-3xl items-center gap-3">
          <BrandLogo size={30} tagline={t("common.tagline")} />
          <LanguageSwitch className="ml-auto" />
          {step !== "about" ? (
            <button
              type="button"
              onClick={() => skip(step)}
              disabled={saving || busy}
              data-testid="welcome-skip"
              className={buttonVariants({ variant: "text", size: "sm" })}
            >
              {t("onboarding.welcome.football.skip")}
            </button>
          ) : null}
        </div>
      </header>
      <main className="px-safe mx-auto w-full max-w-3xl py-6">
        <div
          ref={body}
          tabIndex={-1}
          className={cn(
            "space-y-4 focus:outline-none",
            step === "about" && "card-surface rounded-feature p-5 shadow-xl",
          )}
        >
          {steps.length > 1 ? (
            <div
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={steps.length}
              aria-valuenow={index + 1}
              aria-label={t("onboarding.welcome.step", { n: index + 1, total: steps.length })}
              data-testid="welcome-bar"
              className="h-1 w-full overflow-hidden rounded-full bg-elevated"
            >
              <span
                className="block h-full rounded-full bg-primary transition-[width] duration-300"
                style={{ width: `${((index + 1) / steps.length) * 100}%` }}
              />
            </div>
          ) : null}
          {name || steps.length > 1 ? (
            // the step at the other end, under the bar it counts: after a long name it was cut (UX-515)
            <p
              className="flex flex-wrap justify-between gap-x-4 text-overline text-gold"
              data-testid="welcome-overline"
            >
              {name ? (
                <span className="min-w-0 break-words">
                  {t("onboarding.welcome.greeting", { name })}
                </span>
              ) : null}
              {steps.length > 1 ? (
                <span className="whitespace-nowrap" data-testid="welcome-progress">
                  {t("onboarding.welcome.step", { n: index + 1, total: steps.length })}
                </span>
              ) : null}
            </p>
          ) : null}
          {step === "football" ? (
            <Football
              last={last}
              older={!steps.includes("about")}
              onDone={advance}
              onBusy={setSaving}
            />
          ) : step === "houses" ? (
            <Houses last={last} busy={busy} onDone={advance} />
          ) : (
            <About
              trial={trialUntil(auth.user?.membership)}
              transparency={Boolean(auth.user?.transparency)}
              busy={busy}
              onEnter={() => void finish("next")}
              onTransparency={() => void finish("transparency")}
              onHow={() => void finish("how")}
              onTour={offersTour ? () => void finish("tour") : undefined}
            />
          )}
          {failure ? <ErrorState error={failure} onRetry={() => void finish("next")} /> : null}
        </div>
      </main>
      <footer className="px-safe mx-auto max-w-3xl pb-[calc(2rem+env(safe-area-inset-bottom))] text-center text-caption text-subtle-foreground">
        <Disclaimer />
      </footer>
    </div>
  );
}
