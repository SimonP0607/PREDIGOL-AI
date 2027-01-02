/**
 * The bell of a match (plan UX, B7 and section 34; UX-594; the owner's board, 4): «Avisos de este partido». In the header of a match that starts
 * within 7 days or is being played, only while the owner made notices available: a tap opens a sheet with how long before to be reminded, its
 * goals and its end, its start and half-time - or nothing at all of it, for who will watch it later. Of the three places that decide
 * (the profile, a team, a match) this is the closest: it wins.
 *
 * What the reader gets already for following one of the teams is said and shown as it is: it is not chosen twice, and the way not to have it
 * here is to silence the match. What is asked for here reaches the account's devices at any hour, the quiet ones too. When the account
 * has none that receives, the sheet turns them on here first (the browser's question comes from that tap); an iPhone in Safari is shown how to
 * install PrediGol and a blocked browser is told so, with nothing to choose until then (UX-517).
 *
 * MatchBellForm draws it from what it is given (a test renders it without a browser); MatchBell acts.
 */
import { useId, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, BellRing } from "lucide-react";
import { toast } from "@/lib/toast";
import { buttonVariants } from "@/components/ui/button";
import { Sheet, SheetTrigger } from "@/components/ui/sheet";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { AlertMinutes, MatchAlert, MatchAlertIn, TeamTopic } from "@/lib/api/v1/types_push";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import { SwitchRow } from "@/product/profile/SwitchRow";
import { bellOffered } from "./moments";
import { DeviceNote, NoticeSheet, SaveButton, SheetNote } from "./NoticeSheet";
import { followedSide, topicsText, type Followed } from "./topics";
import { useNoticeSave } from "./useNoticeSave";
import { usePush, type PushView } from "./usePush";
import { dayAndHour } from "./words";

const MINUTES: ReadonlyArray<AlertMinutes | null> = [null, 15, 30, 60];
const NOTHING: MatchAlertIn = { minutes_before: null, goals: false, more: false, muted: false };

export interface BellMatch {
  fixtureId: number;
  kickoffAt: string;
  home: { id: number; name: string };
  away: { id: number; name: string };
  /** In play: nothing is left to be told before it starts. */
  playing: boolean;
}

const has = (followed: Followed | null, ...topics: TeamTopic[]) =>
  followed !== null && topics.every((topic) => followed.topics.includes(topic));

/** Whether the reader asked for something of this match with its bell. Once it starts, what is left of it is what happens in it. */
export function bellOn(alert: MatchAlert | undefined, playing: boolean): boolean {
  if (!alert || alert.muted) return false;
  return alert.goals || alert.more || (!playing && alert.minutes_before !== null);
}

export function MatchBellForm({
  value,
  playing,
  followed,
  busy,
  onChange,
  onMute,
}: {
  value: MatchAlertIn;
  playing: boolean;
  /** The team of theirs that plays it, and what they hear of it. */
  followed: Followed | null;
  busy: boolean;
  onChange: (value: MatchAlertIn) => void;
  onMute: () => void;
}) {
  const group = useId();
  const goalsHeld = has(followed, "goals", "end");
  const moreHeld = has(followed, "start", "half");
  return (
    <>
      {playing ? null : (
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium">{t("push.bell.before")}</legend>
          <div className="grid grid-cols-4 gap-2">
            {MINUTES.map((m) => {
              const on = value.minutes_before === m;
              return (
                <label
                  key={m ?? 0}
                  className={cn(
                    "relative flex min-h-11 cursor-pointer items-center justify-center rounded-lg border px-1 text-center text-sm font-medium transition-colors focus-within:ring-2 focus-within:ring-ring",
                    on
                      ? "border-primary/60 bg-primary/12 text-primary"
                      : "border-border-strong hover:bg-elevated",
                  )}
                  data-testid={`match-bell-${m ?? 0}`}
                >
                  <input
                    type="radio"
                    name={group}
                    value={m ?? 0}
                    checked={on}
                    onChange={() => onChange({ ...value, minutes_before: m })}
                    className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
                  />
                  {t(`push.bell.choice.${m ?? 0}`)}
                </label>
              );
            })}
          </div>
        </fieldset>
      )}
      <div className="divide-y divide-border border-y border-border">
        <SwitchRow
          on={goalsHeld || value.goals}
          disabled={goalsHeld}
          onToggle={() => onChange({ ...value, goals: !value.goals })}
          title={t("push.bell.goals")}
          help={
            goalsHeld
              ? t("push.bell.goalsHave", { team: followed!.name })
              : t("push.bell.goalsHelp")
          }
          testId="match-bell-goals"
        />
        {playing ? null : (
          <SwitchRow
            on={moreHeld || value.more}
            disabled={moreHeld}
            onToggle={() => onChange({ ...value, more: !value.more })}
            title={t("push.bell.more")}
            help={moreHeld ? t("push.bell.moreHave", { team: followed!.name }) : undefined}
            testId="match-bell-more"
          />
        )}
      </div>
      <div className="space-y-1.5">
        <button
          type="button"
          onClick={onMute}
          disabled={busy}
          data-testid="match-bell-mute"
          className={cn(buttonVariants({ variant: "secondary", block: true }), "min-h-11")}
        >
          <BellOff aria-hidden />
          {t("push.bell.mute")}
        </button>
        <p className="text-caption text-muted-foreground">{t("push.bell.muteHelp")}</p>
      </div>
    </>
  );
}

function Editing({
  match,
  now,
  push,
  followed,
  onDone,
}: {
  match: BellMatch;
  now: MatchAlert | undefined;
  push: PushView;
  followed: Followed | null;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const saving = useNoticeSave(push);
  const { playing } = match;
  const rung = bellOn(now, playing);
  const [value, setValue] = useState<MatchAlertIn>(() =>
    now && rung
      ? {
          minutes_before: playing ? null : now.minutes_before,
          goals: now.goals,
          more: now.more,
          muted: false,
        }
      : // the first time: what most ask for, and nothing they have already
        { ...NOTHING, minutes_before: playing ? null : 30, goals: !has(followed, "goals", "end") },
  );
  const asks = value.minutes_before !== null || value.goals || value.more;
  // being played, by a team that tells them its goals already: silencing it is all there is to do
  const chooses = !(playing && has(followed, "goals", "end"));

  async function send(next: MatchAlertIn | null, said: string) {
    const { fixtureId } = match;
    let saved: MatchAlert;
    if (next === null) {
      await v1.clearMatchAlert(fixtureId);
      saved = {
        ...NOTHING,
        fixture_id: fixtureId,
        on: false,
        kickoff_at: now?.kickoff_at ?? match.kickoffAt,
      };
    } else {
      saved = await v1.setMatchAlert(fixtureId, next);
    }
    qc.setQueryData(live.matchAlert(fixtureId).queryKey, saved);
    void qc.invalidateQueries({ queryKey: live.meToday.queryKey }); // Home's «Tus avisos» lists the bells
    track(saved.on ? "notification_enabled" : "notification_disabled", {
      channel: "push",
      category: "reminder",
    });
    toast(t(said));
    onDone();
  }

  const muted = now?.muted === true;
  const description = followed
    ? t("push.bell.following", { team: followed.name, topics: topicsText(followed.topics) })
    : playing
      ? t("push.bell.playing", { home: match.home.name, away: match.away.name })
      : t("push.bell.description", {
          home: match.home.name,
          away: match.away.name,
          when: dayAndHour(match.kickoffAt),
        });
  return (
    <NoticeSheet
      title={t(muted ? "push.bell.muted" : "push.bell.title")}
      description={muted ? t("push.bell.mutedHelp") : description}
      testId="match-bell-sheet"
      footer={
        muted ? (
          <button
            type="button"
            onClick={() => void saving.run(() => send(null, "push.bell.back"))}
            disabled={saving.busy}
            data-testid="match-bell-unmute"
            className={cn(buttonVariants({ variant: "primary", block: true }), "min-h-11")}
          >
            <Bell aria-hidden />
            {t("push.bell.unmute")}
          </button>
        ) : saving.cannot || !chooses ? null : (
          <SaveButton
            saving={saving}
            onClick={() =>
              asks
                ? saving.save(() => send(value, "push.bell.saved"))
                : void saving.run(() => send(null, "push.bell.removed"))
            }
            // nothing asked for and nothing to take back: there is nothing to save
            disabled={!asks && !rung}
            testId="match-bell-save"
            label={t("push.bell.save")}
          />
        )
      }
    >
      {muted ? null : saving.cannot ? (
        <DeviceNote saving={saving} testId="match-bell-blocked" />
      ) : (
        <>
          <MatchBellForm
            value={value}
            playing={playing}
            followed={followed}
            busy={saving.busy}
            onChange={setValue}
            onMute={() =>
              void saving.run(() => send({ ...NOTHING, muted: true }, "push.bell.silenced"))
            }
          />
          {chooses ? (
            <>
              <DeviceNote saving={saving} testId="match-bell-device" />
              <p className="text-caption text-muted-foreground">{t("push.bell.night")}</p>
            </>
          ) : null}
        </>
      )}
      <SheetNote text={saving.note} testId="match-bell-note" />
    </NoticeSheet>
  );
}

export function MatchBell({ match }: { match: BellMatch }) {
  const auth = useAuth();
  const signedIn = auth.status === "signed-in" && (auth.user?.consents_due ?? []).length === 0;
  const push = usePush(signedIn);
  const soon = match.playing || bellOffered(match.kickoffAt);
  const alert = useQuery({ ...live.matchAlert(match.fixtureId), enabled: push.available && soon });
  const [open, setOpen] = useState(false);
  if (!signedIn || !push.available || !soon) return null;

  const muted = alert.data?.muted === true;
  const on = bellOn(alert.data, match.playing);
  const label = t(muted ? "push.bell.labelMuted" : on ? "push.bell.labelOn" : "push.bell.label");
  const Icon = muted ? BellOff : on ? BellRing : Bell;
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <button
          type="button"
          aria-label={label}
          title={label}
          data-testid="match-bell"
          data-on={on ? "1" : "0"}
          data-muted={muted ? "1" : "0"}
          className={cn(
            "tap relative inline-flex h-8 w-8 items-center justify-center rounded-full border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
            on
              ? "border-gold/60 bg-gold-soft text-gold-strong"
              : "border-border-strong bg-card text-muted-foreground hover:text-foreground",
          )}
        >
          <Icon aria-hidden className="h-4 w-4" />
        </button>
      </SheetTrigger>
      {open ? (
        <Editing
          match={match}
          now={alert.data}
          push={push}
          followed={followedSide(push.state, [match.home, match.away])}
          onDone={() => setOpen(false)}
        />
      ) : null}
    </Sheet>
  );
}
