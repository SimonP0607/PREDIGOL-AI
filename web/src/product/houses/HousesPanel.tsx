/**
 * «Mis casas y mercados» (UX-568; approved by the owner on 27-dic): the houses and the markets a reader uses, chosen once and used by the whole
 * page. A tap keeps it at once; nothing else of their favourites changes. Only names, with the letter they start with: no logo and no link, never
 * what is staked there. The ones Coljuegos authorises come first, under their own heading; of the rest nothing is said but their name.
 */
import { useId, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, MessageCircle, Search } from "lucide-react";
import { toast } from "@/lib/toast";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { ExchangeKey } from "@/lib/api/v1/types_exchanges";
import type { BookmakerBadge, ExchangeBadge, FavoritesView } from "@/lib/api/v1/types_favorites";
import { cn } from "@/lib/utils";
import { buttonVariants } from "@/components/ui/button";
import { fieldVariants } from "@/components/ui/field";
import { ErrorState, errorMessage, LoadingBlock } from "@/product/shared/States";
import { useReportProblem } from "@/product/support/report";
import { inSight, offerOf } from "./chooser";
import { t } from "./housesText";
import { Initial } from "./Initial";

/** The API's limit of houses while its answer does not say it. */
const MAX_HOUSES = 10;

/** What is kept while a tap travels: the ids of the houses and the keys of the markets, in the reader's order. */
interface Kept {
  books: number[];
  markets: ExchangeKey[];
}

const keptOf = (view: FavoritesView): Kept => ({
  books: (view.bookmakers ?? []).map((b) => b.id),
  markets: (view.exchanges ?? []).map((e) => e.key),
});

function Row({
  name,
  note,
  on,
  full,
  onToggle,
  testId,
}: {
  name: string;
  note?: string | null;
  on: boolean;
  /** No room for another: only the kept ones can be tapped. */
  full: boolean;
  onToggle: () => void;
  testId: string;
}) {
  return (
    <li>
      <button
        type="button"
        role="checkbox"
        aria-checked={on}
        disabled={full && !on}
        onClick={onToggle}
        data-testid={testId}
        className="flex min-h-12 w-full items-center gap-3 px-3.5 py-2 text-left transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring disabled:opacity-50"
      >
        <Initial name={name} />
        <span className="min-w-0 flex-1 break-words text-sm font-semibold">
          {name}
          {note ? <span className="font-normal text-muted-foreground"> · {note}</span> : null}
        </span>
        <span
          aria-hidden
          className={cn(
            "flex h-6 w-6 shrink-0 items-center justify-center rounded-md border transition-colors",
            on ? "border-primary bg-primary text-primary-foreground" : "border-border-strong",
          )}
        >
          {on ? <Check className="h-4 w-4" strokeWidth={3} /> : null}
        </span>
      </button>
    </li>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id}>
      <h3 id={id} className="mb-1.5 text-small font-medium text-muted-foreground">
        {title}
      </h3>
      <div className="card-surface divide-y divide-border/70 overflow-hidden rounded-card">
        {children}
      </div>
    </section>
  );
}

/** The groups with their rows: what the panel and the welcome draw. */
export function HousesChooser({
  view,
  options,
  kept,
  onChange,
}: {
  view: FavoritesView;
  options: { bookmakers: readonly BookmakerBadge[]; exchanges: readonly ExchangeBadge[] };
  kept: Kept;
  onChange: (next: Kept) => void;
}) {
  const report = useReportProblem();
  const [text, setText] = useState("");
  const [all, setAll] = useState(false);
  // the ones kept when the page opened go first, and stay where they are while the reader taps
  const [first] = useState(() => new Set(kept.books));
  const max = view.max_bookmakers ?? MAX_HOUSES;
  const full = kept.books.length >= max;
  const typed = text.trim() !== "";
  const offer = offerOf(
    options,
    { bookmakers: view.bookmakers ?? [], exchanges: view.exchanges ?? [] },
    text,
  );
  const others = inSight(offer.others, (b) => first.has(b.id), all || typed);
  const nothing = offer.licensed.length + offer.others.length + offer.markets.length === 0;
  const flip = <T,>(list: readonly T[], item: T): T[] =>
    list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
  const house = (b: BookmakerBadge) => (
    <Row
      key={b.id}
      name={b.name}
      note={b.recent ? null : t("mybooks.stale")}
      on={kept.books.includes(b.id)}
      full={full}
      onToggle={() => onChange({ ...kept, books: flip(kept.books, b.id) })}
      testId="my-house"
    />
  );
  const stale = [...offer.licensed, ...offer.others].some((b) => !b.recent);
  return (
    <div className="space-y-4" data-testid="houses-chooser">
      <div className="relative">
        <Search
          aria-hidden
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
        />
        <input
          type="search"
          inputMode="search"
          autoComplete="off"
          enterKeyHint="search"
          value={text}
          maxLength={40}
          onChange={(e) => setText(e.currentTarget.value)}
          aria-label={t("mybooks.search")}
          placeholder={t("mybooks.search")}
          data-testid="houses-search"
          className={cn(fieldVariants(), "pl-9")}
        />
      </div>
      {offer.licensed.length > 0 ? (
        <Group title={t("mybooks.group.licensed")}>
          <ul className="divide-y divide-border/70">{offer.licensed.map(house)}</ul>
        </Group>
      ) : null}
      {offer.others.length > 0 ? (
        <Group title={t("mybooks.group.others")}>
          <ul className="divide-y divide-border/70">{others.shown.map(house)}</ul>
          {others.rest > 0 ? (
            <button
              type="button"
              onClick={() => setAll(true)}
              data-testid="houses-more"
              className="flex min-h-11 w-full items-center px-3.5 text-left text-sm font-semibold text-primary hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
            >
              {t("mybooks.more", { count: others.rest })}
            </button>
          ) : null}
        </Group>
      ) : null}
      {offer.markets.length > 0 ? (
        <Group title={t("mybooks.group.markets")}>
          <ul className="divide-y divide-border/70">
            {offer.markets.map((e) => (
              <Row
                key={e.key}
                name={e.name}
                on={kept.markets.includes(e.key)}
                full={false}
                onToggle={() => onChange({ ...kept, markets: flip(kept.markets, e.key) })}
                testId="my-market"
              />
            ))}
          </ul>
        </Group>
      ) : null}
      {nothing ? (
        <p className="text-sm text-muted-foreground" data-testid="houses-none">
          {t(typed ? "mybooks.noneFound" : "mybooks.none")}
        </p>
      ) : null}
      {full ? <p className="text-caption text-warning">{t("mybooks.full", { max })}</p> : null}
      {stale ? (
        <p className="text-caption text-muted-foreground">{t("mybooks.staleNote")}</p>
      ) : null}
      {report.available ? (
        <button
          type="button"
          onClick={() =>
            report.open({
              category: "suggestion",
              text: t("mybooks.askText", { name: text.trim() }),
            })
          }
          data-testid="houses-ask"
          className={buttonVariants({ variant: "secondary", block: true, wrap: true })}
        >
          <MessageCircle aria-hidden />
          {t("mybooks.ask")}
        </button>
      ) : null}
    </div>
  );
}

/** The section of Perfil: every tap is kept at once, one after another. */
export function HousesPanel() {
  const qc = useQueryClient();
  const favorites = useQuery(live.favorites);
  const options = useQuery(live.favoriteOptions(""));
  const [draft, setDraft] = useState<Kept | null>(null);
  const [said, setSaid] = useState("");
  const waiting = useRef<Kept | null>(null);
  const running = useRef(false);
  const view = favorites.data;

  async function keep(next: Kept) {
    if (!view) return;
    setDraft(next);
    setSaid("");
    waiting.current = next;
    if (running.current) return;
    running.current = true;
    try {
      while (waiting.current) {
        const send: Kept = waiting.current;
        waiting.current = null;
        // the leagues and teams travel as they are: a save says all of them, and the suggested ones were never the reader's
        const now = qc.getQueryData<FavoritesView>(live.favorites.queryKey) ?? view;
        const saved = await v1.saveFavorites({
          leagues: now.suggested ? [] : now.leagues.map((l) => l.id),
          teams: now.suggested ? [] : now.teams.map((x) => x.id),
          bookmakers: send.books,
          exchanges: send.markets,
        });
        qc.setQueryData(live.favorites.queryKey, saved);
      }
      setSaid(t("mybooks.saved"));
    } catch (err) {
      waiting.current = null;
      toast(errorMessage(err));
    } finally {
      running.current = false;
      setDraft(null);
    }
  }

  if (favorites.isPending || options.isPending) return <LoadingBlock className="h-64" />;
  if (!view || !options.data)
    return (
      <ErrorState
        error={favorites.error ?? options.error}
        onRetry={() => {
          void favorites.refetch();
          void options.refetch();
        }}
      />
    );
  return (
    <div className="space-y-4" data-testid="houses-panel">
      <HousesChooser
        view={view}
        options={{
          bookmakers: options.data.bookmakers ?? [],
          exchanges: options.data.exchanges ?? [],
        }}
        kept={draft ?? keptOf(view)}
        onChange={(next) => void keep(next)}
      />
      <p className="text-caption text-muted-foreground">{t("mybooks.never")}</p>
      <p role="status" aria-live="polite" className="sr-only">
        {said}
      </p>
    </div>
  );
}
