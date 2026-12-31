/**
 * «Telegram», in Perfil > Avisos y correos (UX-537): the reader's chat with PrediGol's bot, one more place for their notices - so it goes after
 * «Este dispositivo» - and the way to ask at any hour. Nothing is drawn while there is no bot.
 *
 * Linking is one tap here and another in Telegram: the page asks for a link that works once, for ten minutes, and opens it; while the reader
 * is there, this waits and finds out by itself. The link lives in this component's memory - never in the cache, the address nor the
 * browser's storage. PrediGol never asks for a password there, and says so.
 *
 * The owner's account says who it is first, with its password and its code (SEG-043): the readers' questions arrive in that chat.
 *
 * Linked, it also says what PrediGol's group is for them (UX-538): in it, free to join, for who has an active membership, or closed to whom the
 * owner put out of it (UX-564).
 *
 * TelegramView draws it from what it is given (a test renders it without a browser); TelegramSection acts.
 */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2, Send, TriangleAlert } from "lucide-react";
import { toast } from "@/lib/toast";
import { buttonVariants } from "@/components/ui/button";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type {
  TelegramGroup,
  TelegramLink,
  TelegramLinkIn,
  TelegramState,
} from "@/lib/api/v1/types_telegram";
import { useAuth } from "@/lib/auth/AuthProvider";
import { formatDateYear } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ConfirmAction } from "@/product/shared/Confirm";
import { errorMessage } from "@/product/shared/States";
import { Group } from "./Block";
import { Reauth } from "./Reauth";
import { SwitchRow } from "./SwitchRow";
import { t } from "./telegramText";

/** How often the page asks whether the chat is linked, while it is on screen and a link is waiting. */
const ASK_EVERY_MS = 3_000;

export type TelegramBusy = "link" | "notices" | "disconnect" | null;

function OpenTelegram({ href, primary = false }: { href: string; primary?: boolean }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      data-testid="telegram-open"
      className={buttonVariants({ variant: primary ? "primary" : "secondary", size: "sm" })}
    >
      {t("telegram.open")}
    </a>
  );
}

/** What the line under «El grupo de PrediGol» says. */
const GROUP_SAYS: Record<TelegramGroup["state"], string> = {
  in: "telegram.groupIn",
  open: "telegram.groupOpen",
  members_only: "telegram.groupLater",
  put_out: "telegram.groupClosed",
};

/** PrediGol's group: one line and where to go. Who cannot join reads why, and has no button that would do nothing. */
function GroupRow({ group }: { group: TelegramGroup }) {
  const inside = group.state === "in";
  return (
    <div
      className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 border-t border-border pt-3"
      data-testid="telegram-group"
      data-state={group.state}
    >
      <div className="min-w-0 flex-1 basis-52">
        <p className="text-sm font-medium">{t("telegram.group")}</p>
        <p className="text-xs text-muted-foreground">{t(GROUP_SAYS[group.state])}</p>
      </div>
      {group.url ? (
        <a
          href={group.url}
          target="_blank"
          rel="noopener noreferrer"
          data-testid="telegram-group-open"
          className={buttonVariants({ variant: inside ? "secondary" : "primary", size: "sm" })}
        >
          {t(inside ? "telegram.groupGo" : "telegram.groupEnter")}
        </a>
      ) : null}
    </div>
  );
}

/** Who asks, before the owner's Telegram is linked. What he writes lives here, and goes with this form. */
export function WhoAsks({
  needsCode,
  busy,
  onSay,
  onCancel,
}: {
  needsCode: boolean;
  busy: boolean;
  onSay: (who: TelegramLinkIn) => void;
  onCancel: () => void;
}) {
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  return (
    <form
      noValidate
      data-testid="telegram-identity"
      className="space-y-3 border-t border-border pt-3"
      onSubmit={(e) => {
        e.preventDefault();
        onSay({ password, code: needsCode ? code : null });
      }}
    >
      <p className="text-xs text-muted-foreground">{t("telegram.identity")}</p>
      <Reauth
        needsCode={needsCode}
        password={password}
        code={code}
        setPassword={setPassword}
        setCode={setCode}
        testId="telegram"
      />
      <div className="flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={busy || !password || (needsCode && code.length < 6)}
          data-testid="telegram-identity-confirm"
          className={buttonVariants({ variant: "primary", size: "sm" })}
        >
          {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
          {t("telegram.connect")}
        </button>
        <button
          type="button"
          onClick={onCancel}
          className={buttonVariants({ variant: "secondary", size: "sm" })}
        >
          {t("telegram.cancel")}
        </button>
      </div>
    </form>
  );
}

export function TelegramView({
  state,
  link,
  busy,
  failure,
  identity = null,
  onConnect,
  onNotices,
  onDisconnect,
}: {
  state: TelegramState;
  /** The link just made, while the reader is in Telegram. */
  link: TelegramLink | null;
  busy: TelegramBusy;
  failure: string | null;
  /** The owner saying who he is, in the place of the button that asked for it. */
  identity?: ReactNode;
  onConnect: () => void;
  onNotices: () => void;
  onDisconnect: () => void;
}) {
  // the button that made the link is gone: the keyboard and the screen reader go on from what it says now
  const said = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (link) said.current?.focus();
  }, [link]);
  if (!state.bot) return null;
  const phase = state.linked_at ? (state.stopped ? "stopped" : "linked") : link ? "waiting" : "off";
  const Icon = phase === "linked" ? CheckCircle2 : phase === "stopped" ? TriangleAlert : Send;
  return (
    <Group title={t("telegram.title")} testId="telegram">
      <div className="space-y-3" data-testid="telegram-card" data-status={phase}>
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
          <div className="flex min-w-0 flex-1 basis-52 items-start gap-2.5 text-sm">
            <Icon
              aria-hidden
              className={cn(
                "mt-0.5 h-[1.125rem] w-[1.125rem] shrink-0",
                phase === "linked"
                  ? "text-primary"
                  : phase === "stopped"
                    ? "text-warning"
                    : "text-muted-foreground",
              )}
            />
            <div className="min-w-0 space-y-1">
              <p
                ref={said}
                tabIndex={-1}
                className="focus:outline-none"
                data-testid="telegram-said"
              >
                {phase === "linked"
                  ? t("telegram.linked", { date: formatDateYear(state.linked_at) })
                  : t(`telegram.${phase === "off" ? "offer" : phase}`)}
              </p>
              {phase === "waiting" ? (
                <p className="text-xs text-muted-foreground">{t("telegram.waitingHelp")}</p>
              ) : phase === "off" && state.group && state.group.state !== "put_out" ? (
                <p className="text-xs text-muted-foreground">{t("telegram.groupOffer")}</p>
              ) : null}
            </div>
          </div>
          {phase === "off" && !identity ? (
            <button
              type="button"
              onClick={onConnect}
              disabled={busy !== null}
              data-testid="telegram-connect"
              className={buttonVariants({ variant: "primary", size: "sm" })}
            >
              {busy === "link" ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
              {t("telegram.connect")}
            </button>
          ) : phase === "waiting" && link ? (
            <OpenTelegram href={link.url} primary />
          ) : null}
          {phase === "waiting" && link ? (
            <div className="hidden basis-full items-center gap-4 border-t border-border pt-3 md:flex">
              <img
                src={link.qr_svg}
                alt={t("telegram.qrAlt")}
                width={112}
                height={112}
                className="shrink-0 rounded-md bg-white p-1"
                data-testid="telegram-qr"
              />
              <p className="text-sm text-muted-foreground">{t("telegram.qr")}</p>
            </div>
          ) : null}
        </div>
        {phase === "off" ? identity : null}
        {phase === "linked" ? (
          <div className="border-t border-border pt-1">
            <SwitchRow
              on={state.notices}
              busy={busy === "notices"}
              disabled={busy !== null}
              onToggle={onNotices}
              title={t("telegram.notices")}
              help={t("telegram.noticesHelp")}
              testId="telegram-notices"
            />
          </div>
        ) : null}
        {phase === "linked" && state.group ? <GroupRow group={state.group} /> : null}
        {state.linked_at ? (
          <div className="flex flex-wrap gap-2 border-t border-border pt-3">
            <OpenTelegram href={`https://t.me/${state.bot}`} primary={phase === "stopped"} />
            <ConfirmAction
              trigger={
                <button
                  type="button"
                  disabled={busy !== null}
                  data-testid="telegram-disconnect"
                  className={buttonVariants({ variant: "secondary", size: "sm" })}
                >
                  {t("telegram.disconnect")}
                </button>
              }
              title={t("telegram.disconnectTitle")}
              body={t("telegram.disconnectAsk")}
              confirm={t("telegram.disconnect")}
              onConfirm={onDisconnect}
              testId="telegram"
            />
          </div>
        ) : null}
        {failure ? (
          <p role="alert" className="text-xs text-negative" data-testid="telegram-failure">
            {failure}
          </p>
        ) : null}
      </div>
    </Group>
  );
}

export function TelegramSection() {
  const qc = useQueryClient();
  const [link, setLink] = useState<TelegramLink | null>(null);
  const [busy, setBusy] = useState<TelegramBusy>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  const { user } = useAuth();
  const query = useQuery({
    ...live.telegram,
    refetchInterval: link ? ASK_EVERY_MS : false,
    refetchOnWindowFocus: link ? "always" : true,
  });
  const state = query.data;
  const linked = Boolean(state?.linked_at);

  // back from Telegram: the chat is theirs, and their notices have one more place
  useEffect(() => {
    if (!link || !linked) return;
    setLink(null);
    toast(t("telegram.done"));
    void qc.invalidateQueries({ queryKey: live.push.queryKey });
  }, [link, linked, qc]);

  // a link that nobody used in its ten minutes is over: the button comes back
  useEffect(() => {
    if (!link) return;
    const left = Date.parse(link.expires_at) - Date.now();
    const timer = window.setTimeout(() => setLink(null), Math.max(0, left));
    return () => window.clearTimeout(timer);
  }, [link]);

  function connect(who?: TelegramLinkIn) {
    // the tab first, from this tap: a browser refuses the one that is opened later, when the answer comes
    const tab = window.open("about:blank", "_blank");
    setBusy("link");
    setFailure(null);
    v1.linkTelegram(who).then(
      (made) => {
        setAsking(false);
        if (tab) {
          tab.opener = null;
          tab.location.replace(made.url);
        }
        setBusy(null);
        setLink(made);
      },
      (err: unknown) => {
        tab?.close();
        setBusy(null);
        setFailure(errorMessage(err));
      },
    );
  }

  async function act(what: "notices" | "disconnect", run: () => Promise<TelegramState>) {
    setBusy(what);
    setFailure(null);
    try {
      qc.setQueryData(live.telegram.queryKey, await run());
      void qc.invalidateQueries({ queryKey: live.push.queryKey });
    } catch (err) {
      setFailure(errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  if (!state) return null;
  return (
    <TelegramView
      state={state}
      link={link}
      busy={busy}
      failure={failure}
      identity={
        asking ? (
          <WhoAsks
            needsCode={Boolean(user?.mfa_enabled)}
            busy={busy === "link"}
            onSay={connect}
            onCancel={() => {
              setAsking(false);
              setFailure(null);
            }}
          />
        ) : null
      }
      onConnect={() => (state.identity ? setAsking(true) : connect())}
      onNotices={() => void act("notices", () => v1.setTelegramNotices(!state.notices))}
      onDisconnect={() =>
        void act("disconnect", async () => {
          await v1.unlinkTelegram();
          toast(t("telegram.disconnected"));
          return { ...state, linked_at: null, notices: true, stopped: false };
        })
      }
    />
  );
}
