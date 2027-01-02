/**
 * «¿No te llegan los avisos?» (UX-594; the owner's board, 7): what PrediGol can see - whether this browser lets it, how the last one went,
 * whether there is anything to tell and whether it is an hour in which nothing arrives - and a test that the reader says whether they saw.
 * When they did not, what to look at in their phone, step by step; and a person.
 *
 * NoticesCheckView draws it from what it is given (a test renders it without a browser); NoticesCheck acts.
 */
import { useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Check, Loader2 } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PushCheck, PushSystem } from "@/lib/api/v1/types_push";
import { t } from "@/lib/i18n";
import type { DeviceStatus } from "@/lib/push";
import { wallClock } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ErrorState, errorMessage, SkeletonBlock } from "@/product/shared/States";
import { InstallGuide } from "./InstallGuide";
import { NoticeSheet } from "./NoticeSheet";
import type { PushView } from "./usePush";
import { capital, dayAndHour, onPlaceText, placeOf, placeText, thisSystem } from "./words";

export interface CheckRow {
  key: "permission" | "last" | "teams" | "quiet";
  ok: boolean;
  title: string;
  help: string | null;
}

/** What is right and what is not, in the order a notice needs them. */
export function checkRows(
  check: PushCheck,
  here: DeviceStatus | null,
  system: PushSystem,
  now: number = Date.now(),
): CheckRow[] {
  const place = placeOf(system);
  const rows: CheckRow[] = [
    here === "on"
      ? { key: "permission", ok: true, title: t("push.check.permission"), help: onPlaceText(place) }
      : {
          key: "permission",
          ok: false,
          title: t(`push.profile.status.${here ?? "off"}`, { place: placeText(place) }),
          help: null,
        },
  ];
  if (check.last_at && check.last_title) {
    rows.push({
      key: "last",
      ok: check.last_arrived === true,
      title: t(check.last_arrived ? "push.check.lastOk" : "push.check.lastFailed"),
      help: t("push.check.lastSaid", {
        when: capital(dayAndHour(check.last_at, now)),
        title: check.last_title,
      }),
    });
  } else {
    rows.push({
      key: "last",
      ok: true,
      title: t("push.check.lastNone"),
      help: t("push.check.lastNoneHelp"),
    });
  }
  rows.push(
    check.teams === 0
      ? {
          key: "teams",
          ok: false,
          title: t("push.check.noTeams"),
          help: t("push.check.noTeamsHelp"),
        }
      : {
          key: "teams",
          ok: check.teams_muted === 0,
          title: t("push.check.teams", { count: check.teams }),
          help:
            check.teams_muted === 0
              ? t("push.check.teamsAll")
              : t("push.check.teamsMuted", { count: check.teams_muted }),
        },
  );
  if (check.quiet_now) {
    rows.push({
      key: "quiet",
      ok: false,
      title: t("push.check.quiet"),
      help: t("push.check.quietHelp", {
        from: wallClock(check.quiet_start),
        to: wallClock(check.quiet_end),
      }),
    });
  }
  return rows;
}

const STEPS = ["1", "2", "3"] as const;

/** What to look at where the notices are allowed or not: each system hides it in its own place. */
export function FixSteps({ system }: { system: PushSystem }) {
  const which = system === "ios" || system === "android" ? system : "computer";
  return (
    <div className="space-y-2" data-testid="notices-steps" data-system={which}>
      <p className="text-sm font-medium">
        {t(which === "computer" ? "push.check.lookComputer" : "push.check.look")}
      </p>
      <ol className="space-y-2 text-sm text-muted-foreground">
        {STEPS.map((n) => (
          <li key={n} className="flex items-start gap-2.5">
            <span
              aria-hidden
              className="numeric mt-px flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-elevated text-micro font-bold text-foreground"
            >
              {n}
            </span>
            <span>{t(`push.check.steps.${which}.${n}`)}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

export type TestPhase = "ask" | "sending" | "sent" | "seen" | "unseen";

export function NoticesCheckView({
  rows,
  here,
  system,
  phase,
  failure,
  receives,
  enabling,
  onEnable,
  onTest,
  onSeen,
}: {
  rows: readonly CheckRow[];
  here: DeviceStatus | null;
  system: PushSystem;
  phase: TestPhase;
  failure: string | null;
  /** The account has where to receive: a test can be sent. */
  receives: boolean;
  enabling: boolean;
  onEnable: () => void;
  onTest: () => void;
  onSeen: (seen: boolean) => void;
}) {
  const extra: Partial<Record<CheckRow["key"], ReactNode>> = {
    permission:
      here === "off" ? (
        <button
          type="button"
          onClick={onEnable}
          disabled={enabling}
          data-testid="notices-check-enable"
          className={cn(buttonVariants({ variant: "primary", size: "sm" }), "mt-2")}
        >
          {enabling ? <Loader2 aria-hidden className="animate-spin" /> : null}
          {t("push.profile.enable")}
        </button>
      ) : here === "needs_install" ? (
        <div className="mt-2">
          <InstallGuide platform="ios" />
        </div>
      ) : null,
    teams: rows.some((r) => r.key === "teams" && r.title === t("push.check.noTeams")) ? (
      <Link
        to="/profile/$section"
        params={{ section: "football" }}
        className="tap-y relative mt-1 inline-flex text-sm font-medium text-primary hover:underline"
      >
        {t("push.profile.chooseTeams")}
      </Link>
    ) : null,
  };
  return (
    <div className="space-y-4" data-testid="notices-check">
      <ul className="divide-y divide-border rounded-control border border-border">
        {rows.map((row) => (
          <li
            key={row.key}
            className="flex items-start gap-3 px-3 py-3"
            data-testid={`notices-check-${row.key}`}
            data-ok={row.ok}
          >
            <span
              aria-hidden
              className={cn(
                "mt-px flex h-6 w-6 shrink-0 items-center justify-center rounded-full",
                row.ok ? "bg-primary-soft text-primary" : "bg-warning-soft text-warning",
              )}
            >
              {row.ok ? (
                <Check className="h-3.5 w-3.5" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5" />
              )}
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">{row.title}</p>
              {row.help ? (
                <p className="break-words text-xs text-muted-foreground">{row.help}</p>
              ) : null}
              {extra[row.key]}
            </div>
          </li>
        ))}
      </ul>
      {here === "denied" ? <FixSteps system={system} /> : null}
      {receives ? (
        phase === "ask" || phase === "sending" ? (
          <button
            type="button"
            onClick={onTest}
            disabled={phase === "sending"}
            data-testid="notices-check-test"
            className={cn(buttonVariants({ variant: "primary", block: true }), "min-h-11")}
          >
            {phase === "sending" ? <Loader2 aria-hidden className="animate-spin" /> : null}
            {t("push.check.send")}
          </button>
        ) : (
          <div
            role="status"
            className="space-y-3 rounded-control border border-border p-3"
            data-testid="notices-check-answer"
            data-phase={phase}
          >
            {phase === "sent" ? (
              <>
                <p className="text-sm font-medium">{t("push.check.sent")}</p>
                <div className="grid grid-cols-2 gap-2">
                  {([true, false] as const).map((seen) => (
                    <button
                      key={String(seen)}
                      type="button"
                      onClick={() => onSeen(seen)}
                      data-testid={seen ? "notices-check-yes" : "notices-check-no"}
                      className={cn(
                        buttonVariants({ variant: "secondary", block: true }),
                        "min-h-11",
                      )}
                    >
                      {t(seen ? "push.check.yes" : "push.check.no")}
                    </button>
                  ))}
                </div>
              </>
            ) : phase === "seen" ? (
              <p className="text-sm">{t("push.check.fine")}</p>
            ) : (
              <>
                {here === "denied" ? null : <FixSteps system={system} />}
                <p className="text-sm">
                  {t("push.check.person")}{" "}
                  <Link
                    to="/help"
                    data-testid="notices-check-write"
                    className="tap-y relative inline-flex font-medium text-primary hover:underline"
                  >
                    {t("push.check.write")}
                  </Link>
                </p>
              </>
            )}
          </div>
        )
      ) : null}
      {failure ? (
        <p role="alert" className="text-sm text-negative" data-testid="notices-check-failure">
          {failure}
        </p>
      ) : null}
    </div>
  );
}

function Checking({ push }: { push: PushView }) {
  const query = useQuery(live.pushCheck);
  const [phase, setPhase] = useState<TestPhase>("ask");
  const [enabling, setEnabling] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const here = push.device?.status ?? null;
  const system = thisSystem();
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!query.data || here === null)
    return <SkeletonBlock className="h-52 w-full rounded-control" />;

  function enable() {
    setEnabling(true);
    setFailure(null);
    // the browser's question first, from this tap
    void push.enable().then((result) => {
      setEnabling(false);
      void query.refetch();
      if (!result.ok && result.reason !== "dismissed" && result.reason !== "denied")
        setFailure(t("push.offer.failed"));
    });
  }

  return (
    <NoticesCheckView
      rows={checkRows(query.data, here, system)}
      here={here}
      system={system}
      phase={phase}
      failure={failure}
      receives={push.receives}
      enabling={enabling}
      onEnable={enable}
      onTest={() => {
        setPhase("sending");
        setFailure(null);
        v1.sendTestPush().then(
          () => setPhase("sent"),
          (err: unknown) => {
            setPhase("ask");
            setFailure(errorMessage(err));
          },
        );
      }}
      onSeen={(seen) => setPhase(seen ? "seen" : "unseen")}
    />
  );
}

export function NoticesCheck({
  push,
  open,
  onOpenChange,
}: {
  push: PushView;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <NoticeSheet
        title={t("push.check.title")}
        description={t("push.check.lead")}
        testId="notices-check-sheet"
      >
        {open ? <Checking push={push} /> : null}
      </NoticeSheet>
    </Sheet>
  );
}
