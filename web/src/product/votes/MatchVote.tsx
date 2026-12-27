/**
 * «¿Quién gana?» in the page of a match (UX-527). Before it starts, one tap says who wins; what the readers, PrediGol and the houses think
 * is only seen after it, so nobody copies. Once the match started the vote is closed; at the end, whether the reader was right, who else
 * was, and how they do against PrediGol.
 *
 * It says who wins at ninety minutes, as the forecast above it does. A vote changes no forecast and no pick, and nobody sees another's. A
 * match that takes no more votes and has nothing to tell leaves no card, and one that could not be read is not told as «nobody voted».
 */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Vote, X } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { Loading } from "@/components/system/Loading";
import { LiveApiError, v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { MatchVote, VoteChoice, VoteSplit, VoteViews } from "@/lib/api/v1/types_votes";
import { fmtPct, localInt } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { Block } from "@/product/match/ui";
import { SkeletonBlock } from "@/product/shared/States";
import {
  CHOICES,
  hundredths,
  likeliest,
  mineLine,
  othersLine,
  resultLine,
  worthShowing,
  type TeamNames,
} from "./model";
import { t } from "./text";

export interface VoteTeams {
  home: { name: string; logo_url?: string | null | undefined };
  away: { name: string; logo_url?: string | null | undefined };
}

const CAPTION = "text-caption text-muted-foreground";

/** The three answers, one tap each; the reader's in green. */
function Ballot({
  teams,
  mine,
  busy,
  onVote,
}: {
  teams: VoteTeams;
  mine: VoteChoice | null;
  busy: boolean;
  onVote: (choice: VoteChoice) => void;
}) {
  return (
    <div role="group" aria-label={t("votes.title")} className="grid grid-cols-3 gap-2">
      {CHOICES.map((c) => {
        const team = c === "draw" ? null : teams[c];
        return (
          <button
            key={c}
            type="button"
            aria-pressed={mine === c}
            aria-busy={busy || undefined}
            disabled={busy}
            onClick={() => onVote(c)}
            data-testid={`vote-${c}`}
            className={cn(
              "motion-press flex min-h-19 min-w-0 flex-col items-center gap-1.5 rounded-control border px-1 py-3 text-center text-sm font-semibold leading-tight max-[359px]:text-caption transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
              mine === c
                ? "border-primary bg-primary-soft text-foreground"
                : "border-border-strong bg-elevated text-foreground hover:bg-popover",
            )}
          >
            {team ? (
              <TeamLogo src={team.logo_url} name={team.name} size={26} />
            ) : (
              <span
                aria-hidden
                className="grid h-[26px] place-items-center font-display text-xl font-bold text-muted-foreground"
              >
                =
              </span>
            )}
            <span className="max-w-full break-words">{team ? team.name : t("votes.draw")}</span>
          </button>
        );
      })}
    </div>
  );
}

/** One view of the three results: the likeliest in green, each with its number. */
function Row({
  name,
  from,
  split,
  names,
}: {
  name: string;
  from: string;
  split: VoteSplit;
  names: TeamNames;
}) {
  const best = likeliest(split);
  const pct = (c: VoteChoice) => fmtPct(split[c], 0);
  return (
    <li className="space-y-1.5" data-testid="vote-view">
      <p className="flex items-baseline justify-between gap-3">
        <span className="text-sm font-semibold">{name}</span>
        <span className={cn(CAPTION, "text-right")}>{from}</span>
      </p>
      <p className="sr-only">
        {t("votes.views.bar", {
          home: names.home,
          h: pct("home"),
          d: pct("draw"),
          away: names.away,
          a: pct("away"),
        })}
      </p>
      <span
        aria-hidden
        className="grid gap-1"
        style={{
          gridTemplateColumns: CHOICES.map(
            (c) => `minmax(1.75rem, ${Math.max(1, hundredths(split[c]))}fr)`,
          ).join(" "),
        }}
      >
        {CHOICES.map((c) => (
          <span
            key={c}
            data-likely={c === best || undefined}
            className={cn(
              "numeric grid h-6 place-items-center rounded-md text-caption font-bold",
              c === best ? "bg-primary text-primary-foreground" : "bg-border text-foreground",
            )}
          >
            {hundredths(split[c])}
          </span>
        ))}
      </span>
    </li>
  );
}

function Views({ views, names }: { views: VoteViews; names: TeamNames }) {
  const { readers, predigol, houses } = views;
  const rows = [
    readers.split ? (
      <Row
        key="readers"
        name={t("votes.views.readers")}
        from={t("votes.views.count", { count: localInt(readers.total) })}
        split={readers.split}
        names={names}
      />
    ) : null,
    predigol ? (
      <Row
        key="predigol"
        name={t("votes.views.predigol")}
        from={t("votes.views.predigolFrom")}
        split={predigol}
        names={names}
      />
    ) : null,
    houses ? (
      <Row
        key="houses"
        name={t("votes.views.houses")}
        from={t("votes.views.housesFrom")}
        split={houses}
        names={names}
      />
    ) : null,
  ].filter(Boolean);
  return (
    <section className="space-y-2.5" data-testid="vote-views">
      <h3 className={cn(CAPTION, "font-semibold")}>{t("votes.views.title")}</h3>
      {rows.length > 0 ? (
        <>
          <p aria-hidden className={cn(CAPTION, "grid grid-cols-3 gap-2")}>
            <span className="min-w-0 break-words">{names.home}</span>
            <span className="text-center">{t("votes.draw")}</span>
            <span className="min-w-0 break-words text-right">{names.away}</span>
          </p>
          <ul className="space-y-3">{rows}</ul>
        </>
      ) : null}
      {readers.split || readers.total === 0 ? null : (
        <p className={CAPTION}>
          {t("votes.views.few", { count: readers.total, needed: readers.needed })}
        </p>
      )}
    </section>
  );
}

/** The reader against PrediGol, once there are enough matches to say it; until then, what is missing. */
function Duel({ v }: { v: MatchVote }) {
  const { duel } = v;
  if (duel.votes === 0) return null;
  return (
    <section className="space-y-1.5 border-t border-border pt-3" data-testid="vote-duel">
      <h3 className={cn(CAPTION, "font-semibold")}>{t("votes.duel.title")}</h3>
      {duel.compared < duel.needed ? (
        <p className="text-sm text-muted-foreground">
          {t("votes.duel.soon", { needed: duel.needed })}
          {duel.compared > 0 ? ` ${t("votes.duel.going", { count: duel.compared })}` : ""}
        </p>
      ) : (
        <>
          <dl className="grid grid-cols-2 gap-2 text-center">
            {(
              [
                [duel.reader, t("votes.duel.yours", { count: duel.reader }), "text-primary"],
                [duel.predigol, t("votes.duel.predigol"), "text-gold"],
              ] as const
            ).map(([n, label, color]) => (
              <div key={label} className="flex min-w-0 flex-col-reverse">
                <dt className={CAPTION}>{label}</dt>
                <dd className={cn("numeric font-display text-3xl font-bold leading-tight", color)}>
                  {localInt(n)}
                </dd>
              </div>
            ))}
          </dl>
          <p className={cn(CAPTION, "text-balance text-center")}>
            {t("votes.duel.of", { count: localInt(duel.compared) })}
          </p>
        </>
      )}
    </section>
  );
}

export function MatchVoteView({
  v,
  teams,
  busy = false,
  failed = null,
  onVote = () => {},
}: {
  v: MatchVote;
  teams: VoteTeams;
  busy?: boolean;
  /** The vote that could not be saved: it is sent again with a tap. */
  failed?: VoteChoice | null;
  onVote?: (choice: VoteChoice) => void;
}) {
  if (!worthShowing(v)) return null;
  const names: TeamNames = { home: teams.home.name, away: teams.away.name };
  const result = resultLine(v, names);
  const others = othersLine(v, names);
  const right = v.mine !== null && v.mine === v.result;
  return (
    <div data-testid="match-vote">
      <Block title={t("votes.title")} icon={<Vote />} bodyClassName="space-y-3">
        {v.open ? (
          <>
            <Ballot teams={teams} mine={v.mine} busy={busy} onVote={onVote} />
            <p className="text-balance text-center text-sm text-muted-foreground" role="status">
              {v.mine ? `${mineLine(v.mine, names)} ${t("votes.change")}` : t("votes.ask")}
            </p>
            {failed ? (
              <p role="alert" className="text-center text-sm text-warning">
                {t("votes.failed")}{" "}
                <button
                  type="button"
                  onClick={() => onVote(failed)}
                  className="tap-y relative font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                >
                  {t("votes.retry")}
                </button>
              </p>
            ) : null}
          </>
        ) : v.result !== null ? (
          <div className="space-y-1" data-testid="vote-result">
            {result ? (
              <p className="flex items-start gap-2 text-sm font-semibold">
                {right ? (
                  <Check
                    aria-hidden
                    className="mt-0.5 h-4 w-4 shrink-0 text-primary"
                    strokeWidth={3}
                  />
                ) : (
                  <X
                    aria-hidden
                    className="mt-0.5 h-4 w-4 shrink-0 text-negative"
                    strokeWidth={3}
                  />
                )}
                {result}
              </p>
            ) : null}
            {others ? <p className="text-pretty text-sm text-muted-foreground">{others}</p> : null}
          </div>
        ) : v.mine ? (
          <p className="text-sm text-muted-foreground">{mineLine(v.mine, names)}</p>
        ) : null}
        {v.views && v.result === null ? <Views views={v.views} names={names} /> : null}
        <Duel v={v} />
      </Block>
    </div>
  );
}

export function MatchVoteBlock({
  fixtureId,
  teams,
  coming,
}: {
  fixtureId: string;
  teams: VoteTeams;
  /** The match has not started: its place is held while the vote is read. Afterwards there may be nothing to show. */
  coming: boolean;
}) {
  const options = live.matchVote(fixtureId);
  const query = useQuery(options);
  const client = useQueryClient();
  const [failed, setFailed] = useState<VoteChoice | null>(null);
  const cast = useMutation({
    mutationFn: (choice: VoteChoice) => v1.castVote(fixtureId, choice),
    onMutate: () => setFailed(null),
    onSuccess: (answer) => client.setQueryData(options.queryKey, answer),
    onError: (e, choice) => {
      // it started meanwhile: the card as it is now
      if (e instanceof LiveApiError && e.status === 409) void query.refetch();
      else setFailed(choice);
    },
  });
  if (query.isPending && coming)
    return (
      <Block title={t("votes.title")} icon={<Vote />}>
        <Loading className="space-y-3">
          <SkeletonBlock className="h-19 w-full rounded-control" />
          <SkeletonBlock className="mx-auto h-4 w-3/5" />
        </Loading>
      </Block>
    );
  if (!query.data) return null;
  return (
    <MatchVoteView
      v={query.data.data}
      teams={teams}
      busy={cast.isPending}
      failed={failed}
      onVote={(choice) => {
        if (choice !== query.data?.data.mine) cast.mutate(choice);
      }}
    />
  );
}
