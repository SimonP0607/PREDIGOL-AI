/**
 * The card of «Primeros pasos» (UX-640): one step, what it gives and its button; ./newcomer says which. It sits under the day in Inicio,
 * and at the top of the side column at a desk.
 */
import { Link } from "@tanstack/react-router";
import {
  BarChart3,
  BellRing,
  Loader2,
  Smartphone,
  Star,
  Trophy,
  X,
  type LucideIcon,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { buttonVariants } from "@/components/ui/button";
import { t } from "@/lib/i18n";
import { toast } from "@/lib/toast";
import { cn } from "@/lib/utils";
import { InstallGuide } from "@/product/push/InstallGuide";
import { markLater } from "@/product/push/moments";
import { usePush } from "@/product/push/usePush";
import { dayAndHour } from "@/product/push/words";
import { EditFavorites } from "./EditFavorites";
import {
  keepSteps,
  keptSteps,
  noticesHere,
  STEPS,
  stepsOf,
  type NoticesHere,
  type StepKey,
} from "./newcomer";

/** A match to read from the inside: the reader's own when one of theirs plays. */
export interface Proposed {
  fixture_id: number;
  kickoff_at: string;
  home: { name: string };
  away: { name: string };
}

const ICON: Readonly<Record<StepKey, LucideIcon>> = {
  team: Star,
  notices: BellRing,
  match: BarChart3,
  pool: Trophy,
};
const ACTION = buttonVariants({ variant: "primary", wrap: true });

/** What the card says and offers, from what it is given (a test draws it without a session). */
export function StepCard({
  step,
  at,
  total,
  title,
  body,
  icon: Icon = ICON[step],
  action,
  children,
  onLater,
  onHide,
}: {
  step: StepKey;
  at: number;
  total: number;
  title: string;
  body: string;
  icon?: LucideIcon;
  action: ReactNode;
  children?: ReactNode;
  /** «Ahora no»: out once they have said they want it. */
  onLater?: (() => void) | undefined;
  onHide: () => void;
}) {
  return (
    <section
      aria-labelledby="first-step"
      data-testid="first-steps"
      data-step={step}
      className="card-surface rounded-feature p-4 sm:p-5"
    >
      <div className="flex items-center gap-3">
        <p className="min-w-0 flex-1 text-overline text-gold">
          {t("home.first.label")}
          <span className="text-muted-foreground">
            {" "}
            · {t("home.first.count", { n: at, total })}
          </span>
        </p>
        <button
          type="button"
          onClick={onHide}
          aria-label={t("home.first.hide")}
          data-testid="first-steps-hide"
          className="tap relative -my-1.5 -mr-1.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-muted-foreground hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <X aria-hidden className="h-4 w-4" />
        </button>
      </div>
      <div aria-hidden className="mt-2.5 flex gap-1">
        {Array.from({ length: total }, (_, i) => (
          <span
            key={i}
            className={cn(
              "h-1 flex-1 rounded-full",
              i < at - 1 ? "bg-primary" : i === at - 1 ? "bg-gold" : "bg-border",
            )}
          />
        ))}
      </div>
      <div className="mt-4 flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-field bg-gold/15">
          <Icon aria-hidden className="h-5 w-5 text-gold" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 id="first-step" className="text-title text-balance">
            {title}
          </h2>
          <p className="mt-1 text-sm leading-relaxed text-muted-foreground">{body}</p>
        </div>
      </div>
      {children ? <div className="mt-4">{children}</div> : null}
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
        {action}
        {onLater ? (
          <button
            type="button"
            onClick={onLater}
            data-testid="first-steps-later"
            className="tap-y relative rounded-md px-1.5 text-sm font-medium text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {t("push.offer.later")}
          </button>
        ) : null}
      </div>
    </section>
  );
}

export function FirstSteps({
  teams,
  match,
  choosing,
  onChoosing,
}: {
  /** The teams they follow, by name. */
  teams: readonly string[];
  match: Proposed | null;
  /** They have the sheet open where they look for their team: following the first one does not take it from under their finger. */
  choosing: boolean;
  onChoosing: (open: boolean) => void;
}) {
  const [kept, setKept] = useState(keptSteps);
  const [here, setHere] = useState<NoticesHere>(noticesHere);
  const [busy, setBusy] = useState(false);
  const [guide, setGuide] = useState(false);
  const push = usePush();
  // the owner can have the notices off: then there is nothing to offer
  const notices = push.state && !push.available ? "cannot" : here;
  const {
    now: step,
    at,
    total,
  } = stepsOf({ team: teams.length > 0 && !choosing, notices, match: match !== null, kept });
  if (!step) return null;

  const keep = (steps: readonly StepKey[]) => setKept(keepSteps(steps));
  const frame = { step, at, total, onHide: () => keep(STEPS) };

  if (step === "team")
    return (
      <StepCard
        {...frame}
        title={t("home.first.team.title")}
        body={t("home.first.team.body")}
        action={
          <EditFavorites
            onOpenChange={onChoosing}
            trigger={
              <button type="button" className={ACTION} data-testid="first-steps-go">
                {t("home.first.team.action")}
              </button>
            }
          />
        }
        onLater={() => keep(["team"])}
      />
    );

  if (step === "notices") {
    const later = () => {
      // «Ahora no» here is the same answer as in the card that following a team brings
      markLater();
      keep(["notices"]);
    };
    if (notices === "install")
      return (
        <StepCard
          {...frame}
          icon={Smartphone}
          title={t("home.first.install.title")}
          body={t("home.first.install.body")}
          action={
            guide ? (
              <button
                type="button"
                className={buttonVariants({ variant: "secondary" })}
                onClick={() => keep(["notices"])}
                data-testid="first-steps-go"
              >
                {t("push.offer.understood")}
              </button>
            ) : (
              <button
                type="button"
                className={ACTION}
                onClick={() => setGuide(true)}
                data-testid="first-steps-go"
              >
                {t("home.first.install.action")}
              </button>
            )
          }
          onLater={guide ? undefined : later}
        >
          {guide ? <InstallGuide platform="ios" /> : null}
        </StepCard>
      );
    const turnOn = () => {
      setBusy(true);
      // enable() asks the browser before anything else awaits: the tap's activation is still there
      void push.enable().then((result) => {
        setBusy(false);
        if (result.ok) {
          setHere("on");
          toast.success(t("push.offer.done"));
        } else if (result.reason === "denied") {
          toast(t("push.offer.denied"));
          keep(["notices"]);
        } else if (result.reason !== "dismissed") toast.error(t("push.offer.failed"));
      });
    };
    return (
      <StepCard
        {...frame}
        title={
          teams.length === 1
            ? t("push.offer.follow.title", { team: teams[0]! })
            : t("home.first.notices.titleMany")
        }
        body={t("push.offer.follow.body")}
        action={
          <button
            type="button"
            className={ACTION}
            onClick={turnOn}
            disabled={busy || !push.state}
            data-testid="first-steps-go"
          >
            {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
            {busy ? t("push.offer.busy") : t("push.offer.enable")}
          </button>
        }
        onLater={later}
      />
    );
  }

  if (step === "match" && match)
    return (
      <StepCard
        {...frame}
        title={t("home.first.match.title")}
        body={t("home.first.match.body", {
          home: match.home.name,
          away: match.away.name,
          when: dayAndHour(match.kickoff_at),
        })}
        action={
          <Link
            to="/matches/$fixtureId"
            params={{ fixtureId: String(match.fixture_id) }}
            hash="analysis"
            className={ACTION}
            onClick={() => keep(["match"])}
            data-testid="first-steps-go"
          >
            {t("home.first.match.action")}
          </Link>
        }
        onLater={() => keep(["match"])}
      />
    );

  return (
    <StepCard
      {...frame}
      title={t("home.first.pool.title")}
      body={t("home.first.pool.body")}
      action={
        <Link
          to="/polla"
          className={ACTION}
          onClick={() => keep(["pool"])}
          data-testid="first-steps-go"
        >
          {t("home.first.pool.action")}
        </Link>
      }
      onLater={() => keep(["pool"])}
    />
  );
}
