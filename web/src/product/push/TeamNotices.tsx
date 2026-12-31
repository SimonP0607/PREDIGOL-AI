/**
 * «Avisos de Junior» (UX-594; the owner's board, 3): of one team, the same as in the profile, what the reader chooses for it - more for
 * theirs, less for the others - or nothing. It opens from the team's page, from the bell beside it in «Equipos y ligas» and from the list
 * of the profile's «Tus equipos» (`TeamsNotices`).
 *
 * TeamNoticesForm draws it from what it is given (a test renders it without a browser); TeamNoticesSheet acts.
 */
import { useId, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, BellRing, ChevronRight } from "lucide-react";
import { toast } from "@/lib/toast";
import { TeamLogo } from "@/components/football/Logos";
import { Sheet } from "@/components/ui/sheet";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { PushState, PushTeam, TeamMode, TeamTopic } from "@/lib/api/v1/types_push";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { SwitchRow } from "@/product/profile/SwitchRow";
import { DeviceNote, NoticeSheet, SaveButton, SheetNote } from "./NoticeSheet";
import { teamOf, TOPICS, topicsText } from "./topics";
import { useNoticeSave } from "./useNoticeSave";
import { usePush, type PushView } from "./usePush";
import { capital } from "./words";

export interface NoticeTeam {
  id: number;
  name: string;
  logo_url: string | null;
}

/** One of three: the whole card answers the finger. */
function Choice({
  name,
  mode,
  chosen,
  onChoose,
  title,
  help,
}: {
  name: string;
  mode: TeamMode;
  chosen: boolean;
  onChoose: (mode: TeamMode) => void;
  title: string;
  help?: string | undefined;
}) {
  return (
    <label
      data-testid={`team-notices-${mode}`}
      className={cn(
        "relative flex min-h-12 cursor-pointer items-center gap-3 rounded-control border px-3 py-2.5 transition-colors focus-within:ring-2 focus-within:ring-ring",
        chosen ? "border-primary/60 bg-primary-soft/40" : "border-border hover:bg-elevated",
      )}
    >
      <input
        type="radio"
        name={name}
        value={mode}
        checked={chosen}
        onChange={() => onChoose(mode)}
        className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
      />
      <span
        aria-hidden
        className={cn(
          "flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2",
          chosen ? "border-primary" : "border-border-strong",
        )}
      >
        {chosen ? <span className="h-2.5 w-2.5 rounded-full bg-primary" /> : null}
      </span>
      <span className="min-w-0">
        <span className="block text-sm font-medium">{title}</span>
        {help ? <span className="block text-xs text-muted-foreground">{help}</span> : null}
      </span>
    </label>
  );
}

export function TeamNoticesForm({
  team,
  level,
  mode,
  topics,
  onMode,
  onTopic,
}: {
  team: string;
  /** What the profile says: under «Como en mi perfil». */
  level: PushState["level"];
  mode: TeamMode;
  topics: ReadonlySet<TeamTopic>;
  onMode: (mode: TeamMode) => void;
  onTopic: (topic: TeamTopic) => void;
}) {
  const name = useId();
  const choice = (value: TeamMode, title: string, help?: string) => (
    <Choice
      name={name}
      mode={value}
      chosen={mode === value}
      onChoose={onMode}
      title={title}
      help={help}
    />
  );
  return (
    <fieldset className="space-y-2">
      <legend className="sr-only">{t("push.team.title", { team })}</legend>
      {choice("profile", t("push.team.profile"), t(`push.profile.level.${level}`))}
      {choice("own", t("push.team.own", { team }))}
      {mode === "own" ? (
        <ul className="divide-y divide-border px-1" data-testid="team-notices-topics">
          {TOPICS.map((topic) => (
            <li key={topic}>
              <SwitchRow
                on={topics.has(topic)}
                onToggle={() => onTopic(topic)}
                title={t(`push.topic.${topic}.row`)}
                testId={`team-notices-topic-${topic}`}
              />
            </li>
          ))}
        </ul>
      ) : null}
      {choice("none", t("push.team.none", { team }), t("push.team.noneHelp"))}
    </fieldset>
  );
}

function Editing({
  team,
  state,
  now,
  push,
  onDone,
}: {
  team: NoticeTeam;
  state: PushState;
  now: PushTeam;
  push: PushView;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const saving = useNoticeSave(push);
  const [mode, setMode] = useState<TeamMode>(now.mode);
  // «Elijo para Junior» starts from what they get of it; with nothing, from what the profile gives of a team
  const [topics, setTopics] = useState<ReadonlySet<TeamTopic>>(
    () =>
      new Set(
        now.topics.length > 0 ? now.topics : TOPICS.filter((topic) => state.categories[topic]),
      ),
  );
  const nothing = mode === "own" && topics.size === 0;

  async function send() {
    const chosen = TOPICS.filter((topic) => topics.has(topic));
    const saved = await v1.updatePushTeam(
      team.id,
      nothing ? "none" : mode,
      mode === "own" ? chosen : [],
    );
    qc.setQueryData<PushState>(
      live.push.queryKey,
      (was) => was && { ...was, teams: was.teams.map((x) => (x.team_id === team.id ? saved : x)) },
    );
    void qc.invalidateQueries({ queryKey: live.favorites.queryKey });
    toast(t("push.team.saved"));
    onDone();
  }

  return (
    <NoticeSheet
      title={t("push.team.title", { team: team.name })}
      description={t("push.team.listHelp")}
      testId="team-notices-sheet"
      footer={
        <SaveButton
          saving={saving}
          onClick={() => saving.save(send)}
          testId="team-notices-save"
          label={t("push.team.save")}
        />
      }
    >
      <TeamNoticesForm
        team={team.name}
        level={state.level}
        mode={mode}
        topics={topics}
        onMode={setMode}
        onTopic={(topic) =>
          setTopics((was) => {
            const next = new Set(was);
            if (!next.delete(topic)) next.add(topic);
            return next;
          })
        }
      />
      <DeviceNote saving={saving} testId="team-notices-device" />
      <SheetNote text={saving.note} testId="team-notices-note" />
    </NoticeSheet>
  );
}

export function TeamNoticesSheet({
  team,
  push,
  open,
  onOpenChange,
}: {
  team: NoticeTeam;
  push: PushView;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const now = teamOf(push.state, team.id);
  if (!push.state || !now) return null;
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      {open ? (
        <Editing
          team={team}
          state={push.state}
          now={now}
          push={push}
          onDone={() => onOpenChange(false)}
        />
      ) : null}
    </Sheet>
  );
}

/** The bell beside a team the reader follows: lit while something of it is told. Nothing is drawn while there are no notices to choose. */
export function TeamBell({
  team,
  wide = false,
  className,
}: {
  team: NoticeTeam;
  /** On the team's page, with the size of the button beside it. */
  wide?: boolean;
  className?: string | undefined;
}) {
  const push = usePush();
  const [open, setOpen] = useState(false);
  const mine = teamOf(push.state, team.id);
  if (!push.available || !mine) return null;
  const on = mine.mode !== "none";
  const Icon = !on ? BellOff : mine.mode === "own" ? BellRing : Bell;
  const label = t(on ? "push.team.bellOn" : "push.team.bellOff", { team: team.name });
  return (
    <>
      <button
        type="button"
        aria-label={label}
        title={label}
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
        data-testid="team-bell"
        data-team={team.id}
        data-mode={mine.mode}
        className={cn(
          "flex h-11 w-11 shrink-0 items-center justify-center transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          wide
            ? "rounded-xl border border-border-strong bg-card hover:bg-elevated"
            : "rounded-field",
          on ? "text-primary" : "text-subtle-foreground",
          className,
        )}
      >
        <Icon aria-hidden className="h-5 w-5" />
      </button>
      <TeamNoticesSheet team={team} push={push} open={open} onOpenChange={setOpen} />
    </>
  );
}

/** What is told of a team, in a line: «Como en tu perfil», «Los goles y el resultado», «Sin avisos». */
export function teamLine(team: PushTeam): string {
  if (team.mode === "none") return t("push.team.nothing");
  return team.mode === "profile" ? t("push.team.asProfile") : capital(topicsText(team.topics));
}

/** The reader's teams, each with what is told of it: a tap opens its own sheet, in this one's place. */
export function TeamsNotices({
  teams,
  push,
  trigger,
}: {
  teams: readonly NoticeTeam[];
  push: PushView;
  trigger: (open: () => void) => ReactNode;
}) {
  const [list, setList] = useState(false);
  const [chosen, setChosen] = useState<NoticeTeam | null>(null);
  const known = teams.flatMap((team) => {
    const mine = teamOf(push.state, team.id);
    return mine ? [{ team, mine }] : [];
  });
  if (known.length === 0) return null;
  return (
    <>
      {trigger(() => (known.length === 1 ? setChosen(known[0]!.team) : setList(true)))}
      <Sheet open={list} onOpenChange={setList}>
        <NoticeSheet
          title={t("push.team.list")}
          description={t("push.team.listHelp")}
          testId="teams-notices"
        >
          <ul className="divide-y divide-border rounded-control border border-border">
            {known.map(({ team, mine }) => (
              <li key={team.id}>
                <button
                  type="button"
                  onClick={() => {
                    setList(false);
                    setChosen(team);
                  }}
                  data-testid="teams-notices-team"
                  data-team={team.id}
                  data-mode={mine.mode}
                  className="flex min-h-14 w-full items-center gap-3 px-3 py-2 text-left transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                >
                  <span aria-hidden className="contents">
                    <TeamLogo src={team.logo_url} name={team.name} size={24} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block break-words text-sm font-medium">{team.name}</span>
                    <span className="block text-xs text-muted-foreground">{teamLine(mine)}</span>
                  </span>
                  <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
                </button>
              </li>
            ))}
          </ul>
        </NoticeSheet>
      </Sheet>
      {chosen ? (
        <TeamNoticesSheet
          team={chosen}
          push={push}
          open
          onOpenChange={(open) => (open ? undefined : setChosen(null))}
        />
      ) : null}
    </>
  );
}
