/**
 * Who plays, as the press tells it, in one list (UX-509, the owner's review of 25-dic, module 4): a line for each player - his name, how
 * sure it is and what is said of him -, the ones out first, then the doubts, the ones back, the starters and those only said to be hurt.
 * The rumours have a list of their own, whose title says what they are. They were a card each, with
 * the same sentence, the same three outlets and the same «Relevancia alta»: eleven of them were five screens of a phone to say who is
 * missing.
 *
 * The line opens the item's page, with every source, its time and its link; who tells the list is said once, under it. Where the item has
 * no page of its own (FBI_NEWS_FEED off) each line keeps its sources.
 */
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import type { NewsItem, NewsStatus } from "@/lib/api/v1/types_news";
import { t } from "@/lib/i18n";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";
import { cn } from "@/lib/utils";
import { plainName } from "@/lib/plainName";
import { whole } from "@/product/shared/whole";
import { InSpanish, SourcesFoot, StatusChip } from "./NewsCard";
import {
  kindLabel,
  levelHelp,
  ownHeadline,
  summary,
  summaryLang,
  whenBrief,
  type Standing,
} from "./news";

const LINE = "flex w-full items-start gap-2 px-3.5 py-2.5 text-left";

function Player({
  item,
  to,
  told,
  now,
}: {
  item: NewsItem;
  to: string | null;
  /** The level the list's own title says: not on each of its lines too. */
  told?: NewsStatus | undefined;
  now?: number | undefined;
}) {
  const claim = item.claims[0]!;
  // PrediGol's own headline says the same in half the words; the whole summary is on its page
  const own = ownHeadline(item);
  const body = (
    <>
      <span className="min-w-0 flex-1 space-y-0.5">
        <span className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <span
            className="min-w-0 break-words text-sm font-semibold leading-snug"
            data-testid="news-headline"
          >
            {plainName(item.player) ?? item.player}
          </span>
          {item.status === told ? null : (
            <StatusChip status={item.status} bare={to !== null} help={levelHelp(item)} />
          )}
        </span>
        <span
          className="block break-words text-caption leading-snug text-muted-foreground"
          data-testid="news-summary"
          lang={own ? undefined : summaryLang(claim)}
        >
          {own ? (
            whole(own)
          ) : claim.text ? (
            <>
              {whole(summary(item, claim))}
              <InSpanish claim={claim} />
            </>
          ) : (
            ofWomen(kindLabel(item.kind, claim.assertion), womenSide(item.team?.name))
          )}
        </span>
      </span>
      {to ? (
        <ChevronRight aria-hidden className="mt-1 h-4 w-4 shrink-0 text-subtle-foreground" />
      ) : null}
    </>
  );
  return (
    <li
      data-testid="news-card"
      data-form="line"
      data-item={item.id}
      data-status={item.status}
      data-kind={item.kind}
    >
      {to ? (
        <Link
          to="/news/item/$fixtureId/$itemId"
          params={{ fixtureId: to, itemId: item.id }}
          className={cn(
            LINE,
            "transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
          )}
        >
          {body}
        </Link>
      ) : (
        <div className="pb-2.5">
          <div className={cn(LINE, "pb-1")}>{body}</div>
          <div className="px-3.5">
            <SourcesFoot sources={claim.sources} when={whenBrief(item, now)} />
          </div>
        </div>
      )}
    </li>
  );
}

const at = (i: NewsItem): number => Date.parse(i.published_at ?? i.seen_at) || 0;

export function WhoPlays({
  groups,
  fixtureId,
  told,
  now,
}: {
  groups: ReadonlyArray<{ standing: Standing; items: readonly NewsItem[] }>;
  /** The match, when its items have a page to open. */
  fixtureId: string | null;
  told?: NewsStatus | undefined;
  now?: number | undefined;
}) {
  const items = groups.flatMap((g) => g.items);
  const newest = [...items].sort((a, b) => at(b) - at(a))[0];
  if (!newest) return null;
  return (
    <div
      className="min-w-0 rounded-xl border border-border bg-card"
      data-testid="news-who-plays"
      data-count={items.length}
    >
      {groups.map((g) => (
        <div key={g.standing} data-standing={g.standing}>
          <h4 className="px-3.5 pb-0.5 pt-3 text-caption font-semibold text-muted-foreground">
            {t(`match.news.who.${g.standing}`)}{" "}
            <span className="numeric font-normal text-subtle-foreground">{g.items.length}</span>
          </h4>
          <ul className="divide-y divide-border/60">
            {g.items.map((item) => (
              <Player key={item.id} item={item} to={fixtureId} told={told} now={now} />
            ))}
          </ul>
        </div>
      ))}
      {fixtureId ? (
        <div className="border-t border-border/60 px-3.5 py-2.5">
          <SourcesFoot
            sources={items.flatMap((i) => i.claims[0]!.sources)}
            when={whenBrief(newest, now)}
          />
        </div>
      ) : null}
    </div>
  );
}
