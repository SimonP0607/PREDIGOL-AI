/**
 * The profile's «Tus equipos y ligas» (UX-515; plan UX, A13 and section 21): the teams with their bells, the leagues, the players
 * and the markets the reader follows - or the ones suggested for Colombia, labelled, while they chose none - and the same picker
 * as the welcome to change them. Saving replaces them exactly (the API refuses beyond the limits, it
 * never trims). They order Inicio; they never change a pick, a probability or a price.
 */
import { useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, Loader2, Pencil } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { CompetitionTag, TeamLogo } from "@/components/football/Logos";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { FavoritesView } from "@/lib/api/v1/types_favorites";
import { t } from "@/lib/i18n";
import { useNoPrices, useUxFixSwitches } from "@/lib/auth/AuthProvider";
import { cn } from "@/lib/utils";
import { marketName } from "@/product/shared/markets";
import { Card, ErrorState, SkeletonCards } from "@/product/shared/States";
import { CalendarFeed } from "./CalendarFeed";
import { FavoritesPicker } from "./FavoritesPicker";
import { trackChanges } from "./analytics";
import { catalogKeyName } from "./catalogName";
import { beforeOf, bodyOf, changes, choiceOf, limitsOf, withBooks, type Choice } from "./model";
import { t as tb } from "./myBooksText";

const CHIP =
  "inline-flex max-w-full items-center gap-1.5 rounded-full border border-border bg-card px-2.5 py-1 text-xs";

/** What the reader follows of one kind: its name and its chips; nothing while there is none. */
function Chips({
  title,
  testId,
  children,
}: {
  title: string;
  testId: string;
  children: ReactNode[];
}) {
  if (children.length === 0) return null;
  return (
    <section className="space-y-2" data-testid={testId}>
      <h3 className="text-xs font-medium text-muted-foreground">{title}</h3>
      <ul className="flex flex-wrap gap-1.5">{children}</ul>
    </section>
  );
}

/**
 * The followed teams, a row each with its bell (decision 8; sheet U02) - they were chips and, under them, the same teams again
 * with a bell. The suggested ones have none: nobody has followed them yet.
 */
function Teams({ view }: { view: FavoritesView }) {
  const qc = useQueryClient();
  const [busy, setBusy] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);
  if (view.teams.length === 0) return null;
  const bells = !view.suggested && view.muted_teams !== undefined;
  const muted = new Set(view.muted_teams ?? []);
  async function toggle(teamId: number, notify: boolean) {
    setBusy(teamId);
    setFailed(false);
    try {
      qc.setQueryData(live.favorites.queryKey, await v1.setTeamBell(teamId, notify));
    } catch {
      setFailed(true);
    } finally {
      setBusy(null);
    }
  }
  return (
    <section className="space-y-2" data-testid="team-bells">
      <h3 className="text-xs font-medium text-muted-foreground">{t("onboarding.picker.teams")}</h3>
      <ul className="divide-y divide-border rounded-control border border-border">
        {view.teams.map((tm) => {
          const on = !muted.has(tm.id);
          return (
            <li key={tm.id} className="flex min-h-12 items-center gap-2.5 px-3 py-1">
              <span aria-hidden className="contents">
                <TeamLogo src={tm.logo_url} name={tm.name} size={22} />
              </span>
              <span className="min-w-0 flex-1 break-words text-sm font-medium">{tm.name}</span>
              {bells ? (
                <button
                  type="button"
                  aria-pressed={on}
                  aria-label={t(on ? "onboarding.panel.bellOn" : "onboarding.panel.bellOff", {
                    name: tm.name,
                  })}
                  disabled={busy === tm.id}
                  onClick={() => void toggle(tm.id, !on)}
                  data-testid="team-bell"
                  data-team={tm.id}
                  className={cn(
                    "flex h-11 w-11 shrink-0 items-center justify-center rounded-field transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50",
                    on ? "text-primary" : "text-subtle-foreground",
                  )}
                >
                  {on ? (
                    <Bell aria-hidden className="h-5 w-5" />
                  ) : (
                    <BellOff aria-hidden className="h-5 w-5" />
                  )}
                </button>
              ) : null}
            </li>
          );
        })}
      </ul>
      {bells ? (
        <p className="text-xs text-muted-foreground">{t("onboarding.panel.bellsHelp")}</p>
      ) : null}
      {failed ? (
        <p role="alert" className="text-sm text-negative">
          {t("onboarding.panel.bellFailed")}
        </p>
      ) : null}
    </section>
  );
}

/** Everything the reader follows, by kind: teams, leagues, players, the markets they read and their houses. */
function Current({ view, books }: { view: FavoritesView; books: boolean }) {
  const noPrices = useNoPrices();
  const markets = noPrices
    ? []
    : [
        ...view.markets.map((m) => ({ key: m, name: marketName(m) })),
        ...(view.catalog_markets ?? []).map((k) => ({ key: k, name: catalogKeyName(k) })),
      ];
  return (
    <div className="space-y-4" data-testid="football-current" data-suggested={view.suggested}>
      {view.suggested ? (
        <p className="text-sm text-muted-foreground">{t("onboarding.panel.suggested")}</p>
      ) : null}
      <Teams view={view} />
      <Chips title={t("onboarding.picker.leagues")} testId="football-leagues">
        {view.leagues.map((c) => (
          <li key={c.id} className={CHIP}>
            <CompetitionTag
              name={c.name}
              logo={c.logo_url}
              flag={c.flag_url}
              country={c.country}
              size={14}
            />
          </li>
        ))}
      </Chips>
      <Chips title={t("onboarding.picker.players")} testId="football-players">
        {view.players.map((p) => (
          <li key={p.id} className={CHIP}>
            {p.name}
          </li>
        ))}
      </Chips>
      <Chips title={t("onboarding.picker.markets")} testId="football-markets">
        {markets.map((m) => (
          <li key={m.key} className={CHIP}>
            {m.name}
          </li>
        ))}
      </Chips>
      {/* what the reader chose is kept, and back when the mode ends (PM-14-07) */}
      <Chips title={tb("mybooks.title")} testId="my-books">
        {(books && !noPrices ? (view.bookmakers ?? []) : []).map((b) => (
          <li key={b.id} className={CHIP}>
            {b.name}
            {b.recent ? null : (
              <span className="text-muted-foreground"> · {tb("mybooks.stale")}</span>
            )}
          </li>
        ))}
      </Chips>
    </div>
  );
}

export function FootballPanel() {
  const qc = useQueryClient();
  const { myBooks } = useUxFixSwitches();
  const noPrices = useNoPrices();
  const favorites = useQuery(live.favorites);
  const [editing, setEditing] = useState<Choice | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState(false);
  const [saved, setSaved] = useState(false);
  const view = favorites.data;

  async function save() {
    if (!editing || !view || busy) return;
    setBusy(true);
    setFailure(false);
    try {
      const next = await v1.saveFavorites(bodyOf(editing));
      const { added, removed } = changes(beforeOf(view), choiceOf(next));
      trackChanges({ added, removed });
      qc.setQueryData(live.favorites.queryKey, next);
      // the calendar carries the followed teams, and is offered from the first one
      void qc.invalidateQueries({ queryKey: live.calendarFeed.queryKey });
      void qc.invalidateQueries({ queryKey: ["v1", "today"] });
      void qc.invalidateQueries({ queryKey: ["me", "account"] });
      void qc.invalidateQueries({ queryKey: ["me", "personal"] });
      setEditing(null);
      setSaved(true);
    } catch {
      setFailure(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5" data-testid="football-panel">
      {favorites.isPending ? (
        <SkeletonCards count={2} />
      ) : favorites.isError || !view ? (
        <ErrorState error={favorites.error} onRetry={() => void favorites.refetch()} />
      ) : editing ? (
        <div className="space-y-4">
          <FavoritesPicker choice={editing} limits={limitsOf(view)} onChange={setEditing} />
          {failure ? (
            <p role="alert" className="text-sm text-negative" data-testid="football-error">
              {t("onboarding.panel.failed")}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => void save()}
              disabled={busy}
              data-testid="football-save"
              className={buttonVariants({ variant: "primary" })}
            >
              {busy ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
              {t("onboarding.panel.save")}
            </button>
            <button
              type="button"
              onClick={() => {
                setEditing(null);
                setFailure(false);
              }}
              disabled={busy}
              className={buttonVariants({ variant: "secondary" })}
            >
              {t("onboarding.panel.cancel")}
            </button>
          </div>
        </div>
      ) : (
        <>
          <Card as="div" className="space-y-4 p-4">
            <Current view={view} books={myBooks} />
            {saved ? (
              <p role="status" className="text-sm text-positive" data-testid="football-saved">
                {t("onboarding.panel.saved")}
              </p>
            ) : null}
            <button
              type="button"
              onClick={() => {
                setEditing(myBooks ? withBooks(choiceOf(view), view) : choiceOf(view));
                setSaved(false);
              }}
              data-testid="football-edit"
              className={buttonVariants({
                variant: view.suggested ? "primary" : "secondary",
                block: true,
              })}
            >
              <Pencil aria-hidden className="h-4 w-4" />
              {view.suggested ? t("onboarding.panel.choose") : t("onboarding.panel.edit")}
            </button>
          </Card>
          {/* the followed teams' matches in the reader's own calendar (PM-14-06; FBI_CALENDAR_FEED) */}
          <CalendarFeed />
        </>
      )}
    </div>
  );
}
