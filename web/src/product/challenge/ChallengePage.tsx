/**
 * «El reto del día» (UX-526): a hidden player, the same for everybody and a new one each day of Colombia. It begins with his position, his
 * age and his first club; each miss opens a clue, and there are five tries. Who he is comes from the server only when the game ended, so
 * nothing on this page can say it before. A game goes on where it was left, on the phone or at the desk. Football and nothing else: no
 * price, no points, no table of readers - it is open in «Solo fútbol» too.
 *
 * On a phone, in order: who, his clubs, and the box to say a name with the tries under it. The keyboard takes half the screen: with the
 * box in use, it goes to the top of the screen and the names are seen under it.
 */
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Lock, X } from "lucide-react";
import { PlayerPhoto, TeamName } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { Challenge } from "@/lib/api/v1/types_challenge";
import { localFixed, localPct } from "@/lib/i18n/format";
import { useDebounced } from "@/lib/useDebounced";
import { cn } from "@/lib/utils";
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingBlock,
  PageTitle,
  SkeletonCards,
} from "@/product/shared/States";
import { CHALLENGE_PATH, namesToSay, nextLine, shareText, whoLine } from "./model";
import { Hidden, Marks, ShareChallenge } from "./pieces";
import { t } from "./text";

const LABEL = "text-caption text-muted-foreground";

/** Where he has been, the oldest first; what is closed says what opens it. */
export function PathCard({ c, className }: { c: Challenge; className?: string }) {
  return (
    <Card as="section" className={cn("px-4 py-3.5", className)} data-testid="challenge-path">
      <h2 className={LABEL}>{t("challenge.path")}</h2>
      <ol className="mt-1.5">
        {c.stops.map((s, i) => (
          <li key={i} className="flex min-h-9 items-center gap-3 text-sm">
            <span className="numeric w-12 shrink-0 text-muted-foreground">
              {i === c.stops.length - 1 ? t("challenge.today") : (s.since ?? t("challenge.before"))}
            </span>
            {s.club ? (
              <TeamName name={s.club.name} logo={s.club.logo_url} size={20} strong wrap />
            ) : (
              <span className="flex min-w-0 items-center gap-2 text-muted-foreground">
                <Lock aria-hidden className="h-4 w-4 shrink-0" />
                {t(`challenge.opens.${s.opens ?? "miss"}`)}
              </span>
            )}
          </li>
        ))}
      </ol>
    </Card>
  );
}

function triesLine(c: Challenge): string {
  return c.tries_used === 0
    ? t("challenge.tries.all", { count: c.tries })
    : t("challenge.tries.left", { count: c.tries - c.tries_used });
}

/** The box to say a name: the names as one types, each a try; and the tries that are left. */
export function Say({
  c,
  busy,
  note,
  last,
  onSay,
}: {
  c: Challenge;
  busy: boolean;
  /** What went wrong with the last one. */
  note: string | null;
  /** The last name said, when it was not him: read out with the tries left. */
  last: string | null;
  onSay: (p: { id: number; name: string }) => void;
}) {
  const [typed, setTyped] = useState("");
  const term = useDebounced(typed.trim(), 200);
  const asked = term.length >= 2 && typed.trim().length >= 2;
  const found = useQuery({
    ...live.challengePlayers(term),
    enabled: asked,
    placeholderData: keepPreviousData,
  });
  const names = asked ? namesToSay(found.data?.data ?? []) : [];
  const said = new Set(c.missed.map((m) => m.id));
  const box = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);

  /** ↓ and ↑ walk the names, Escape goes back to the box. */
  function walk(e: KeyboardEvent) {
    const stops = [field.current, ...(box.current?.querySelectorAll("li button") ?? [])];
    if (e.key === "Escape") {
      setTyped("");
      field.current?.focus();
    } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const at = stops.indexOf(document.activeElement as HTMLInputElement);
      const to = stops[at + (e.key === "ArrowDown" ? 1 : -1)] as HTMLElement | undefined;
      if (to) {
        e.preventDefault();
        to.focus();
      }
    }
  }

  return (
    <div
      ref={box}
      onKeyDown={walk}
      className={cn(
        "scroll-mt-20 space-y-2",
        // room under the names for the box to reach the top of a phone while its keyboard is open
        asked && "pointer-coarse:min-h-[70dvh]",
      )}
      data-testid="challenge-say"
    >
      <Input
        ref={field}
        type="search"
        value={typed}
        onChange={(e) => setTyped(e.target.value)}
        onFocus={() => {
          if (window.matchMedia("(pointer: coarse)").matches)
            box.current?.scrollIntoView({ block: "start", behavior: "smooth" });
        }}
        placeholder={t("challenge.input.placeholder")}
        aria-label={t("challenge.input.label")}
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        enterKeyHint="search"
        data-testid="challenge-input"
      />
      <span role="status" className="sr-only">
        {asked && found.data ? t("challenge.input.found", { count: names.length }) : ""}
      </span>
      {!asked ? null : found.isPending ? (
        <LoadingBlock className="h-28 rounded-xl" />
      ) : found.isError ? (
        <ErrorState error={found.error} onRetry={() => void found.refetch()} className="py-3" />
      ) : names.length === 0 ? (
        <Card as="div" className="px-4 py-3 text-sm" data-testid="challenge-nobody">
          {t("challenge.input.none")}
        </Card>
      ) : (
        <Card as="div" className="overflow-hidden">
          <ul aria-label={t("challenge.input.list")} data-testid="challenge-names">
            {names.map((p) => (
              <li key={p.id} className="border-t border-border first:border-t-0">
                <button
                  type="button"
                  disabled={busy || said.has(p.id)}
                  onClick={() => {
                    setTyped("");
                    field.current?.focus({ preventScroll: true });
                    onSay(p);
                  }}
                  className="flex min-h-11 w-full items-center justify-between gap-3 px-4 py-2 text-left text-sm font-semibold transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring disabled:text-muted-foreground"
                >
                  <span className="min-w-0 break-words">{p.name}</span>
                  <span className={cn(LABEL, "shrink-0 text-right font-normal")}>
                    {said.has(p.id) ? t("challenge.input.said") : p.note}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {note ? (
        <p role="alert" className="text-sm text-warning">
          {note}
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <Marks c={c} />
        <span className="text-sm text-muted-foreground">{triesLine(c)}</span>
        <span role="status" className="sr-only">
          {last ? `${t("challenge.notHim", { name: last })} ${triesLine(c)}` : ""}
        </span>
      </div>
    </div>
  );
}

function Playing({
  c,
  busy,
  note,
  last,
  onSay,
}: {
  c: Challenge;
  busy: boolean;
  note: string | null;
  last: string | null;
  onSay: (p: { id: number; name: string }) => void;
}) {
  return (
    <div className="grid gap-3 lg:grid-cols-2 lg:grid-rows-[auto_1fr] lg:items-start lg:gap-x-6">
      <Card
        as="section"
        className="flex flex-col items-center gap-2 px-4 py-5 text-center"
        data-testid="challenge-who"
      >
        <Hidden size={84} />
        <h2 className="font-display text-2xl font-bold leading-tight">{t("challenge.who")}</h2>
        <p className="text-sm text-muted-foreground">{whoLine(c)}</p>
      </Card>
      <PathCard c={c} className="lg:col-start-2 lg:row-span-2 lg:row-start-1" />
      <div className="min-w-0 space-y-3">
        {c.missed.length > 0 ? (
          <Card as="div" className="px-4 py-2.5" data-testid="challenge-missed">
            <ul aria-label={t("challenge.missed")}>
              {c.missed.map((m) => (
                <li
                  key={m.id}
                  className="flex min-h-8 items-center gap-2 text-sm text-muted-foreground"
                >
                  <X aria-hidden className="h-4 w-4 shrink-0 text-negative" strokeWidth={2.5} />
                  {m.name}
                </li>
              ))}
            </ul>
          </Card>
        ) : null}
        <Say c={c} busy={busy} note={note} last={last} onSay={onSay} />
      </div>
    </div>
  );
}

function Figure({ value, label }: { value: string; label: string }) {
  return (
    <div className="min-w-0">
      <dd className="numeric font-display text-2xl font-bold">{value}</dd>
      <dt className={LABEL}>{label}</dt>
    </div>
  );
}

export function Over({ c, moved }: { c: Challenge; moved: boolean }) {
  const { answer, record: r } = c;
  const title = useRef<HTMLHeadingElement>(null);
  // the game ended here and now: whoever does not see it hears who he was
  useEffect(() => {
    if (moved) title.current?.focus();
  }, [moved]);
  if (!answer) return null;
  const won = c.state === "solved";
  const mean = r.mean_tries;
  return (
    <div className="grid gap-3 lg:grid-cols-2 lg:items-start lg:gap-x-6">
      <div className="min-w-0 space-y-3">
        <Card
          as="section"
          className="flex flex-col items-center gap-2 px-4 py-5 text-center"
          data-testid="challenge-answer"
        >
          <PlayerPhoto src={answer.photo_url} name={answer.name} size={96} />
          <h2
            ref={title}
            tabIndex={-1}
            className="max-w-full break-words font-display text-2xl font-bold leading-tight focus:outline-none"
          >
            {won ? answer.name : t("challenge.wasHim", { name: answer.name })}
          </h2>
          <p className="text-sm text-muted-foreground">
            {won ? t("challenge.won", { count: c.tries_used }) : t("challenge.lost")}
          </p>
          <Marks c={c} />
          <div className="mt-2 flex w-full gap-2">
            <ShareChallenge c={c} />
            <Link
              to="/players/$playerId"
              params={{ playerId: String(answer.id) }}
              className={cn(buttonVariants({ variant: "secondary" }), "min-w-0 flex-1")}
            >
              {t("challenge.page")}
            </Link>
          </div>
        </Card>
        <Card as="section" className="px-4 py-3.5" data-testid="challenge-record">
          <h2 className="sr-only">{t("challenge.record.label")}</h2>
          <dl className="grid grid-cols-3 gap-2 text-center">
            <Figure
              value={String(r.streak)}
              label={t("challenge.record.streak", { count: r.streak })}
            />
            <Figure
              value={localPct(r.solved / Math.max(1, r.played), 0)}
              label={t("challenge.record.solved")}
            />
            <Figure
              value={mean === null ? "—" : localFixed(mean, Number.isInteger(mean) ? 0 : 1)}
              label={t("challenge.record.tries")}
            />
          </dl>
        </Card>
        <p className="text-sm text-muted-foreground" data-testid="challenge-next">
          {nextLine(c.next_at)}
        </p>
      </div>
      <div className="min-w-0 space-y-3">
        <PathCard c={c} />
        <Card as="section" className="px-4 py-3.5" data-testid="challenge-shared">
          <h2 className={LABEL}>{t("challenge.share.title")}</h2>
          <p className="mt-1 text-pretty text-sm">{shareText(c)}</p>
          <p className="text-sm font-semibold text-primary">{`predigolai.com${CHALLENGE_PATH}`}</p>
        </Card>
      </div>
    </div>
  );
}

export function ChallengePage() {
  const query = useQuery(live.challenge);
  const client = useQueryClient();
  const c = query.data?.data ?? null;
  const [note, setNote] = useState<string | null>(null);
  const [last, setLast] = useState<string | null>(null);
  const [moved, setMoved] = useState(false);
  const refetch = query.refetch;

  const say = useMutation({
    mutationFn: (p: { id: number; name: string }) => v1.challengeGuess(c?.day ?? "", p.id),
    onMutate: () => setNote(null),
    onSuccess: (answer, p) => {
      client.setQueryData(live.challenge.queryKey, answer);
      setLast(answer.data?.state === "open" ? p.name : null);
      setMoved(answer.data?.state !== "open");
    },
    onError: (e) => {
      // the day changed with the page open, or the game ended on another screen: the page as it is now
      const stale = e instanceof LiveApiError && e.status === 409 ? e.code : null;
      if (stale) void refetch();
      if (stale !== "challenge_finished") setNote(t(stale ? "challenge.over" : "challenge.failed"));
    },
  });

  // left open past midnight: the new one comes by itself
  const next = c?.next_at;
  useEffect(() => {
    if (!next) return;
    const wait = Date.parse(next) - Date.now() + 2000;
    if (wait <= 0 || wait > 26 * 3600_000) return;
    const later = setTimeout(() => {
      setLast(null);
      setMoved(false);
      void refetch();
    }, wait);
    return () => clearTimeout(later);
  }, [next, refetch]);

  return (
    <div className="space-y-4">
      <PageTitle title={t("challenge.title")} subtitle={t("challenge.subtitle")} />
      {query.isPending ? (
        <SkeletonCards count={3} />
      ) : query.isError && !query.data ? (
        <ErrorState error={query.error} onRetry={() => void refetch()} />
      ) : c === null ? (
        <Card as="div">
          <EmptyState title={t("challenge.none.title")} body={t("challenge.none.text")} />
        </Card>
      ) : c.state === "open" ? (
        <Playing c={c} busy={say.isPending} note={note} last={last} onSay={(p) => say.mutate(p)} />
      ) : (
        <Over c={c} moved={moved} />
      )}
    </div>
  );
}
